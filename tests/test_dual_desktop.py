import contextlib
import io
import json
import os
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from codex_relay import codex_env
from codex_relay.auto_config import load_auto_settings, save_auto_settings
from codex_relay.authfile import write_auth
from codex_relay.cli import _auto_once, EXIT_BLOCKED
from codex_relay.util import RelayError
from codex_relay.windows_bridge import dispatch
from tests.helpers import make_auth, new_store, write_state_db


class DesktopRegressionTests(unittest.TestCase):
    def setUp(self):
        self.store = new_store()
        self.paths = self.store.paths
        self.enterContext(patch.dict(os.environ, CODEX_HOME=str(self.paths.codex_home),
                                     CODEX_RELAY_HOME=str(self.paths.relay_home), CODEX_RELAY_TEST_MODE="1"))

    def test_packaged_process_family_and_independent_cli(self):
        commands = [
            '"C:/Program Files/WindowsApps/OpenAI.Codex_1_x64__test/app/Codex.exe"',
            '"C:/Program Files/WindowsApps/OpenAI.Codex_1_x64__test/app/Codex.exe" --type=renderer',
            'C:/Local/OpenAI/Codex/bin/hash/codex.exe app-server --listen stdio://',
            'C:/Tools/codex.exe app-server',
        ]
        data = [{"ProcessId": i+1, "ParentProcessId": parent, "CommandLine": cmd}
                for i, (parent, cmd) in enumerate(zip([0, 1, 1, 0], commands))]
        with patch("shutil.which", return_value="powershell.exe"), patch("subprocess.run", return_value=Namespace(stdout=json.dumps(data))):
            roles = [p.role for p in codex_env._windows_process_table()]
        self.assertEqual(roles, ["desktop-main", "desktop-helper", "desktop-app-server", "cli-app-server"])

    def test_config_corruption_is_preserved(self):
        path = self.paths.relay_home / "auto.json"
        for value in ("[1]", "{", '{"enabled":true,"interval":'+("9"*401)+"}"):
            path.write_text(value)
            self.assertFalse(load_auto_settings(path)["enabled"])
            with self.assertRaises(RelayError):
                save_auto_settings({"enabled": True}, path)
            self.assertEqual(path.read_text(), value)

    def test_rotation_cannot_change_profile_identity(self):
        account = self.store.add_profile("one", make_auth("one"))
        old = self.store.secret_path(account["id"]).read_bytes()
        with self.assertRaises(RelayError):
            self.store.persist_profile_auth(account, make_auth("two"))
        self.assertEqual(self.store.secret_path(account["id"]).read_bytes(), old)

    def test_damaged_state_is_not_silently_emptied(self):
        self.paths.state_path.write_text('{"profiles":{}}')
        with self.assertRaises(RelayError):
            self.store.reload()

    def test_latest_backup_survives_clock_change(self):
        self.store.state["settings"]["backup_keep"] = 1
        old = self.store.backup("old")
        os.utime(old, (2000000000, 2000000000))
        self.assertTrue((self.store.backup("new") / "meta.json").is_file())

    def test_auto_cancels_when_account_changed_during_refresh(self):
        a = self.store.add_profile("first", make_auth("a"))
        b = self.store.add_profile("second", make_auth("b"))
        a["usage"] = {"primary": {"used_percent": 99}}
        b["usage"] = {"primary": {"used_percent": 10}}
        self.store.save_state()
        write_auth(self.paths.auth_path, make_auth("a"))
        def refresh(store, profile, **kw):
            if profile["id"] == a["id"]:
                write_auth(store.paths.auth_path, make_auth("b"))
        out = io.StringIO()
        with patch("codex_relay.cli.refresh_usage", side_effect=refresh), patch("codex_relay.cli.switch") as switch, contextlib.redirect_stdout(out):
            result = _auto_once(self.store, Namespace(json=True, prompt="", dry_run=False, strategy="best", yes=True, allow_chatgpt_restart=True))
        self.assertEqual(result, EXIT_BLOCKED)
        self.assertEqual(json.loads(out.getvalue())["reason"], "accounts-changed")
        switch.assert_not_called()

    def test_auto_can_select_zero_quota_target_without_candidate_requests(self):
        first = self.store.add_profile("first", make_auth("a"))
        second = self.store.add_profile("second", make_auth("b"))
        for profile in (first, second):
            profile["usage"] = {"primary": {"used_percent": 100}}
        second["status"] = "needs_relogin"
        self.store.save_state()
        write_auth(self.paths.auth_path, make_auth("a"))
        with patch("codex_relay.cli.refresh_usage") as refresh, patch(
            "codex_relay.cli.switch", return_value={"changed": True}
        ) as change, contextlib.redirect_stdout(io.StringIO()):
            _auto_once(self.store, Namespace(json=True, prompt="", dry_run=False, strategy="next"))
        self.assertEqual(change.call_args.args[1].target, "second")
        refresh.assert_called_once()
        self.assertEqual(refresh.call_args.args[1]["id"], first["id"])

    def test_bridge_real_capture_label_and_sessions(self):
        write_auth(self.paths.auth_path, make_auth("one"))
        self.assertTrue(dispatch(dict(op="capture", alias="work"))["captured"])
        dispatch(dict(op="label", alias="work", name="演示" * 50))
        item = dispatch(dict(op="list"))["profiles"][0]
        self.assertTrue(item["active"])
        self.assertEqual(item["display_name"], "演示" * 50)
        tid = "11111111-1111-4111-8111-111111111111"
        write_state_db(self.paths, [dict(id=tid, rollout_path="gone.jsonl")])
        self.assertEqual(dispatch(dict(op="sessions"))["threads"][0]["id"], tid)
        self.assertFalse(dispatch(dict(op="inspect", thread=tid))["available"])

    def test_linux_session_labels_fit_native_popup(self):
        from codex_relay.threads import list_threads
        title = "会话\n" + "x" * 41545
        write_state_db(self.paths, [dict(id="long", title=title, rollout_path="a.jsonl"),
                                    dict(id="short", title="y" * 128, rollout_path="b.jsonl")])
        with patch("sys.platform", "linux"):
            labels = {t["id"]: t["title"] for t in dispatch(dict(op="sessions"))["threads"]}
        self.assertEqual(labels["long"], "会话 " + "x" * 122 + "...")
        self.assertEqual(labels["short"], "y" * 128)
        self.assertEqual(next(t.title for t in list_threads(self.paths) if t.id == "long"), title)

    def test_optional_alias_unicode_and_duplicate_display_names(self):
        for i, alias in enumerate(["", "工作 账号" * 30]):
            write_auth(self.paths.auth_path, make_auth(f"user-{i}"))
            result = dispatch(dict(op="capture", alias=alias))
            actual = result["profile"]["alias"]
            self.assertEqual(actual, alias or "account1")
            dispatch(dict(op="label", alias=actual, name="同名"))
        self.assertEqual(len(dispatch(dict(op="list"))["profiles"]), 2)

    def test_bridge_rejects_unconfirmed_actions(self):
        for op in ("switch", "open", "export"):
            with self.assertRaises(RelayError):
                dispatch(dict(op=op))

    def test_bridge_preferences_and_auto_settings(self):
        dispatch(dict(op="prefs", lang="ja", quota="used", theme="light"))
        dispatch(dict(op="settings", enabled=False, allow_chatgpt_restart=False,
                      strategy="best", remaining_threshold=4.5, interval=0.75))
        boot = dispatch(dict(op="boot"))
        self.assertEqual(boot["prefs"]["lang"], "ja")
        self.assertEqual(boot["auto"]["interval"], 0.75)
        self.assertEqual(boot["dict"]["en"]["设置"], "Settings")

    @unittest.skipUnless(__import__("sys").version_info >= (3, 14), "stdlib zstd")
    def test_rollout_metrics_survive_compression_and_detect_corruption(self):
        from compression import zstd
        from tests.helpers import write_rollout
        from codex_relay.reporting import inspect_thread
        file = self.paths.codex_home / "demo.jsonl"
        write_state_db(self.paths, [dict(id="thread", rollout_path=str(file))])
        write_rollout(file)
        old = inspect_thread(self.store, "thread")["metrics"]
        packed = file.with_suffix(".jsonl.zst")
        packed.write_bytes(zstd.compress(file.read_bytes()))
        file.unlink()
        new = inspect_thread(self.store, "thread")["metrics"]
        self.assertEqual(new["totals"], old["totals"])
        self.assertEqual(new["turns"], old["turns"])
        packed.write_bytes(b"broken")
        with self.assertRaises(RelayError):
            inspect_thread(self.store, "thread")

    def test_windows_guard_prompt_and_avatar(self):
        import base64
        from tests.guard.fixture import THREAD
        args = dict(op="settings", enabled=False, allow_chatgpt_restart=False, thread=THREAD,
                    interval=3.5, remaining_threshold=3, strategy="best", prompt="继续\n第二行")
        self.assertEqual(dispatch(args)["prompt"], args["prompt"])
        with patch("codex_relay.windows_bridge.invoke", return_value={}) as invoke:
            dispatch(dict(op="auto"))
            self.assertNotIn("--prompt=", invoke.call_args.args[1])
        self.assertEqual(dispatch(dict(args, thread=""))["thread_id"], "")
        config = dict(threshold=4, resumeRemaining=9, interval=2.5, continuation="继续测试")
        self.assertEqual(dispatch(dict(op="guard-settings", settings=config)), config)
        self.assertEqual(dispatch(dict(op="guard-status")), [])
        with self.assertRaises(RelayError):
            dispatch(dict(op="guard-start", host="local", thread=THREAD))
        write_auth(self.paths.auth_path, make_auth("one"))
        profile = dispatch(dict(op="capture",alias="profile"))["profile"]
        image = base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()
        dispatch(dict(op="avatar",id=profile["id"],image=image))
        self.assertEqual(dispatch(dict(op="list"))["profiles"][0]["avatar"], image)
        dispatch(dict(op="avatar",id=profile["id"],image=""))
        self.assertNotIn("avatar",dispatch(dict(op="list"))["profiles"][0])
