"""Connecting the token (constitution, principle II): it is verified with GitHub before it is stored, and it is
stored only through the `TokenStore` port (the OS credential store)."""

from __future__ import annotations

import re
from collections.abc import Callable

from ..domain.errors import NotConfigured
from .ports import TokenStore, Viewer

# What a GitHub token is made of (ghp_..., github_pat_...): ASCII letters, digits, "_", "-" and ".". Anything else
# (a full-width or zero-width character pasted by mistake, a space) could never work and cannot go into a header.
_TOKEN = re.compile(r"[A-Za-z0-9_.-]+")


class InvalidToken(ValueError):
    """The text cannot be a GitHub token; nothing was sent."""


def connect(token: str, store: TokenStore, verify: Callable[[str], Viewer]) -> Viewer:
    """Verify `token` (a viewer read with it) and save it; a token that does not work is never saved."""
    token = (token or "").strip()
    if not token:
        raise NotConfigured("no token given")
    if not _TOKEN.fullmatch(token):
        raise InvalidToken("not a GitHub token")
    viewer = verify(token)
    store.save(token)
    return viewer


def disconnect(store: TokenStore) -> None:
    store.clear()


def has_token(store: TokenStore) -> bool:
    return store.load()[0] is not None
