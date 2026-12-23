"""Connecting the token (constitution, principle II): it is verified with GitHub before it is stored, and it is
stored only through the `TokenStore` port (the OS credential store)."""

from __future__ import annotations

from collections.abc import Callable

from ..domain.errors import NotConfigured
from .ports import TokenStore, Viewer


def connect(token: str, store: TokenStore, verify: Callable[[str], Viewer]) -> Viewer:
    """Verify `token` (a viewer read with it) and save it; a token that does not work is never saved."""
    token = (token or "").strip()
    if not token:
        raise NotConfigured("no token given")
    viewer = verify(token)
    store.save(token)
    return viewer


def disconnect(store: TokenStore) -> None:
    store.clear()


def has_token(store: TokenStore) -> bool:
    return store.load()[0] is not None
