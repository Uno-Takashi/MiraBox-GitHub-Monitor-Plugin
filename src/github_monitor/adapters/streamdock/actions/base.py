"""One placed key or knob of any GitHub Monitor action.

UUIDs com.unotakashi.githubmonitor.<kind>; `FEEDS` says which data each kind follows. Reading happens in the shared
pollers (never on the WebSocket thread); this class subscribes while visible, draws, sends a picture only when it
changed, and opens pages:

- key released: the action's page (`presenter.key_target`); without a token the token help; nothing: showAlert;
- knob turned: the next or previous item (repositories, pull requests; weeks for the heatmap), stopping at the ends;
- knob pressed (released): the shown item's page; a tap on the screen above it (upstream `touchTap`): the
  repository itself for the repository browser, else the same as a press.
"""

from __future__ import annotations

import threading

from ....application.feeds import Feeds
from ....application.monitor import Feed, Subscription
from ...render import data_url, draw
from .. import inspector, presenter
from ..runtime.action import Action
from ..services import Services
from ..settings import Settings

KNOB = "Knob"


def _feeds_for(kind: str, cfg: Settings, controller: str | None) -> dict[str, tuple]:
    """name -> (key for comparison, subscribe function taking (feeds, callback))."""
    if kind == "ci":
        return (
            {"ci": (("runs", cfg.repo, cfg.branch), lambda f, cb: f.runs(cfg.repo, cfg.branch, cb))} if cfg.repo else {}
        )
    if kind == "overview":
        return {"overview": (("overview",), lambda f, cb: f.overview(cb))}
    if kind == "counts":
        if cfg.mode == "repo-issues" and not cfg.repo:
            return {}
        repo = cfg.repo if cfg.mode == "repo-issues" else ""
        return {"counts": (("counts", cfg.mode, repo), lambda f, cb: f.counts(cfg.mode, repo, cb))}
    if kind == "alerts":
        return {"alerts": (("alerts", cfg.repo), lambda f, cb: f.alerts(cfg.repo, cb))}
    if kind == "releases":
        if not cfg.repo:
            return {}
        return {"releases": (("releases", cfg.repo, cfg.latest), lambda f, cb: f.releases(cfg.repo, cfg.latest, cb))}
    if kind == "status":
        return {"status": (("status",), lambda f, cb: f.status(cb))}
    if kind == "budget":
        return {"budget": (("budget",), lambda f, cb: f.budget(cb))}
    if kind == "contributions":
        return {"contributions": (("contributions",), lambda f, cb: f.contributions(cb))}
    if kind == "repos":
        return {"overview": (("overview",), lambda f, cb: f.overview(cb)),
                "repo-counts": (("repo-counts",), lambda f, cb: f.repo_counts(cb))}  # fmt: skip
    if kind == "queue":
        return {"queue": (("queue", cfg.mode), lambda f, cb: f.queue(cfg.mode, cb))}
    return {}


class GitHubAction(Action):
    def __init__(self, action: str, context: str, settings: dict, plugin, services: Services):
        super().__init__(action, context, settings, plugin)
        self.kind = action.rsplit(".", 1)[-1]
        self.services = services
        self.subs: dict[str, Subscription] = {}
        self._followed: tuple | None = None
        self._image: str | None = None
        self._show_lock = threading.Lock()
        self._pending_lock = threading.Lock()
        self._draw_pending = False
        self.position = 0

    @property
    def config(self) -> Settings:
        return Settings.parse(self.settings)

    @property
    def feeds(self) -> Feeds:
        return self.services.feeds

    # --- following the right feeds ---
    def _follow(self) -> None:
        wanted = _feeds_for(self.kind, self.config, self.controller)
        keys = tuple(sorted((name, key) for name, (key, _) in wanted.items()))
        if keys == self._followed:
            return
        self._leave()
        self.subs = {name: subscribe(self.feeds, self._on_feed) for name, (_, subscribe) in wanted.items()}
        self._followed = keys

    def _leave(self) -> None:
        for sub in self.subs.values():
            sub.close()
        self.subs = {}
        self._followed = None

    def _on_feed(self, feed: Feed) -> None:
        self.show()

    # --- lifecycle ---
    def on_appeared(self) -> None:
        self.set_title("")  # the picture carries everything
        self._image = None
        self._follow()
        self.show()

    def on_will_disappear(self) -> None:
        self._leave()

    def on_delete_action(self, data: dict) -> None:
        self._leave()

    def on_did_receive_settings(self, settings: dict) -> None:
        super().on_did_receive_settings(settings)
        self._follow()
        self.show()

    # --- drawing ---
    def _current(self) -> dict[str, Feed]:
        return {name: sub.feed() for name, sub in self.subs.items()}

    def context_now(self) -> presenter.Context:
        cached = self.feeds.cached_repositories()
        privacy = {r.full_name: r.private for r in cached} if cached else {}
        return presenter.Context(
            now=self.services.clock.time(),
            expires_at=self.feeds.account_state().expires_at,
            private_of=lambda name: privacy.get(name, True),
            login=self.feeds.cached_login(),
            position=self.position,
        )

    def picture(self):
        feeds, ctx = self._current(), self.context_now()
        if self.controller == KNOB and self.kind in ("repos", "queue", "contributions"):
            return presenter.knob_picture(self.kind, self.config, feeds, ctx)
        return presenter.key_face(self.kind, self.config, feeds, ctx)

    def show(self) -> None:
        """Draw and send the picture from the latest feeds; skip it when nothing changed."""
        with self._show_lock:
            url = data_url(draw(self.picture()))
            if url != self._image:
                self.set_image(url)
                self._image = url

    # --- gestures ---
    def _open(self, url: str) -> None:
        if url:
            self.services.browser.open(url)
        else:
            self.show_alert()

    def on_key_up(self, payload: dict) -> None:
        if isinstance(payload.get("settings"), dict):
            self.settings = payload["settings"]  # the key's current configuration
            self._follow()
        self._open(presenter.key_target(self.kind, self.config, self._current(), self.context_now()))

    def on_dial_rotate(self, payload: dict) -> None:
        ticks = int(payload.get("ticks") or 0)
        if not ticks:
            return
        length = presenter.list_length(self.kind, self.config, self._current())
        step = -ticks if self.kind == "contributions" else ticks  # turning right shows newer weeks
        self.position = max(0, min(self.position + step, max(0, length - 1)))
        self._draw_soon()

    def _draw_soon(self) -> None:
        """Draw on the task runner; turns that arrive while a draw is waiting only move the position, so a fast spin
        draws its final position once instead of every step (spec FR-023)."""
        with self._pending_lock:
            if self._draw_pending:
                return
            self._draw_pending = True

        def job() -> None:
            with self._pending_lock:
                self._draw_pending = False
            self.show()

        self.services.run_in_background(job)

    def _press(self, touch: bool) -> None:
        if self.controller == KNOB:
            ctx = self.context_now()
            self._open(presenter.knob_target(self.kind, self.config, self._current(), ctx, touch=touch))
        else:
            self.on_key_up({})

    def on_dial_up(self, payload: dict) -> None:
        self._press(touch=False)

    def on_touch_tap(self, payload: dict) -> None:
        self._press(touch=True)

    def on_send_to_plugin(self, payload: dict) -> None:
        inspector.handle(self, self.services, payload)
