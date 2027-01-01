"""One local WebView request per process. No server or arbitrary shell commands."""
from __future__ import annotations

import base64
import contextlib
import hashlib
import os
from pathlib import Path
import tempfile
import io
import json
import subprocess
import sys
import uuid

from . import __version__, cli
from .auto_config import load_auto_settings, save_auto_settings
from .config import load_config, save_config, relay_home
from .util import RelayError, atomic_write_bytes
from .i18n import Translator


def invoke(op, argv, lang):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        if argv[0] == "guard":
            code = cli.main(["--lang", lang, *argv])
        else:
            code = cli.main(["--lang", lang, argv[0], "--json", *argv[1:]])
    if code and not (out.getvalue() and op in ("doctor", "auto", "inspect")):
        raise RelayError(err.getvalue().strip() or f"{op} ({code})")
    return json.loads(out.getvalue())


def avatar_path(account_id):
    key = hashlib.sha256(account_id.encode("utf-8")).hexdigest()
    return relay_home() / "avatars" / (key + ".png")


def dispatch(data):
    op = data["op"]
    lang = data.get("lang", "zh-Hans")
    def call(*args):
        return invoke(op, list(args), lang)

    if sys.platform.startswith("linux") and (
        (op == "switch" and data.get("desktop") and data.get("confirmed") is True)
        or (op == "auto" and load_auto_settings()["enabled"])
    ):
        from .codex_env import discover_desktop
        if not discover_desktop().installed:
            raise RelayError(Translator(lang).t("未找到 ChatGPT/Codex 桌面 App"))

    if op == "boot":
        return {"dict": {lang: Translator(lang).messages for lang in ("zh-Hans", "zh-Hant", "ja", "en")},
                "version": __version__, "testing": os.getenv("CODEX_RELAY_TEST_MODE") == "1", "auto": load_auto_settings(),
                "prefs": load_config().get("windows_ui", {})}
    if op == "avatar":
        path = avatar_path(data["id"])
        if data["image"]:
            raw = base64.b64decode(data["image"], validate=True)
            if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                raise RelayError("PNG required")
            atomic_write_bytes(path, raw)
        else:
            path.unlink(missing_ok=True)
        return True
    if op == "guard-status":
        return call("guard", "status")
    if op == "guard":
        return call("guard", "gui-snapshot")
    if op == "guard-settings":
        from desktop_guard import settings
        from .guard_cli import default_state_dir
        return settings.write(default_state_dir() / "settings.json", data["settings"])
    if op == "prefs":
        config = load_config()
        config["windows_ui"] = {key: data[key] for key in ("lang", "theme", "quota")}
        config["windows_ui"]["numbers"] = data.get("numbers", "full")
        save_config(config)
        return config["windows_ui"]
    if op == "settings":
        values = {k: data[k] for k in ("interval", "enabled", "strategy", "remaining_threshold", "allow_chatgpt_restart")}
        if data.get("thread"):
            uuid.UUID(data["thread"])
        if "prompt" in data:
            values["prompt"] = data["prompt"]
        save_auto_settings(dict(values, thread_id=data.get("thread", "")))
        return load_auto_settings()
    if op == "auto":
        return call("auto", "--once", "--respect-settings", "--allow-chatgpt-restart", "--yes")
    if op == "usage":
        return call("usage")
    if op == "list":
        result = call("list", *(["--refresh"] if data.get("refresh") else []))
        for profile in result["profiles"]:
            path = avatar_path(profile["id"])
            if path.is_file():
                profile["avatar"] = base64.b64encode(path.read_bytes()).decode("ascii")
        return result
    if op == "status":
        result = call("status")
        return {key: result.get(key) for key in ("auth_present", "desktop_running", "last_switch", "codex_home", "relay_home")}
    if op in ("doctor", "activity"):
        return call(op)
    if op == "sessions":
        result = call("sessions", "--limit", "0")
        if sys.platform.startswith("linux"):
            # WebKitGTK sizes the native popup from the longest option.
            for thread in result["threads"]:
                title = " ".join(thread["title"].split())
                thread["title"] = title if len(title) <= 128 else title[:125].rstrip() + "..."
        return result
    if op == "inspect":
        return call("inspect", "--", str(uuid.UUID(data["thread"])))
    if op == "label":
        return call("label", "--", data["alias"], data["name"])
    if op in ("add", "capture"):
        alias = data["alias"].strip()
        if not alias:
            aliases = {p["alias"].lower() for p in call("list")["profiles"]}
            number = len(aliases) + 1
            while f"account{number}" in aliases:
                number += 1
            alias = f"account{number}"
        return call("add", *(["--capture"] if op == "capture" else ["--device"] if data.get("device") else []), "--", alias)
    if data.get("confirmed") is True:
        thread = str(uuid.UUID(data["thread"])) if data.get("thread") else "none"
        if op in ("guard-start", "guard-stop") and thread != "none":
            return call("guard", "--host", data["host"], "background" if op == "guard-start" else "stop", thread)
        if op == "restart":
            return call("restart", "--allow-chatgpt-restart", "--thread=" + thread)
        if op in ("folder", "docs"):
            target = str(relay_home()) if op == "folder" else "https://github.com/xiaodianshiuwu/codex-account-relay#readme"
            if sys.platform == "win32":
                os.startfile(target)
            else:
                subprocess.run(["xdg-open", target], check=True, timeout=10, capture_output=True)
            return True
        if op == "open" and thread != "none":
            return call("resume", "--desktop", "--allow-chatgpt-restart", "--", thread)
        if op == "switch":
            options = ["--desktop", "--allow-chatgpt-restart"] if data["desktop"] else ["--cli"]
            if data["desktop"] and thread != "none" and data.get("prompt", "").strip():
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "prompt.txt"
                    path.write_text(data["prompt"], encoding="utf-8")
                    return call("switch", *options, "--continue-prompt-file", str(path),
                                f"--thread={thread}", "--", data["alias"])
            return call("switch", *options, f"--thread={thread}", "--", data["alias"])
    raise RelayError("Unknown or unconfirmed action")


def main():
    try:
        result = {"value": dispatch(json.loads(sys.stdin.buffer.read()))}
    except (Exception, SystemExit) as exc:
        result = {"error": str(exc)}
    sys.stdout.buffer.write(json.dumps(result, allow_nan=False).encode("utf-8"))


if __name__ == "__main__":
    main()
