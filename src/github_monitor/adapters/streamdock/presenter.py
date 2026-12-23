"""From feeds and settings to the pictures (view models) and the pages a press opens.

The pictures follow the final mockups (design.md): key face B for keys; control bars A (repos), C (queue) and
D (contributions) for knobs. Privacy (constitution, principle III) goes through `domain.privacy`: a repository whose
visibility is not known yet counts as private.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

from ...application import monitor
from ...application.feeds import BudgetView, Overview
from ...application.monitor import Feed
from ...domain import alerts as alerts_domain
from ...domain import ci, contributions, counts, privacy, pulls, releases, status, text
from ...domain.budget import EXPIRY_WARNING_DAYS, expiring, expiry_days
from ..render import HeatmapBar, KeyFace, QueueBar, RepoBar
from .settings import Settings

TOKEN_HELP = "https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/blob/main/docs/token.md"
TOKEN_SETTINGS = "https://github.com/settings/personal-access-tokens"
STATUS_PAGE = "https://www.githubstatus.com"
CI_GLYPH = {ci.PASS: "ci-pass", ci.FAIL: "ci-fail", ci.RUNNING: "ci-running", ci.NONE: "ci-none"}
CI_TONE = {ci.PASS: "pass", ci.FAIL: "fail", ci.RUNNING: "running", ci.NONE: "faded"}
CI_BIG = {ci.PASS: "PASS", ci.FAIL: "FAIL", ci.RUNNING: "RUN", ci.NONE: "--"}
CI_WORD = {ci.PASS: "passing", ci.FAIL: "failing", ci.RUNNING: "running", ci.NONE: "no CI"}
ACTION_GLYPH = {"ci": "ci-none", "overview": "ci-none", "counts": "prs", "alerts": "alerts", "releases": "releases",
                "status": "plugin", "budget": "key", "contributions": "contributions", "repos": "ci-none",
                "queue": "prs"}  # fmt: skip
VALUE_TONES = ("pass", "fail", "running", "warn", "count")


@dataclass(frozen=True)
class Context:
    now: float
    expires_at: float | None = None
    private_of: Callable[[str], bool] = lambda name: True  # unknown visibility: hidden
    login: str | None = None
    position: int = 0


def clock_text(ts: float | None) -> str:
    return time.strftime("%H:%M", time.localtime(ts)) if ts else ""


def _seconds_since(iso: str, now: float) -> float | None:
    try:
        return now - datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def search_url(query: str, kind: str) -> str:
    return f"https://github.com/search?q={quote(query)}&type={kind}"


# --- problems shared by every key -------------------------------------------------------------------------------
def _problem_face(feed: Feed, glyph: str, caption: str, theme: str, expiring_soon: bool) -> KeyFace | None:
    """The face for a feed that has no usable value yet (or never will), else None."""
    if feed.status == monitor.SETUP:
        return KeyFace("key", "warn", "--", "add a token", "SET UP", theme=theme)
    if feed.status == monitor.TOKEN:
        return KeyFace("key", "fail", "--", "expired", "TOKEN", theme=theme)
    if feed.status == monitor.NO_ACCESS:
        return KeyFace(glyph, "faded", "--", "no access", theme=theme, expiring=expiring_soon)
    if feed.status == monitor.REFUSED:
        return KeyFace(glyph, "faded", "--", "error", theme=theme)
    if feed.status == monitor.OK:
        return None
    if feed.value is None:
        if feed.status == monitor.RATE_LIMITED:
            return KeyFace(
                glyph, "warn", "--", f"limit {clock_text(feed.reset_at)}", "LIMIT", True, expiring_soon, theme
            )
        if feed.status == monitor.OFFLINE:
            return KeyFace(glyph, "offline", "--", "offline", "OFF", True, expiring_soon, theme)
        return KeyFace(glyph, "faded", "--", caption, theme=theme, expiring=expiring_soon)
    return None


def _stale(face: KeyFace, feed: Feed) -> KeyFace:
    if feed.status == monitor.RATE_LIMITED:
        return KeyFace(face.glyph, "warn", face.big, f"limit {clock_text(feed.reset_at)}", "LIMIT", True, face.expiring,
                       face.theme)  # fmt: skip
    if feed.status == monitor.OFFLINE:
        return KeyFace(face.glyph, "offline", face.big, "offline", "OFF", True, face.expiring, face.theme)
    return face


def _value_tone(tone: str) -> str | None:
    return tone if tone in VALUE_TONES else None


# --- keys --------------------------------------------------------------------------------------------------------
def key_face(kind: str, cfg: Settings, feeds: Mapping[str, Feed], ctx: Context) -> KeyFace:
    soon = expiring(ctx.expires_at, ctx.now)
    theme = cfg.theme
    needs_repo = kind in ("ci", "releases") or (kind == "counts" and cfg.mode == "repo-issues")
    if needs_repo and not cfg.repo:
        return KeyFace(ACTION_GLYPH[kind], "faded", "--", "choose a repository", theme=theme, expiring=soon)
    feed = feeds.get({"repos": "overview"}.get(kind, kind), Feed())
    caption = _loading_caption(kind, cfg, ctx)
    problem = _problem_face(feed, ACTION_GLYPH[kind], caption, theme, soon)
    if problem is not None:
        return problem
    face = _KEY_VALUE[kind](cfg, feed.value, ctx, theme)
    face = KeyFace(face.glyph, face.tone, face.big, face.caption, face.tag, face.stale, soon or face.expiring,
                   face.theme, face.value_tone)  # fmt: skip
    return _stale(face, feed)


def _label(cfg: Settings, ctx: Context, repo: str | None = None) -> str:
    name = repo or cfg.repo
    return privacy.label(name, ctx.private_of(name), cfg.alias if repo is None else "", cfg.show_private)


def _loading_caption(kind: str, cfg: Settings, ctx: Context) -> str:
    if kind in ("ci", "releases"):
        return _label(cfg, ctx)
    return {"overview": "CI", "counts": counts.mode(cfg.mode).caption, "alerts": "alerts", "status": "GitHub",
            "budget": "API budget", "contributions": "contributions"}.get(kind, "")  # fmt: skip


def _ci_key(cfg: Settings, runs, ctx: Context, theme: str) -> KeyFace:
    s = ci.summarise(runs, cfg.workflow, cfg.repo)
    tone = CI_TONE[s.state]
    return KeyFace(
        CI_GLYPH[s.state], tone, CI_BIG[s.state], _label(cfg, ctx), theme=theme, value_tone=_value_tone(tone)
    )


def _visible_repos(value: Overview, cfg: Settings):
    return [r for r in value.repos if r.full_name not in cfg.exclude]


def _overview_key(cfg: Settings, value: Overview, ctx: Context, theme: str) -> KeyFace:
    repos = _visible_repos(value, cfg)
    states = [value.ci.get(r.full_name, ci.CiSummary()).state for r in repos]
    failing, running = states.count(ci.FAIL), states.count(ci.RUNNING)
    if not repos:
        return KeyFace("ci-none", "faded", "--", "no CI repos", theme=theme)
    if failing:
        caption = f"failing, {running} running" if running else "failing"
        return KeyFace("ci-fail", "fail", str(failing), caption, theme=theme, value_tone="fail")
    if running:
        return KeyFace("ci-running", "running", str(running), "running", theme=theme, value_tone="running")
    return KeyFace("ci-pass", "pass", "OK", "all passing", theme=theme, value_tone="pass")


def _counts_key(cfg: Settings, value: int, ctx: Context, theme: str) -> KeyFace:
    caption = counts.mode(cfg.mode).caption
    if cfg.mode == "repo-issues":
        caption = f"{_label(cfg, ctx)} issues"
    tone = "count" if value else "faded"
    return KeyFace("prs", tone, text.count(value), caption, theme=theme, value_tone="count" if value else None)


def _alert_tone(worst: str | None) -> str:
    return "fail" if worst == "critical" else ("warn" if worst else "faded")


def _alerts_key(cfg: Settings, value, ctx: Context, theme: str) -> KeyFace:
    shown = {n: s for n, s in value.items() if n not in cfg.exclude}
    readable = [s for s in shown.values() if s is not None]
    if not readable:
        return KeyFace("alerts", "faded", "n/a", "alerts", theme=theme)
    merged = alerts_domain.merge(readable)
    count = alerts_domain.at_or_above(merged, cfg.min_severity)
    worst = alerts_domain.worst(merged, cfg.min_severity)
    tone = _alert_tone(worst)
    if cfg.show_counts:
        big, caption = text.count(count), f"{cfg.min_severity}+ alerts"
    else:
        big, caption = (worst.upper() if worst else "NONE"), "alerts"
    return KeyFace("alerts", tone, big, caption, theme=theme, value_tone=_value_tone(tone))


def _releases_key(cfg: Settings, value, ctx: Context, theme: str) -> KeyFace:
    if value is None:
        return KeyFace("releases", "faded", "--", "no release", theme=theme)
    n = releases.downloads(value.assets, cfg.pattern)
    return KeyFace("releases", "count", text.compact(n), "downloads", theme=theme, value_tone="count")


def _status_key(cfg: Settings, value: status.PlatformStatus, ctx: Context, theme: str) -> KeyFace:
    level = status.level(value.indicator)
    tone = "pass" if level == 0 else ("warn" if level == 1 else "fail")
    word = status.WORDS.get(value.indicator, value.indicator.upper()[:8])
    return KeyFace("plugin", tone, word, value.component or "GitHub", theme=theme, value_tone=tone)


def _budget_key(cfg: Settings, value: BudgetView, ctx: Context, theme: str) -> KeyFace:
    share = min((b.share for b in value.budgets), default=1.0)
    tone = "pass" if share >= 0.2 else ("warn" if share > 0 else "fail")
    days = expiry_days(value.expires_at, ctx.now)
    caption = "no expiry" if days is None else f"token {days} days"
    tag = f"{days}d" if days is not None and days <= EXPIRY_WARNING_DAYS else ""
    return KeyFace("key", tone, f"{round(share * 100)}%", caption, tag, theme=theme, value_tone=tone)


def _contributions_key(cfg: Settings, weeks, ctx: Context, theme: str) -> KeyFace:
    return KeyFace("contributions", "pass", f"{contributions.streak(weeks)}d", f"today {contributions.today(weeks)}",
                   theme=theme, value_tone="pass")  # fmt: skip


def _queue_key(cfg: Settings, prs, ctx: Context, theme: str) -> KeyFace:
    n = len(prs or [])
    return KeyFace("prs", "count" if n else "faded", text.count(n), counts.mode(cfg.mode).caption, theme=theme,
                   value_tone="count" if n else None)  # fmt: skip


_KEY_VALUE = {
    "ci": _ci_key,
    "overview": _overview_key,
    "counts": _counts_key,
    "alerts": _alerts_key,
    "releases": _releases_key,
    "status": _status_key,
    "budget": _budget_key,
    "contributions": _contributions_key,
    "queue": _queue_key,  # placed on a key although the manifest offers it for knobs only
    "repos": _overview_key,
}


def key_target(kind: str, cfg: Settings, feeds: Mapping[str, Feed], ctx: Context) -> str:
    """The page a key press opens ("" when there is nothing to open)."""
    feed = feeds.get(kind, Feed())
    if kind == "status":
        return STATUS_PAGE
    if kind == "budget":
        return TOKEN_SETTINGS
    if feed.status in (monitor.SETUP, monitor.TOKEN):
        return TOKEN_HELP
    value = feed.value
    if kind == "ci":
        if not cfg.repo:
            return ""
        s = ci.summarise(value or [], cfg.workflow, cfg.repo)
        return s.url or f"https://github.com/{cfg.repo}/actions"
    if kind == "overview" and isinstance(value, Overview):
        repos = _visible_repos(value, cfg)
        for state in (ci.FAIL, ci.RUNNING):
            for r in repos:
                s = value.ci.get(r.full_name)
                if s and s.state == state and s.url:
                    return s.url
        return f"https://github.com/{repos[0].owner}?tab=repositories" if repos else ""
    if kind == "counts":
        m = counts.mode(cfg.mode)
        if m.id == "repo-issues":
            return f"https://github.com/{cfg.repo}/issues" if cfg.repo else ""
        if counts.needs_login(m.id) and not ctx.login:
            return "https://github.com/pulls"
        return search_url(counts.query(m.id, ctx.login or ""), m.kind)
    if kind == "alerts":
        if cfg.repo:
            return f"https://github.com/{cfg.repo}/security/dependabot"
        if isinstance(value, Mapping):
            ranked = [
                (alerts_domain.at_or_above(s, "low"), n)
                for n, s in value.items()
                if s is not None and n not in cfg.exclude
            ]
            ranked.sort(reverse=True)
            if ranked:
                return f"https://github.com/{ranked[0][1]}/security/dependabot"
        return ""
    if kind == "releases":
        if not cfg.repo:
            return ""
        return value.url if value is not None and value.url else f"https://github.com/{cfg.repo}/releases"
    if kind == "contributions":
        return f"https://github.com/{ctx.login}" if ctx.login else "https://github.com"
    if kind in ("queue", "repos"):
        return knob_target(kind, cfg, feeds, ctx)
    return ""


# --- knobs -------------------------------------------------------------------------------------------------------
def list_length(kind: str, cfg: Settings, feeds: Mapping[str, Feed]) -> int:
    if kind == "repos":
        value = feeds.get("overview", Feed()).value
        return len(_visible_repos(value, cfg)) if isinstance(value, Overview) else 0
    if kind == "queue":
        return len(feeds.get("queue", Feed()).value or [])
    if kind == "contributions":
        return contributions.max_offset(feeds.get("contributions", Feed()).value or []) + 1
    return 0


def _knob_note(feed: Feed) -> str:
    if feed.status == monitor.RATE_LIMITED:
        return f"RATE LIMIT {clock_text(feed.reset_at)}"
    if feed.status == monitor.OFFLINE:
        return "OFFLINE"
    return ""


def repo_bar(cfg: Settings, feeds: Mapping[str, Feed], ctx: Context) -> RepoBar:
    feed = feeds.get("overview", Feed())
    counts_feed = feeds.get("repo-counts", Feed())
    soon = expiring(ctx.expires_at, ctx.now)
    theme = cfg.theme
    if feed.status == monitor.SETUP:
        return RepoBar("GitHub", "", "key", "warn", "SET UP", "add a token", "--", "--", "--", "", False, False, theme)
    if feed.status == monitor.TOKEN:
        return RepoBar("GitHub", "", "key", "fail", "TOKEN", "expired or revoked", "--", "--", "--", "", theme=theme)
    value = feed.value
    if not isinstance(value, Overview):
        note = _knob_note(feed) or ("no access" if feed.status == monitor.NO_ACCESS else "")
        return RepoBar("GitHub", "--", "ci-none", "faded", "--", note, "--", "--", "--", "", bool(note), soon, theme)
    repos = _visible_repos(value, cfg)
    if not repos:
        return RepoBar("GitHub", "", "ci-none", "faded", "--", "no repositories with CI", "--", "--", "--", "", False,
                       soon, theme)  # fmt: skip
    i = max(0, min(ctx.position, len(repos) - 1))
    r = repos[i]
    s = value.ci.get(r.full_name, ci.CiSummary())
    label = privacy.label(r.full_name, r.private, cfg.aliases.get(r.full_name, ""), cfg.show_private)
    rc = (counts_feed.value or {}).get(r.full_name) if isinstance(counts_feed.value, Mapping) else None
    prs = text.count(rc.open_prs) if rc else "--"
    issues = text.count(rc.open_issues) if rc else "--"
    alerts_text = "--" if rc is None else ("n/a" if rc.open_alerts is None else ("!" if rc.open_alerts else "0"))
    age = (
        text.age(_seconds_since(s.finished_at, ctx.now)) if s.finished_at else ("now" if s.state == ci.RUNNING else "")
    )
    note = _knob_note(feed)
    stale = bool(note)
    tone = "warn" if feed.status == monitor.RATE_LIMITED else ("offline" if stale else CI_TONE[s.state])
    return RepoBar(label, f"{i + 1}/{len(repos)}", CI_GLYPH[s.state], tone, CI_WORD[s.state], note or r.default_branch,
                   prs, issues, alerts_text, age, stale, soon, theme, _value_tone(CI_TONE[s.state]))  # fmt: skip


def queue_bar(cfg: Settings, feeds: Mapping[str, Feed], ctx: Context) -> QueueBar:
    feed = feeds.get("queue", Feed())
    soon = expiring(ctx.expires_at, ctx.now)
    theme = cfg.theme
    caption = "awaiting my review" if cfg.mode != "mine" else "my open pull requests"
    if feed.status == monitor.SETUP:
        return QueueBar("--", "", "pull request queue", "key", "warn", "SET UP", "add a token", theme=theme)
    if feed.status == monitor.TOKEN:
        return QueueBar("--", "", "pull request queue", "key", "fail", "TOKEN", "expired or revoked", theme=theme)
    prs = feed.value
    note = _knob_note(feed)
    if prs is None:
        return QueueBar("--", "", caption, "prs", "faded", "--", note, stale=bool(note), expiring=soon, theme=theme)
    if not prs:
        return QueueBar("0", "", caption, "prs", "faded", "queue empty", note, expiring=soon, theme=theme)
    i = max(0, min(ctx.position, len(prs) - 1))
    pr = prs[i]
    label = privacy.label(pr.repo, pr.private, cfg.aliases.get(pr.repo, ""), cfg.show_private)
    title = privacy.title(pr.title, cfg.show_titles and (cfg.show_private or not pr.private))
    stale = bool(note)
    tone = "warn" if feed.status == monitor.RATE_LIMITED else ("offline" if stale else CI_TONE[pr.checks])
    return QueueBar(f"#{pr.number}", f"{i + 1}/{len(prs)}", title or label, CI_GLYPH[pr.checks], tone,
                    pulls.CHECK_WORDS[pr.checks], note or pulls.review_words(pr.review), pr.draft,
                    i / (len(prs) - 1) if len(prs) > 1 else 0.0, stale, soon, theme,
                    _value_tone(CI_TONE[pr.checks]))  # fmt: skip


def _short_date(iso: str) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%b %d").replace(" 0", " ")
    except ValueError:
        return ""


def heatmap_bar(cfg: Settings, feeds: Mapping[str, Feed], ctx: Context) -> HeatmapBar:
    feed = feeds.get("contributions", Feed())
    soon = expiring(ctx.expires_at, ctx.now)
    theme = cfg.theme
    if feed.status == monitor.SETUP:
        return HeatmapBar("Contributions", "", "warn", None, "SET UP", "add a token", theme=theme)
    if feed.status == monitor.TOKEN:
        return HeatmapBar("Contributions", "", "fail", None, "TOKEN", "expired or revoked", theme=theme)
    weeks = feed.value
    note = _knob_note(feed)
    if weeks is None:
        tone = "warn" if feed.status == monitor.RATE_LIMITED else "faded"
        return HeatmapBar("streak --", note or "today --", tone, None, "--", "", bool(note), soon, theme)
    offset = contributions.clamp_offset(weeks, ctx.position)
    grid = contributions.window(weeks, offset)
    if note:
        tone = "warn" if feed.status == monitor.RATE_LIMITED else "offline"
        return HeatmapBar(f"streak {contributions.streak(weeks)}d", note.replace("RATE ", ""), tone, grid,
                          stale=True, expiring=soon, theme=theme)  # fmt: skip
    if offset:
        shown = [d for w in weeks[max(0, len(weeks) - offset - contributions.WINDOW) : len(weeks) - offset] for d in w]
        span = f"{_short_date(shown[0].date)} - {_short_date(shown[-1].date)}" if shown else ""
        return HeatmapBar(span.strip(" -") or f"{offset} weeks back", f"-{offset}w", "faded", grid, expiring=soon,
                          theme=theme)  # fmt: skip
    n = contributions.today(weeks)
    return HeatmapBar(f"streak {contributions.streak(weeks)}d", f"today {n}", "pass" if n else "warn", grid,
                      expiring=soon, theme=theme)  # fmt: skip


def knob_picture(kind: str, cfg: Settings, feeds: Mapping[str, Feed], ctx: Context):
    if kind == "repos":
        return repo_bar(cfg, feeds, ctx)
    if kind == "queue":
        return queue_bar(cfg, feeds, ctx)
    return heatmap_bar(cfg, feeds, ctx)


def knob_target(kind: str, cfg: Settings, feeds: Mapping[str, Feed], ctx: Context, touch: bool = False) -> str:
    if kind == "repos":
        value = feeds.get("overview", Feed()).value
        repos = _visible_repos(value, cfg) if isinstance(value, Overview) else []
        if not repos:
            return TOKEN_HELP if feeds.get("overview", Feed()).status in (monitor.SETUP, monitor.TOKEN) else ""
        r = repos[max(0, min(ctx.position, len(repos) - 1))]
        return r.html_url if touch else f"{r.html_url}/actions"
    if kind == "queue":
        prs = feeds.get("queue", Feed()).value or []
        if not prs:
            return TOKEN_HELP if feeds.get("queue", Feed()).status in (monitor.SETUP, monitor.TOKEN) else ""
        return prs[max(0, min(ctx.position, len(prs) - 1))].url
    return key_target("contributions", cfg, feeds, ctx)
