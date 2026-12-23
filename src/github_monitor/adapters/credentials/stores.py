"""Token stores (constitution, principle II).

Lookup order (`ChainStore`): GITHUB_MONITOR_TOKEN in the environment (development and tests; never the generic
GITHUB_TOKEN, to avoid picking up a developer's token), then the OS credential store through keyring (Windows
Credential Manager, macOS Keychain; service `com.unotakashi.githubmonitor`, user `github.com`), then a
`credentials.env` the user created next to the program (GITHUB_MONITOR_CREDENTIALS_FILE names another file). A
connected token is saved only to the credential store; the user's file is never written. No message carries a token.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

TOKEN_ENV = "GITHUB_MONITOR_TOKEN"
FILE_ENV = "GITHUB_MONITOR_CREDENTIALS_FILE"
SERVICE = "com.unotakashi.githubmonitor"
USER = "github.com"


class StoreError(Exception):
    """The store cannot save or remove the token (no credential store, read-only source)."""


def default_credentials_file() -> Path:
    if os.environ.get(FILE_ENV):
        return Path(os.environ[FILE_ENV])
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "credentials.env"
    return Path(__file__).resolve().parents[4] / "credentials.env"  # the repository root when run from source


class EnvironmentStore:
    def __init__(self, environ: Mapping[str, str] | None = None):
        self._environ = os.environ if environ is None else environ

    def load(self) -> tuple[str | None, str]:
        token = (self._environ.get(TOKEN_ENV) or "").strip()
        return (token, "environment") if token else (None, "")

    def save(self, token: str) -> None:
        raise StoreError("the environment is read-only")

    def clear(self) -> None:
        pass


class KeyringStore:
    def __init__(self, keyring_module: Any = None):
        if keyring_module is None:
            import keyring as keyring_module  # the OS credential store; imported here so tests can do without it
        self._kr = keyring_module

    def load(self) -> tuple[str | None, str]:
        try:
            token = self._kr.get_password(SERVICE, USER)
        except Exception:  # noqa: BLE001 - no backend, locked store...: as if there were no token
            return None, ""
        return (token, "keyring") if token else (None, "")

    def save(self, token: str) -> None:
        try:
            self._kr.set_password(SERVICE, USER, token)
        except Exception as e:  # noqa: BLE001
            raise StoreError(f"the credential store refused: {type(e).__name__}") from None

    def clear(self) -> None:
        try:
            self._kr.delete_password(SERVICE, USER)
        except Exception:  # noqa: BLE001 - nothing stored: nothing to remove
            pass


class FileStore:
    """A credentials file the user created (read-only for the plugin)."""

    def __init__(self, path: Path):
        self._path = Path(path)

    def load(self) -> tuple[str | None, str]:
        try:
            lines = self._path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return None, ""
        for line in lines:
            key, sep, value = line.partition("=")
            if sep and key.strip() == TOKEN_ENV:
                token = value.strip().strip("'\"")
                return (token, "file") if token else (None, "")
        return None, ""

    def save(self, token: str) -> None:
        raise StoreError("the credentials file is the user's: the plugin never writes it")

    def clear(self) -> None:
        pass


class ChainStore:
    def __init__(self, environment: EnvironmentStore, keyring_store: KeyringStore, file_store: FileStore):
        self._sources = (environment, keyring_store, file_store)
        self._keyring = keyring_store

    def load(self) -> tuple[str | None, str]:
        for source in self._sources:
            token, where = source.load()
            if token:
                return token, where
        return None, ""

    def save(self, token: str) -> None:
        self._keyring.save(token)

    def clear(self) -> None:
        self._keyring.clear()


class MemoryStore:
    """For the simulator: the token lives only in memory."""

    def __init__(self, token: str | None = None):
        self._token = token

    def load(self) -> tuple[str | None, str]:
        return (self._token, "memory") if self._token else (None, "")

    def save(self, token: str) -> None:
        self._token = token

    def clear(self) -> None:
        self._token = None
