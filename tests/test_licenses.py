"""The licence generator (scripts/licenses.py): what a build bundles -> name, exact version and full licence text."""

from __future__ import annotations

import importlib.metadata as metadata
import importlib.util
import json
import platform
import sys
from pathlib import Path

import certifi
import jaraco.context as jaraco_context
import keyring
import PIL
import pytest
import websocket

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("licenses", ROOT / "scripts" / "licenses.py")
licenses = importlib.util.module_from_spec(spec)
sys.modules["licenses"] = licenses  # dataclasses look their module up
spec.loader.exec_module(licenses)

PIL_DIR = Path(PIL.__file__).parent
PIL_EXTENSION = next(PIL_DIR.glob("_imaging.*"))
WS_DIR = Path(websocket.__file__).parent
BASE = Path(sys.base_prefix)


def write_tocs(folder: Path, modules=(), binaries=()) -> Path:
    """PyInstaller-like tables of contents (the same literal format) naming real files of this environment."""
    folder.mkdir(parents=True, exist_ok=True)
    pyz = ("PYZ-00.pyz", [(name, str(path), "PYMODULE") for name, path in modules])
    pkg = (
        "app.pkg",
        {"options": True},
        [("pyi-contents-directory _internal", "", "OPTION")] + [(n, str(p), k) for n, p, k in binaries],
    )
    (folder / "PYZ-00.toc").write_text(repr(pyz), encoding="utf-8")
    (folder / "PKG-00.toc").write_text(repr(pkg), encoding="utf-8")
    return folder


def plugin_like_build(tmp_path: Path) -> Path:
    return write_tocs(
        tmp_path / "build",
        modules=[
            ("PIL.Image", PIL_DIR / "Image.py"),
            ("websocket", Path(websocket.__file__)),
            ("json", Path(json.__file__)),
            ("keyring", Path(keyring.__file__)),
            ("certifi", Path(certifi.__file__)),
            ("github_monitor._version", ROOT / "src" / "github_monitor" / "_version.py"),
        ],
        binaries=[
            (f"PIL/{PIL_EXTENSION.name}", PIL_EXTENSION, "EXTENSION"),
            ("main.py", ROOT / "main.py", "PYSOURCE"),
        ],
    )


def by_name(components):
    return {c.name: c for c in components}


def test_every_bundled_distribution_python_and_the_bootloader_get_their_texts(tmp_path):
    found = by_name(licenses.collect([plugin_like_build(tmp_path)]))
    python = found["Python"]
    assert python.version == platform.python_version()
    assert any("Python Software Foundation" in text for _, text in python.texts)
    assert any("OpenSSL" in text for _, text in python.texts)  # CPython's incorporated software
    pillow, ws, kr, ca = found["pillow"], found["websocket-client"], found["keyring"], found["certifi"]
    assert pillow.version == metadata.version("pillow") and "MIT-CMU" in pillow.texts[0][1]
    assert f"PIL/{PIL_EXTENSION.name}" in pillow.bundled
    assert "Apache License" in ws.texts[0][1] and "PIL/Image.py" not in ws.bundled
    assert kr.version == metadata.version("keyring") and "MIT" in kr.licence + kr.texts[0][1]
    assert ca.version == metadata.version("certifi") and "Mozilla Public License" in ca.texts[0][1]
    bootloader = found["PyInstaller bootloader and run-time"]
    assert (
        bootloader.version == metadata.version("pyinstaller") and "GNU GENERAL PUBLIC LICENSE" in bootloader.texts[0][1]
    )
    assert not any("system" in c.name.lower() for c in found.values())  # this project: LICENSE


def test_a_bundled_distribution_without_a_licence_fails(tmp_path, monkeypatch, capsys):
    build = plugin_like_build(tmp_path)
    original = licenses.licence_texts
    monkeypatch.setattr(licenses, "licence_texts", lambda d: [] if d.metadata["Name"] == "certifi" else original(d))
    with pytest.raises(licenses.MissingLicence, match="certifi .* has no licence file"):
        licenses.collect([build])
    assert licenses.main(["--build", str(build), "--platform", "x", "--out", str(tmp_path / "out.txt")]) == 1
    assert "licences: the bundled distribution certifi" in capsys.readouterr().err
    assert not (tmp_path / "out.txt").exists()


