"""Build a self-contained Windows x64 folder on any Go host."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip"
SHA = "76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0"


def build():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dist) as tmp:
        app = Path(tmp) / "Codex Relay"
        runtime = app / "runtime"
        archive = Path(os.getenv("RELAY_WIN_PYTHON", Path(tmp) / "python.zip"))
        if not archive.exists():
            urllib.request.urlretrieve(URL, archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA:
            raise ValueError("Python runtime checksum mismatch")
        with zipfile.ZipFile(archive) as z:
            z.extractall(runtime)
        for package in ("codex_relay", "desktop_guard"):
            shutil.copytree(ROOT / package, runtime / package,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "portable_gui.py", ".state"))
        shutil.copy2(ROOT / "i18n/cli.json", runtime / "codex_relay/resources")
        for name in ("LICENSE", "THIRD_PARTY_NOTICES.md", "docs/PLATFORMS.md"):
            shutil.copy2(ROOT / name, app)
        shutil.copytree(ROOT / "licenses", app / "licenses")
        win = ROOT / "windows"
        env = dict(os.environ, GOOS="windows", GOARCH="amd64", CGO_ENABLED="0")
        modules = subprocess.check_output(["go", "list", "-m", "-f", "{{.Dir}}", "all"], cwd=win, env=env, text=True)
        for folder in modules.splitlines()[1:]:
            if folder and (Path(folder) / "LICENSE").is_file():
                shutil.copy2(Path(folder) / "LICENSE", app / "licenses" / (Path(folder).name + ".txt"))
        subprocess.run(["go", "build", "-trimpath", "-buildvcs=false", "-ldflags=-H=windowsgui -s -w",
                        "-o", str(app / "CodexRelay.exe"), "."], env=env, cwd=win, check=True)
        shutil.make_archive(str(dist / "CodexRelay-Windows-x64"), "zip", tmp, app.name)


if __name__ == "__main__":
    build()
