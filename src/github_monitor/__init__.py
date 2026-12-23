"""GitHub Monitor: a read-only MiraBox Stream Dock plugin for the user's GitHub repositories.

Layers (each imports only the ones before it): `domain` (pure rules: the request gate, CI states, counts,
contributions, alerts, releases, budget, privacy), `application` (ports, the shared pollers, the account), `adapters`
(GitHub over HTTPS, githubstatus.com, credential stores, the simulator, the browser and clock, the renderer, MiraBox
Stream Dock). `main` wires the plugin. Unofficial: not affiliated with GitHub or MiraBox.
"""

from ._version import VERSION as __version__

__all__ = ["__version__"]
