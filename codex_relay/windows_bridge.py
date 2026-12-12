"""One local WebView request per process. No server or arbitrary shell commands."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import uuid

from . import __version__, cli
from .auto_config import load_auto_settings, save_auto_settings
from .config import load_config, save_config
from .util import RelayError
from .i18n import Translator


def invoke(op, argv, lang):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(["--lang", lang, *argv, "--json"] if "--" not in argv
                        else ["--lang", lang, argv[0], "--json", *argv[1:]])
    if code and not (out.getvalue() and op in ("doctor", "auto", "inspect")):
        raise RelayError(err.getvalue().strip() or f"{op} ({code})")
    return json.loads(out.getvalue())


def dispatch(data):
    op = data["op"]
    lang = data.get("lang", "zh-Hans")
    def call(*args):
        return invoke(op, list(args), lang)

    if op == "boot":
        return {"dict": {lang: Translator(lang).messages for lang in ("zh-Hans", "zh-Hant", "ja", "en")},
                "version": __version__, "auto": load_auto_settings(),
                "prefs": load_config().get("windows_ui", {})}
    if op == "prefs":
        config = load_config()
        config["windows_ui"] = {key: data[key] for key in ("lang", "theme", "quota")}
        save_config(config)
        return config["windows_ui"]
    if op == "settings":
        values = {k: data[k] for k in ("interval", "enabled", "strategy", "remaining_threshold", "allow_chatgpt_restart")}
        if data.get("thread"):
            uuid.UUID(data["thread"])
        save_auto_settings(dict(values, thread_id=data.get("thread", ""), prompt=""))
        return load_auto_settings()
    if op == "auto":
        settings = load_auto_settings()
        if settings["prompt"].strip():
            raise RelayError("Original-chat IPC requires macOS")
        return call("auto", "--once", "--respect-settings", "--allow-chatgpt-restart", "--yes", "--prompt=")
    if op == "list":
        return call("list", *(["--refresh"] if data.get("refresh") else []))
    if op == "status":
        result = call("status")
        return {key: result.get(key) for key in ("auth_present", "desktop_running", "last_switch", "codex_home", "relay_home")}
    if op in ("doctor", "activity"):
        return call(op)
    if op == "sessions":
        return call("sessions", "--limit", "0")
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
        return call("add", *(["--capture"] if op == "capture" else []), "--", alias)
    if data.get("confirmed") is True:
        thread = str(uuid.UUID(data["thread"])) if data.get("thread") else "none"
        if op == "open" and thread != "none":
            return call("resume", "--desktop", "--allow-chatgpt-restart", "--", thread)
        if op == "switch":
            options = ["--desktop", "--allow-chatgpt-restart"] if data["desktop"] else ["--cli"]
            if data.get("idle") and data["desktop"]:
                options.append("--confirm-idle")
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