def test_an_unknown_native_library_fails(tmp_path):
    stray = tmp_path / "elsewhere" / "libmystery.so.1"
    stray.parent.mkdir()
    stray.write_bytes(b"\x7fELF")
    build = write_tocs(tmp_path / "build", binaries=[("libmystery.so.1", stray, "BINARY")])
    with pytest.raises(licenses.MissingLicence, match="without a licence text"):
        licenses.collect([build])


def test_a_build_without_tables_of_contents_fails(tmp_path):
    with pytest.raises(licenses.MissingLicence, match="not found"):
        licenses.collect([tmp_path])
    with pytest.raises(licenses.MissingLicence, match="packaging/licenses/nope.txt"):
        licenses.text_of("nope.txt")


def test_every_licence_text_the_tables_name_is_here():
    named = {t for item in licenses.LINKED for t in item.texts} | {t for lib in licenses.NATIVE for t in lib.texts}
    named.add("cpython-incorporated.txt")
    assert named == {p.name for p in licenses.TEXTS.iterdir()}  # nothing missing, nothing unused


class Meta(dict):
    def get_all(self, key):
        return None


def test_licence_files_without_a_license_file_header():
    class Fake:
        metadata = Meta(Name="fake")
        files = ["fake-1.0.dist-info/METADATA", "fake-1.0.dist-info/COPYING", "fake/__init__.py"]

        def read_text(self, name):
            return {"COPYING": "the text"}.get(name)

    assert licenses.licence_texts(Fake()) == [("COPYING", "the text")]


def test_the_licence_summary():
    class Classified(dict):
        def get_all(self, key):
            return ["License :: OSI Approved :: MIT License"] if key == "Classifier" else None

    class Fake:
        metadata = Classified(Name="fake")

    assert licenses.licence_summary(Fake()) == "MIT License"
    Fake.metadata = Classified(Name="fake", License="x " * 100)
    assert licenses.licence_summary(Fake()).endswith("...") and len(licenses.licence_summary(Fake())) <= 120


def test_python_components_follow_what_was_built_in_or_bundled(monkeypatch):
    found = by_name(licenses.python_components({"_lzma"}, (), windows=True))
    assert "XZ Utils (liblzma)" in found and "libuuid (util-linux)" not in found and "bzip2" not in found
    found = by_name(licenses.python_components(set(), ("_uuid", "readline"), windows=False))
    assert "libuuid (util-linux)" in found and found["libedit"].version.startswith("as built into Python")

    def broken():
        raise ImportError("no such module")

    item = licenses.Linked("Thing", ("_thing",), "MIT", ("hacl.txt",), "https://example.org", broken)
    monkeypatch.setattr(licenses, "LINKED", (item,))
    assert by_name(licenses.python_components({"_thing"}, (), False))["Thing"].version.startswith("as built")


def test_python_needs_its_licence(monkeypatch, tmp_path):
    monkeypatch.setattr(licenses.sysconfig, "get_paths", lambda: {"stdlib": str(tmp_path)})
    monkeypatch.setattr(licenses.sys, "base_prefix", str(tmp_path))
    with pytest.raises(licenses.MissingLicence, match="LICENSE.txt"):
        licenses.python_licence()


def test_render_and_main(tmp_path):
    c = licenses.Component(
        "Thing", "1.0", "MIT", "https://example.org", [("LICENSE", "same")], {f"m{i}" for i in range(9)}
    )
    d = licenses.Component("Other", "2.0", "MIT", "https://example.org", [("COPYING", "same")])
    text = licenses.render([c, d], "linux-x86_64", "GitHub Monitor Plugin", "1.2.3")
    assert text.startswith("Third-party licences of the GitHub Monitor Plugin 1.2.3 binaries for linux-x86_64")
    assert "and 1 more" in text and "(the same text as given for Thing (LICENSE) above)" in text
    out = tmp_path / "dist" / "THIRD_PARTY_LICENSES-test.txt"
    build = plugin_like_build(tmp_path)
    assert licenses.main(["--build", str(build), "--platform", sys.platform, "--out", str(out)]) == 0
    written = out.read_text(encoding="utf-8")
    assert f"binaries for {sys.platform}" in written and "pillow" in written and "keyring" in written


