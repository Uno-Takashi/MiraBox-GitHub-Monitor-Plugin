# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build of the plugin executable: uv run pyinstaller --noconfirm main.spec
# -> dist/GitHubMonitor.exe on Windows, dist/GitHubMonitor on macOS (build on each system: PyInstaller does not
# cross-compile). The name must match CodePathWin / CodePathMac in com.unotakashi.githubmonitor.sdPlugin/manifest.json.
# keyring finds its backends through entry points and imports them by name, and Pillow's font module is imported
# lazily: PyInstaller's analysis cannot see them, hence the hidden imports (pyinstaller-hooks-contrib also collects
# keyring's metadata and certifi's cacert.pem). tests/test_packaging.py runs this file with a stand-in PyInstaller
# and checks what it asks for.

import re
import sys

HIDDEN = [
    'PIL.ImageFont',
    'keyring.backends.chainer',
    'keyring.backends.fail',
    'keyring.backends.null',
]
if sys.platform == 'win32':
    HIDDEN.append('keyring.backends.Windows')  # Windows Credential Manager (through pywin32-ctypes)
elif sys.platform == 'darwin':
    HIDDEN.append('keyring.backends.macOS')  # the macOS Keychain


def is_ucrt(dest):
    """A forwarder of the Universal C run-time, which ships with Windows 10 and later (the manifest's minimum)."""
    return re.match(r'(api-ms-win-.*|ucrtbase)\.dll$', dest.replace('\\', '/').rsplit('/', 1)[-1], re.I) is not None


a = Analysis(
    ['main.py'],
    pathex=['src'],
    binaries=[],
    datas=[],
    hiddenimports=HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # setuptools is pulled in only through version-guarded imports that never run on Python 3.12 (jaraco.context's
    # `backports.tarfile`, keyring's `importlib_metadata`), which PyInstaller resolves to setuptools' vendored copies:
    # leave it out (and with it packaging and its run-time hook).
    excludes=['tkinter', 'setuptools', 'pkg_resources', '_distutils_hack'],
    noarchive=False,
    optimize=0,
)

if sys.platform == 'win32':
    # Leave out the forwarders PyInstaller finds in a PATH folder (a JDK, for example); scripts/licenses.py fails if
    # one is bundled.
    a.binaries = [b for b in a.binaries if not is_ucrt(b[0])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='GitHubMonitor',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    # No console window on Windows. On macOS a windowed one-file build is deprecated by PyInstaller (it wants an
    # .app bundle); Stream Dock starts the binary itself, so no Terminal window opens there either.
    console=sys.platform != 'win32',
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
