from __future__ import annotations

import os
import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import codex_env
from .store import Store
from .jwt import extract_identity
from .threads import get_thread, most_recent_thread
from .util import atomic_write_bytes, RelayError, now_iso, redact, safe_unlink


@dataclass
class SwitchOptions:
    target: str
    mode: str = "desktop"  # desktop | cli | none
    thread: Optional[str] = "last"
    force: bool = False
    verify: bool = True
    restart: bool = True
    # Legacy arguments retained for existing callers.
    allow_chatgpt_restart: bool = False
    dry_run: bool = False
    confirmed_idle: bool = False
    operation_guard: Optional[Callable[[], bool]] = None


def _identity_of(profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not profile:
        return {}
    return {
        "alias": profile.get("alias"),
        "email": profile.get("email"),
        "account_id": profile.get("account_id"),
    }


def resolve_thread(store: Store, thread_option: Optional[str]) -> Optional[str]:
    if not thread_option or thread_option == "none":
        return None
    if thread_option == "last":
        last = store.state.get("last_thread_id")
        if last:
            thread = get_thread(store.paths, str(last))
            if thread:
                return thread.id
        recent = most_recent_thread(store.paths, cwd=os.getcwd()) or most_recent_thread(store.paths)
        return recent.id if recent else None
    return thread_option


def current_for_switch(store: Store, snapshot: Optional[bytes] = None) -> Optional[Dict[str, Any]]:
    """Best-effort lookup for display and caching only, never a switch gate."""
    try:
        auth = json.loads(snapshot) if snapshot is not None else store.current_auth()
        account_id = extract_identity(auth or {}).get("account_id")
        if account_id:
            return next((p for p in store.profiles() if p.get("account_id") == account_id), None)
    except (RelayError, TypeError, ValueError, AttributeError):
        pass
    return None


def _snapshot_and_write(store: Store, target_profile: Dict[str, Any]) -> Dict[str, Any]:
    try:
        snapshot = store.paths.auth_path.read_bytes()
    except FileNotFoundError:
        snapshot = b""
    previous = current_for_switch(store, snapshot)
    data = store.secret_path(str(target_profile["id"])).read_bytes()
    # The full original file (including an unmanaged session) is already in
    # the transaction backup. Preserve rotated bytes for managed profiles.
    if previous and previous["id"] != target_profile["id"]:
        atomic_write_bytes(store.secret_path(str(previous["id"])), snapshot, mode=0o600)
    atomic_write_bytes(store.paths.auth_path, data, mode=0o600)
    store.set_active(target_profile)
    return {"previous_profile": previous}


def _rollback(
    store: Store,
    backup: Optional[Path],
    restarted: bool,
    launch_attempted: bool = False,
) -> List[str]:
    notes: List[str] = []
    if backup is None:
        if restarted:
            try:
                codex_env.launch_desktop()
                notes.append("尚未替换 auth.json；已重新启动 ChatGPT App")
            except RelayError as exc:
                notes.append(f"重新启动 App 失败：{redact(str(exc))}")
        else:
            notes.append("尚未替换 auth.json，无需回滚")
        return notes
    # `open` can report an error after the app has already started. Stop any
    # such instance before restoring credentials: if it cannot be stopped,
    # abort the rollback rather than overwrite auth.json while the app is
    # still able to write the target account's refreshed tokens.
    if (restarted or launch_attempted) and codex_env.desktop_bundle_processes():
        codex_env.quit_desktop(timeout=20.0, force=False)
    backup_auth = backup / "auth.json"
    if backup_auth.exists():
        data = backup_auth.read_bytes()
        from .util import atomic_write_bytes

        atomic_write_bytes(store.paths.auth_path, data, mode=0o600)
        notes.append("已恢复切换前的 auth.json")
    else:
        safe_unlink(store.paths.auth_path)
        notes.append("切换前没有 auth.json，已移除新写入的文件")
    backup_state = backup / "state.json"
    if backup_state.exists():
        from .util import atomic_write_bytes
        atomic_write_bytes(store.paths.state_path, backup_state.read_bytes(), mode=0o600)
        store.reload()
        notes.append("已恢复切换前的 state.json")
    if restarted and not codex_env.desktop_bundle_processes():
        try:
            codex_env.launch_desktop()
            notes.append("已重新启动 ChatGPT App")
        except RelayError as exc:
            notes.append(f"回滚时启动 App 失败：{redact(str(exc))}")
    return notes


ProgressCallback = Callable[[str, str], None]


def _progress(callback: Optional[ProgressCallback], stage: str, message: str) -> None:
    if callback is not None:
        try:
            callback(stage, message)
        except Exception:
            pass


def switch(
    store: Store,
    options: SwitchOptions,
    progress: Optional[ProgressCallback] = None,
) -> Dict[str, Any]:
    started = time.monotonic()
    target = store.resolve(options.target)
    try:
        thread_id = resolve_thread(store, options.thread)
    except (RelayError, OSError, ValueError):
        thread_id = None
    _progress(progress, "resolve", f"已找到账号 {target.get('alias')}")

    active = current_for_switch(store)
    target_is_active = bool(active and active.get("id") == target.get("id"))
    notes: List[str] = []
    restart = options.mode == "desktop" and options.restart
    if target_is_active:
        if restart and thread_id and not options.dry_run:
            with codex_env.process_control_allowed(True):
                codex_env.open_thread_deeplink(thread_id)
            store.state["last_thread_id"] = thread_id
            store.save_state()
        _progress(progress, "done", "目标账号已经是当前账号")
        return {
            "ok": True,
            "changed": False,
            "reason": "dry-run" if options.dry_run else "already-active",
            "account": _identity_of(target),
            "target": _identity_of(target),
            "thread_id": thread_id,
            "duration_ms": int((time.monotonic() - started) * 1000),
            "notes": notes,
        }

    if options.dry_run:
        _progress(progress, "done", "演练完成，未改动任何凭据或进程")
        return {
            "ok": True,
            "changed": False,
            "reason": "dry-run",
            "target": _identity_of(target),
            "thread_id": thread_id,
            "mode": options.mode,
            "usage": target.get("usage"),
            "notes": notes,
            "duration_ms": int((time.monotonic() - started) * 1000),
        }

    if options.operation_guard is not None and not options.operation_guard():
        raise RelayError("Automation settings changed before switching; account unchanged")
    desktop_was_running = restart and (codex_env.app_running() or bool(codex_env.desktop_bundle_processes()))
    app_server_pid: Optional[int] = None
    thread_resume_error: Optional[str] = None
    # Safety backup before stopping the app, then a second exact backup after
    # the app has stopped (it may refresh tokens while shutting down).
    store.backup("pre-switch")
    backup: Optional[Path] = None
    restarted = False
    launch_attempted = False
    previous_control = os.environ.get("CODEX_RELAY_ALLOW_PROCESS_CONTROL")
    if restart:
        os.environ["CODEX_RELAY_ALLOW_PROCESS_CONTROL"] = "1"
    try:
        if options.mode == "desktop" and desktop_was_running:
            _progress(progress, "quit", "正在安全退出 ChatGPT App")
            notes.extend(codex_env.quit_desktop(timeout=20.0, force=options.force))
            restarted = True
            _progress(progress, "quit-done", "ChatGPT App 已退出")
        _progress(progress, "backup", "正在备份凭据与状态")
        backup = store.backup("switch")
        _progress(progress, "write", "正在写入目标账号凭据")
        written = _snapshot_and_write(store, target)
        if options.mode == "desktop" and options.restart:
            _progress(progress, "launch", "正在启动 ChatGPT App")
            launch_attempted = True
            codex_env.launch_desktop()
            restarted = True
            if thread_id:
                _progress(progress, "resume", "正在恢复原会话")
                try:
                    codex_env.open_thread_deeplink(thread_id)
                except (RelayError, OSError) as exc:
                    thread_resume_error = str(redact(str(exc))) or "未能确认原聊天已打开"
                    notes.append(thread_resume_error)
                else:
                    store.state["last_thread_id"] = thread_id

        store.state["last_switch"] = {
            "at": now_iso(),
            "from": _identity_of(written.get("previous_profile")),
            "to": _identity_of(target),
            "mode": options.mode,
            "thread_id": thread_id,
            "backup": str(backup),
            "app_server_pid": app_server_pid,
        }
        store.save_state()
        result = {
            "ok": True,
            "changed": True,
            "from": _identity_of(written.get("previous_profile")),
            "to": _identity_of(target),
            "mode": options.mode,
            "thread_id": thread_id,
            "app_server_pid": app_server_pid,
            "duration_ms": int((time.monotonic() - started) * 1000),
            "backup": str(backup),
            "thread_resume_error": thread_resume_error,
            "notes": notes,
        }
        store.journal(
            {
                "event": "switch",
                "ok": True,
                "from": result["from"],
                "to": result["to"],
                "mode": options.mode,
                "thread_id": thread_id,
                "app_server_pid": app_server_pid,
                "duration_ms": result["duration_ms"],
                "backup": str(backup),
                "thread_resume_error": thread_resume_error,
            }
        )
        _progress(progress, "done", "切换完成")
        return result
    except BaseException as exc:
        # Also unwind interrupted transactions before reporting cancellation.
        # Only relaunch if this transaction actually stopped/started the app.
        # In cli/none mode with --force, a running app must be left alone.
        try:
            rollback_notes = _rollback(
                store,
                backup,
                restarted=restarted,
                launch_attempted=launch_attempted,
            )
        except Exception as rollback_error:
            rollback_notes = [
                f"自动回滚未完成：{redact(str(rollback_error))}；"
                f"auth.json 可能仍为目标账号，请先退出 ChatGPT 再重试；备份保留于 {backup}"
            ]
        safe_exc = str(redact(str(exc)))
        rollback_notes = [str(redact(note)) for note in rollback_notes]
        store.journal(
            {
                "event": "switch",
                "ok": False,
                "target": _identity_of(target),
                "mode": options.mode,
                "thread_id": thread_id,
                "error": safe_exc[:500],
                "rollback": rollback_notes,
            }
        )
        message = f"切换失败：{safe_exc}"
        if rollback_notes:
            message += "\n回滚：" + "；".join(rollback_notes)
        raise RelayError(message) from exc
    finally:
        if previous_control is None:
            os.environ.pop("CODEX_RELAY_ALLOW_PROCESS_CONTROL", None)
        else:
            os.environ["CODEX_RELAY_ALLOW_PROCESS_CONTROL"] = previous_control