def test_the_project_name_comes_from_the_readme(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "1.2.3"\n', encoding="utf-8")
    assert licenses.project_info(tmp_path) == (licenses.DEFAULT_TITLE, "1.2.3")  # no README yet
    (tmp_path / "README.md").write_text("# A Title\n\ntext\n", encoding="utf-8")
    assert licenses.project_info(tmp_path) == ("A Title", "1.2.3")
    (tmp_path / "README.md").write_text("no title\n", encoding="utf-8")
    assert licenses.project_info(tmp_path)[0] == licenses.DEFAULT_TITLE
    assert licenses.project_info()[1] == licenses.project_info(ROOT)[1]


# --- builds of other systems: Windows- and macOS-style tables of contents ------------------------------------


def owned(monkeypatch, files: dict[Path, str]) -> None:
    """Let files that do not exist here (Windows / macOS builds of the wheels) belong to installed distributions."""
    real = licenses.owners()
    fake = {**real, **{licenses.norm(path): metadata.distribution(dist) for path, dist in files.items()}}
    monkeypatch.setattr(licenses, "owners", lambda: fake)


def windows_entries():
    pyd = PIL_DIR / "_imaging.cp312-win_amd64.pyd"
    ws_pyd = WS_DIR / "_fake_windows.pyd"
    return (
        {pyd: "pillow", ws_pyd: "websocket-client"},
        [
            ("python312.dll", BASE / "python312.dll", "BINARY"),
            ("VCRUNTIME140.dll", BASE / "vcruntime140.dll", "BINARY"),
            ("libcrypto-3-x64.dll", BASE / "DLLs" / "libcrypto-3-x64.dll", "BINARY"),
            ("libffi-8.dll", BASE / "DLLs" / "libffi-8.dll", "BINARY"),
            ("_ssl.pyd", BASE / "DLLs" / "_ssl.pyd", "EXTENSION"),
            ("_lzma.pyd", BASE / "DLLs" / "_lzma.pyd", "EXTENSION"),
            ("_bz2.pyd", BASE / "DLLs" / "_bz2.pyd", "EXTENSION"),
            ("_uuid.pyd", BASE / "DLLs" / "_uuid.pyd", "EXTENSION"),
            ("PIL\\_imaging.cp312-win_amd64.pyd", pyd, "EXTENSION"),
            ("websocket\\_fake_windows.pyd", ws_pyd, "EXTENSION"),
        ],
    )


def test_a_windows_build(tmp_path, monkeypatch):
    files, binaries = windows_entries()
    owned(monkeypatch, files)
    modules = [("json", Path(json.__file__))]
    build = write_tocs(tmp_path / "build", modules=modules, binaries=binaries)
    found = by_name(licenses.collect([build], windows=True, builtins=("_sha2", "zlib")))
    assert {"Python", "XZ Utils (liblzma)", "bzip2", "HACL*", "pillow", "websocket-client"} <= set(found)
    assert "libuuid (util-linux)" not in found  # Windows' _uuid uses the system's RPC library
    assert "PIL\\_imaging.cp312-win_amd64.pyd" in found["pillow"].bundled
    assert "websocket\\_fake_windows.pyd" in found["websocket-client"].bundled


def test_a_windows_build_reports_every_library_without_a_licence(tmp_path, monkeypatch):
    files, binaries = windows_entries()
    owned(monkeypatch, files)
    jdk = tmp_path / "jdk" / "bin"
    binaries += [
        ("api-ms-win-core-console-l1-1-0.dll", jdk / "api-ms-win-core-console-l1-1-0.dll", "BINARY"),
        ("ucrtbase.dll", jdk / "ucrtbase.dll", "BINARY"),
        ("_tkinter.pyd", BASE / "DLLs" / "_tkinter.pyd", "EXTENSION"),
        ("tk86t.dll", BASE / "DLLs" / "tk86t.dll", "BINARY"),
        ("msvcp140.dll", tmp_path / "System32" / "msvcp140.dll", "BINARY"),
    ]
    build = write_tocs(tmp_path / "build", binaries=binaries)
    with pytest.raises(licenses.MissingLicence) as e:
        licenses.collect([build], windows=True)
    lines = str(e.value).splitlines()
    assert len(lines) == 5
    assert sum("Universal C run-time" in line for line in lines) == 2
    assert any("_tkinter extension" in line for line in lines) and any("tk86t.dll" in line for line in lines)
    assert any("msvcp140.dll" in line and "without a licence text" in line for line in lines)


def test_a_vc_runtime_from_outside_python_is_the_microsoft_runtime(tmp_path):
    dll = tmp_path / "System32" / "VCRUNTIME140.dll"
    dll.parent.mkdir()
    info = (0xFEEF04BD).to_bytes(4, "little") + (0x10000).to_bytes(4, "little")
    info += ((14 << 16) | 38).to_bytes(4, "little") + ((33135 << 16) | 0).to_bytes(4, "little")
    dll.write_bytes(b"MZ" + b"\0" * 100 + info + b"\0" * 40)
    component = licenses.native_component(dll)
    assert component.name == "Microsoft Visual C++ run-time" and component.version == "14.38.33135.0"
    assert "Microsoft Distributable Code" in component.texts[0][1]
    (tmp_path / "vcruntime140_1.dll").write_bytes(b"not a PE file")
    assert licenses.native_component(tmp_path / "vcruntime140_1.dll").version == "not recorded in the library"


def test_a_macos_build(tmp_path, monkeypatch):
    jpeg = PIL_DIR / ".dylibs" / "libjpeg.62.4.0.dylib"
    so = WS_DIR / "_fake_osx.abi3.so"
    owned(monkeypatch, {jpeg: "pillow", so: "websocket-client"})
    binaries = [
        ("libpython3.12.dylib", BASE / "lib" / "libpython3.12.dylib", "BINARY"),
        ("PIL/.dylibs/libjpeg.62.4.0.dylib", jpeg, "BINARY"),  # covered by Pillow's licence file
        ("websocket/_fake_osx.abi3.so", so, "EXTENSION"),
    ]
    found = by_name(licenses.collect([write_tocs(tmp_path / "build", binaries=binaries)], windows=False))
    assert "PIL/.dylibs/libjpeg.62.4.0.dylib" in found["pillow"].bundled and "websocket-client" in found
    assert "nvidia-ml-py" not in found  # not installed on macOS, so not bundled there


def test_a_macos_build_reports_libraries_without_a_licence(tmp_path, monkeypatch):
    vendored = WS_DIR / ".dylibs" / "libfoo.1.dylib"
    owned(monkeypatch, {vendored: "websocket-client"})
    binaries = [
        ("websocket/.dylibs/libfoo.1.dylib", vendored, "BINARY"),  # vendored by a wheel whose licence does not cover it
        ("libssl.3.dylib", tmp_path / "usr" / "local" / "lib" / "libssl.3.dylib", "BINARY"),
        ("_dbm.cpython-312-darwin.so", BASE / "lib" / "python3.12" / "lib-dynload" / "_dbm.so", "EXTENSION"),
    ]
    with pytest.raises(licenses.MissingLicence) as e:
        licenses.collect([write_tocs(tmp_path / "build", binaries=binaries)], windows=False)
    text = str(e.value)
    assert "libfoo.1.dylib" in text and "libssl.3.dylib" in text and "_dbm extension" in text


def test_an_unowned_file_in_the_repository_is_not_skipped(tmp_path):
    stray = ROOT / ".venv" / "lib" / "unowned-library.so"
    build = write_tocs(tmp_path / "build", binaries=[("unowned-library.so", stray, "BINARY")])
    with pytest.raises(licenses.MissingLicence, match="unowned-library.so"):
        licenses.collect([build])


def test_files_of_the_python_installation():
    stdlib = licenses.norm(licenses.sysconfig.get_paths()["stdlib"])
    part = licenses.python_part
    assert part("json.py", "PYMODULE", stdlib, stdlib) == (None, None)
    assert part("x.txt", "DATA", licenses.norm(Path(stdlib) / "email" / "x.txt"), stdlib) == (None, None)
    assert part("tk.tcl", "DATA", licenses.norm(Path(stdlib) / "tkinter" / "tk.tcl"), stdlib)[0]
    assert part("x.dat", "DATA", licenses.norm(BASE / "share" / "x.dat"), stdlib)[0]
    assert part("Info.plist", "DATA", licenses.norm(BASE / "Resources" / "Info.plist"), stdlib) == (None, None)
    assert "_crypt extension links code" in part("_crypt.so", "EXTENSION", "", stdlib)[0]
    assert part("_bisect.cpython-312-x86_64-linux-gnu.so", "EXTENSION", "", stdlib) == (None, "_bisect")
    assert part("libpython3.12.so.1.0", "BINARY", "", stdlib) == (None, None)
    assert part("libsqlite3.so.0", "BINARY", "", stdlib) == (None, "_sqlite3")
    assert part("libtcl9.0.so", "BINARY", "", stdlib)[0]


def test_main_prints_every_problem(tmp_path, capsys):
    build = write_tocs(
        tmp_path / "build",
        binaries=[
            ("libone.so", tmp_path / "x" / "libone.so", "BINARY"),
            ("libtwo.so", tmp_path / "x" / "libtwo.so", "BINARY"),
        ],
    )
    assert licenses.main(["--build", str(build), "--platform", "x", "--out", str(tmp_path / "out.txt")]) == 1
    err = capsys.readouterr().err.splitlines()
    assert len(err) == 2 and all(line.startswith("licences: ") for line in err)


def test_a_file_a_package_wrote_into_its_own_folder_belongs_to_it(tmp_path):
    """A module a package writes into its own folder at run time is not in its RECORD, but it is the package's."""
    generated = PIL_DIR / "gen" / "__init__.py"
    stray = PIL_DIR.parent / "stray_module.py"  # site-packages itself: nobody's
    build = write_tocs(tmp_path / "build", modules=[("PIL.gen", generated)])
    assert "PIL.gen" in by_name(licenses.collect([build]))["pillow"].bundled
    build = write_tocs(tmp_path / "build2", modules=[("stray_module", stray)])
    with pytest.raises(licenses.MissingLicence, match="no installed distribution owns"):
        licenses.collect([build])


def test_the_package_folder_rule_is_only_for_python_modules_of_one_distribution(tmp_path, monkeypatch):
    """A native library a package folder holds outside its RECORD is nobody's; so is a module in a shared folder."""
    copy = Path(websocket.__file__).parent / "libopenssl-copy.so.3"
    build = write_tocs(tmp_path / "build", binaries=[("websocket/libopenssl-copy.so.3", copy, "BINARY")])
    with pytest.raises(licenses.MissingLicence, match="libopenssl-copy.so.3"):
        licenses.collect([build])
    shared = licenses.norm(PIL_DIR)
    real = licenses.package_dirs()
    monkeypatch.setattr(
        licenses, "package_dirs", lambda: {**real, shared: real[shared] + [metadata.distribution("websocket-client")]}
    )
    build = write_tocs(tmp_path / "build2", modules=[("PIL.generated", PIL_DIR / "generated.py")])
    with pytest.raises(licenses.MissingLicence, match="no installed distribution owns"):
        licenses.collect([build])


def test_the_framework_info_plist_on_a_case_folded_path():
    """Windows folds the case of paths (os.path.normcase): the framework's Info.plist is still known."""
    stdlib = licenses.norm(licenses.sysconfig.get_paths()["stdlib"])
    folded = str(BASE / "Resources" / "Info.plist").lower()
    assert licenses.python_part("info.plist", "DATA", folded, stdlib) == (None, None)


def test_standard_modules_that_link_code_without_a_text_here_are_refused(tmp_path):
    dynload = BASE / "lib" / "python3.12" / "lib-dynload"
    names = (
        "_tkinter",
        "_dbm",
        "_gdbm",
        "_crypt",
        "nis",
        "_testcapi",
        "_ctypes_test",
        "xxlimited_35",
        "_xxsubinterpreters",
    )
    binaries = [(f"{m}.so", dynload / f"{m}.cpython-312-x86_64-linux-gnu.so", "EXTENSION") for m in names]
    with pytest.raises(licenses.MissingLicence) as e:
        licenses.collect([write_tocs(tmp_path / "build", binaries=binaries)], windows=False)
    assert len(str(e.value).splitlines()) == len(names)


def test_readline_on_gnu_readline_is_refused():
    stdlib = licenses.norm(licenses.sysconfig.get_paths()["stdlib"])
    assert "GNU readline" in licenses.python_part("readline.so", "EXTENSION", "", stdlib, libedit=False)[0]
    assert licenses.python_part("readline.so", "EXTENSION", "", stdlib, libedit=True) == (None, "readline")
    assert isinstance(licenses.readline_is_libedit(), bool)


# --- the real file lists of CI's interpreters ------------------------------------------------------------------

DATA = Path(__file__).parent / "data"
CPYTHON_3_12_16_BUILTINS = (  # sys.builtin_module_names of uv's CPython 3.12.16 (Linux)
    "_abc _ast _codecs _collections _functools _hashlib _imp _io _locale _operator _signal _sre _ssl _stat _string "
    "_symtable _thread _tokenize _tracemalloc _typing _warnings _weakref atexit builtins errno faulthandler gc "
    "itertools marshal posix pwd sys time"
).split()
CPYTHON_3_12_16_WINDOWS_BUILTINS = (  # sys.builtin_module_names of uv's CPython 3.12.16 (Windows)
    "_abc _ast _bisect _blake2 _codecs _codecs_cn _codecs_hk _codecs_iso2022 _codecs_jp _codecs_kr _codecs_tw "
    "_collections _contextvars _csv _datetime _functools _heapq _imp _io _json _locale _lsprof _md5 _multibytecodec "
    "_opcode _operator _pickle _random _sha1 _sha2 _sha3 _signal _sre _stat _statistics _string _struct _symtable "
    "_thread _tokenize _tracemalloc _typing _warnings _weakref _winapi _xxinterpchannels _xxsubinterpreters array "
    "atexit audioop binascii builtins cmath errno faulthandler gc itertools marshal math mmap msvcrt nt sys time "
    "winreg xxsubtype zlib"
).split()
# what the licence files list for Python (and the bootloader every build has)
PYTHON_PARTS = {"Python", "HACL*", "XZ Utils (liblzma)", "bzip2", "PyInstaller bootloader and run-time"}


def real_build(tmp_path: Path, listing: str) -> Path:
    """A build whose Python files are the real list of an interpreter, laid onto this interpreter's installation."""
    binaries = []
    for line in (DATA / listing).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            kind, relative = line.split("\t")
            binaries.append((relative.rsplit("/", 1)[-1], BASE / relative, kind))
    return write_tocs(tmp_path / "build", modules=[("json", Path(json.__file__))], binaries=binaries)


def test_the_real_windows_build_of_ci_with_uvs_cpython_3_12_16(tmp_path):
    """CI's Windows interpreter: the Python files of a real CI build with it (a list from the sibling System Monitor
    plugin's build, see its header; a realistic input for the rules)."""
    build = real_build(tmp_path, "python-files-windows-cpython-3.12.16.txt")
    found = by_name(licenses.collect([build], windows=True, builtins=CPYTHON_3_12_16_WINDOWS_BUILTINS))
    assert set(found) == PYTHON_PARTS
    assert "_md5" in next(iter(found["HACL*"].bundled))  # built in on Windows


def test_the_real_macos_build_of_ci_with_uvs_cpython_3_12_16(tmp_path):
    """CI's macOS interpreter: the Python files of a real CI build with it (a list from the sibling System Monitor
    plugin's build, see its header; a realistic input for the rules)."""
    build = real_build(tmp_path, "python-files-macos-cpython-3.12.16.txt")
    found = by_name(licenses.collect([build], windows=False, builtins=("_abc", "posix", "sys")))
    assert set(found) == PYTHON_PARTS


def test_namespace_packages_bundle_no_file(tmp_path):
    """PyInstaller lists a namespace package (jaraco, setuptools' vendored ones) as a PYMODULE whose source is "-":
    there is no file to trace, so it needs no licence of its own (its modules are traced one by one)."""
    build = write_tocs(
        tmp_path / "build",
        modules=[("jaraco", "-"), ("jaraco.context", Path(jaraco_context.__file__)), ("json", Path(json.__file__))],
    )
    found = by_name(licenses.collect([build]))
    assert "jaraco-context" in found or "jaraco.context" in found


def test_an_unowned_file_is_named_with_its_entry(tmp_path):
    stray = tmp_path / "elsewhere" / "stray.py"
    stray.parent.mkdir()
    stray.write_text("x = 1\n", encoding="utf-8")
    build = write_tocs(tmp_path / "build", modules=[("stray", stray), ("json", Path(json.__file__))])
    with pytest.raises(licenses.MissingLicence) as info:
        licenses.collect([build])
    assert f"stray ({stray})" in str(info.value) or f"stray ({licenses.norm(stray)})" in str(info.value)
