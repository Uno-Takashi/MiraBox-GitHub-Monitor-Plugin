# Third-party notices

The GitHub Monitor plugin for MiraBox Stream Dock includes or is derived from the following work. It is unofficial
and not affiliated with, endorsed by or sponsored by GitHub or MiraBox; "GitHub" is used only to say what it works
with, and no GitHub logo or mark is used.

## MiraboxSpace StreamDock-Plugin-SDK (MIT)

The plugin runtime in `src/github_monitor/adapters/streamdock/runtime/` (WebSocket connection, event dispatch, action
base class, timer, logger) is derived from the Python SDK (`SDPythonSDK`) of
<https://github.com/MiraboxSpace/StreamDock-Plugin-SDK>, commit
`f4195b985c72211476f0268f48db5f2f2a16185b`, in the same rewritten and trimmed form as the sibling plugins (see the
docstring of `runtime/plugin.py` for the changes).

```text
MIT License

Copyright (c) 2024 MiraboxSpace

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## GitHub's APIs and status page (not bundled)

The plugin reads the user's own data through GitHub's public REST and GraphQL APIs with a token the user creates,
and GitHub's public status page (githubstatus.com). Nothing of GitHub's software is part of this project or its
binaries; their use is subject to GitHub's terms.

## Bundled in the release binaries

The release binaries (`GitHubMonitor.exe` / `GitHubMonitor`) are built with PyInstaller and contain, unmodified, the
following software under its own licence. Every plugin zip carries this file, [LICENSE](LICENSE) and
**THIRD_PARTY_LICENSES.txt**: the full licence and copyright texts of everything the binaries bundle, with the exact
versions, written at build time by `scripts/licenses.py` from the build environment (the licence files of the
installed distributions, Python's LICENSE.txt, PyInstaller's COPYING.txt) and, for what that environment does not
carry (the libraries linked into Python), from the upstream texts in `packaging/licenses/`. To use other versions of
these components, build the binaries yourself from this repository (see docs/development.md, "Building"). On Windows
the binaries leave out the Universal C run-time, which ships with Windows 10 and later.

| Software | Licence | In | Source |
|---|---|---|---|
| Python 3.12 (interpreter and standard library) | Python Software Foundation License 2.0 | all | <https://www.python.org/> |
| PyInstaller bootloader | GPL-2.0 with the bootloader exception (the built programs may use any licence) | all | <https://github.com/pyinstaller/pyinstaller> |
| pyinstaller-hooks-contrib (run-time hooks bundled in the binary) | Apache-2.0 (its run-time hooks; its other hooks run only at build time) | all | <https://github.com/pyinstaller/pyinstaller-hooks-contrib> |
| OpenSSL 3 (Windows: `libssl`, `libcrypto`; elsewhere inside Python's `ssl` / `hashlib` modules) | Apache-2.0 | all | <https://www.openssl.org/> |
| libffi (for `ctypes`) | MIT | all | <https://github.com/libffi/libffi> |
| Microsoft Visual C++ runtime (`VCRUNTIME140.dll`; Windows) | Microsoft Visual C++ Redistributable licence | Windows | <https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist> |
| Pillow | MIT-CMU (HPND) | all | <https://github.com/python-pillow/Pillow> |
| Pillow's bundled libraries (as its wheel for each system carries them): FreeType, HarfBuzz, libjpeg-turbo, libpng, zlib, libtiff, libwebp, Little CMS, OpenJPEG, libavif and others | their own licences, each with its full text in Pillow's wheel licence file | all | reproduced in THIRD_PARTY_LICENSES.txt |
| websocket-client | Apache-2.0 | all | <https://github.com/websocket-client/websocket-client> |
| keyring, jaraco.classes, jaraco.context, jaraco.functools, more-itertools | MIT | all | <https://github.com/jaraco/keyring> |
| pywin32-ctypes (keyring's Windows backend) | BSD-3-Clause | Windows | <https://github.com/enthought/pywin32-ctypes> |
| certifi (Mozilla's CA bundle) | MPL-2.0 | all | <https://github.com/certifi/python-certifi> |

certifi is bundled unmodified; its source is available at the link above (MPL-2.0 section 3.2). The libraries linked
into Python (bzip2, XZ Utils, HACL\*, and libuuid on macOS) are listed with their texts in THIRD_PARTY_LICENSES.txt.
