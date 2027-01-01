"""Build a self-contained Linux x64 folder on any Go host.

Downloads the CPython 3.14 install_only_stripped runtime from
astral-sh/python-build-standalone, verifies its SHA-256 and packs it as
runtime/ next to the Go WebView GUI binary, so install.sh never needs a
system Python.
"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
URL = ("https://github.com/astral-sh/python-build-standalone/releases/download/"
       "20261215/cpython-3.14.11%2B20261215-x86_64-unknown-linux-gnu-"
       "install_only_stripped.tar.gz")
SHA = "af8720bd1e0d71d84f3da6cbf0d8ac93fc1bc381e868f173c880a3f134bd0b19"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unpack_runtime(archive: Path, runtime: Path) -> None:
    with tempfile.TemporaryDirectory(dir=runtime.parent) as tmp:
        stage = Path(tmp)
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(stage, filter="data")
        source = stage / "python" / "install"
        if not source.is_dir():
            source = stage / "python"
        if not source.is_dir():
            source = stage
        runtime.mkdir(parents=True, exist_ok=True)
        for child in source.iterdir():
            shutil.move(str(child), runtime / child.name)


def build() -> None:
    app_name = os.getenv("RELAY_LINUX_APP", "CodexRelay")
    gui_name = os.getenv("RELAY_LINUX_GUI", "codex-relay-gui")
    zip_name = os.getenv("RELAY_LINUX_ZIP", "CodexRelay-Linux-x64")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dist) as tmp:
        app = Path(tmp) / app_name
        app.mkdir(parents=True, exist_ok=True)
        runtime = app / "runtime"
        archive = Path(os.getenv("RELAY_LINUX_PYTHON", Path(tmp) / "python.tar.gz"))
        if not archive.exists():
            urllib.request.urlretrieve(URL, archive)
        if _sha256(archive) != SHA:
            raise ValueError("Python runtime checksum mismatch")
        _unpack_runtime(archive, runtime)
        for package in ("codex_relay", "desktop_guard"):
            shutil.copytree(ROOT / package, app / package,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copytree(ROOT / "i18n", app / "i18n",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copytree(ROOT / "linux", app / "linux")
        shutil.copytree(ROOT / "licenses", app / "licenses")
        for name in ("install.sh", "LICENSE", "THIRD_PARTY_NOTICES.md", "README.md"):
            shutil.copy2(ROOT / name, app / name)
        win = ROOT / "windows"
        env = dict(os.environ, GOOS="linux", GOARCH="amd64", CGO_ENABLED="1")
        if shutil.which("pkg-config") and subprocess.run(
                ["pkg-config", "--exists", "webkit2gtk-4.1"]).returncode == 0:
            # webview_go asks pkg-config for 4.0. Both GTK 3 variants expose the same API.
            shim = Path(tmp) / "pkgconfig"
            shim.mkdir()
            (shim / "webkit2gtk-4.0.pc").write_text(
                "Name: WebKitGTK\nDescription: GTK 3\nVersion: 4.1\n"
                "Requires: webkit2gtk-4.1\n", encoding="utf-8")
            env["PKG_CONFIG_PATH"] = str(shim) + os.pathsep + env.get("PKG_CONFIG_PATH", "")
            env["CGO_CXXFLAGS"] = env.get("CGO_CXXFLAGS", "") + " -DRELAY_WEBKIT_41"
        subprocess.run(["go", "build", "-trimpath", "-buildvcs=false",
                        "-o", str(app / gui_name), "."], env=env, cwd=win, check=True)
        module = subprocess.check_output(
            ["go", "list", "-m", "-f", "{{.Dir}}", "github.com/webview/webview_go"],
            cwd=win, env=env, text=True).strip()
        shutil.copy2(Path(module) / "LICENSE", app / "licenses" / "LICENSE.webview_go")
        shutil.make_archive(str(dist / zip_name), "zip", tmp, app.name)


if __name__ == "__main__":
    build()