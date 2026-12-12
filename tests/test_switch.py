from __future__ import annotations

import os
from contextlib import ExitStack
import unittest
from datetime import datetime
from unittest.mock import patch

from codex_relay.authfile import read_auth, write_auth
from codex_relay.codex_env import ProcessInfo, _child_process_env
from codex_relay.store import Store
from codex_relay.switch import SwitchOptions, _rollback, switch
from codex_relay.util import RelayError

from tests.helpers import (
    make_auth,
    new_store,
    write_active_turn,
    write_rollout,
    write_state_db,
)


class SwitchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store: Store = new_store()
        self.auth_a = make_auth("acct-a", "a@example.com", refresh_token="refresh-a")
        self.auth_b = make_auth("acct-b", "b@example.com", refresh_token="refresh-b")
        self.profile_a = self.store.add_profile("a", self.auth_a)
        self.profile_b = self.store.add_profile("b", self.auth_b)
        write_auth(self.store.paths.auth_path, self.auth_a)
        self.store.state["active_profile_id"] = self.profile_a["id"]
        self.store.save_state()

    def _common_patches(self):
        process = ProcessInfo(
            pid=4242,
            ppid=1,
            started=datetime.now(),
            command="fake app-server",
            role="desktop-app-server",
        )
        return [
            patch("codex_relay.switch.preflight_processes", return_value=[]),
            patch("codex_relay.switch.codex_env.app_running", return_value=False),
            patch("codex_relay.switch.codex_env.desktop_bundle_processes", return_value=[]),
            patch("codex_relay.switch.codex_env.quit_desktop", return_value=[]),
            patch("codex_relay.switch.codex_env.stop_daemon", return_value=(False, "未运行")),
            patch("codex_relay.switch.codex_env.launch_desktop", return_value=None),
            patch(
                "codex_relay.switch.codex_env.wait_for_desktop_app_server",
                return_value=process,
            ),
            patch("codex_relay.switch.codex_env.open_thread_deeplink", return_value=None),
        ]

    def test_child_launch_env_strips_relay_flags(self) -> None:
        old = {
            key: os.environ.get(key)
            for key in ("CODEX_RELAY_ALLOW_PROCESS_CONTROL", "CODEX_RELAY_TEST_MODE")
        }
        os.environ["CODEX_RELAY_ALLOW_PROCESS_CONTROL"] = "1"
        os.environ["CODEX_RELAY_TEST_MODE"] = "1"
        try:
            env = _child_process_env()
            self.assertNotIn("CODEX_RELAY_ALLOW_PROCESS_CONTROL", env)
            self.assertNotIn("CODEX_RELAY_TEST_MODE", env)
        finally:
            for key, value in old.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_switch_writes_target_and_restores_thread(self) -> None:
        patches = self._common_patches()
        for item in patches:
            item.start()
        try:
            with patch("codex_relay.switch.codex_env.open_thread_deeplink") as deeplink:
                result = switch(
                    self.store,
                    SwitchOptions(target="b", mode="desktop", thread="none", verify=False, allow_chatgpt_restart=True),
                )
        finally:
            for item in patches:
                item.stop()
        self.assertTrue(result["ok"])
        self.assertTrue(result["changed"])
        self.assertEqual(result["to"]["alias"], "b")
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-b")
        self.assertEqual(self.store.state["active_profile_id"], self.profile_b["id"])
        self.assertEqual(self.store.journal_tail(1)[0]["event"], "switch")

    def test_switch_rolls_back_on_launch_failure(self) -> None:
        patches = self._common_patches()
        for item in patches:
            item.start()
        try:
            with patch(
                "codex_relay.switch.codex_env.launch_desktop",
                side_effect=RelayError("launch failed"),
            ):
                with self.assertRaises(RelayError):
                    switch(
                        self.store,
                        SwitchOptions(target="b", mode="desktop", thread="none", verify=False, allow_chatgpt_restart=True),
                    )
        finally:
            for item in patches:
                item.stop()
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-a")
        self.assertEqual(self.store.state["active_profile_id"], self.profile_a["id"])
        last = self.store.journal_tail(1)[0]
        self.assertFalse(last["ok"])

    def _switch_with_chat(self, stack, *, renderer_ready, open_error=None, server_alive=True):
        for mock in self._common_patches():
            stack.enter_context(mock)
        stack.enter_context(patch("codex_relay.switch.codex_env.daemon_running", return_value=False))
        stack.enter_context(patch("codex_relay.switch.resolve_thread", return_value="selected-chat"))
        server = ProcessInfo(4242, 1, datetime.now(), "fake app-server", "desktop-app-server")
        stack.enter_context(patch(
            "codex_relay.switch.codex_env.wait_for_desktop_app_server", return_value=server
        ))
        stack.enter_context(patch(
            "codex_relay.switch.codex_env.desktop_app_server_processes",
            return_value=[server] if server_alive else [],
        ))
        renderer = stack.enter_context(patch(
            "codex_relay.switch.codex_env.wait_for_desktop_renderer", return_value=renderer_ready
        ))
        deeplink = stack.enter_context(patch(
            "codex_relay.switch.codex_env.open_thread_deeplink", side_effect=open_error
        ))
        self.store.state["last_thread_id"] = "previous-chat"
        self.store.save_state()
        options = SwitchOptions(
            target="b", mode="desktop", verify=False, confirmed_idle=True, allow_chatgpt_restart=True
        )
        return options, renderer, deeplink

    def _assert_partial_switch(self, result, warning):
        self.assertTrue(result["ok"])
        self.assertTrue(result["changed"])
        self.assertIn(warning, result["thread_resume_error"])
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-b")
        self.assertEqual(self.store.state["active_profile_id"], self.profile_b["id"])
        self.assertEqual(self.store.state["last_thread_id"], "previous-chat")
        last = self.store.journal_tail(1)[0]
        self.assertTrue(last["ok"])
        self.assertIn(warning, last["thread_resume_error"])

    def test_switch_keeps_verified_account_when_renderer_is_unready(self) -> None:
        with ExitStack() as stack:
            options, _, deeplink = self._switch_with_chat(stack, renderer_ready=False)
            result = switch(self.store, options)
        deeplink.assert_not_called()
        self._assert_partial_switch(result, "未确认 ChatGPT 界面就绪")

    def test_switch_keeps_verified_account_when_deeplink_fails(self) -> None:
        with ExitStack() as stack:
            options, _, deeplink = self._switch_with_chat(
                stack, renderer_ready=True, open_error=OSError("desktop fixture failure")
            )
            result = switch(self.store, options)
        deeplink.assert_called_once()
        self._assert_partial_switch(result, "desktop fixture failure")

    def test_switch_rolls_back_when_verified_server_exits_during_renderer_wait(self) -> None:
        with ExitStack() as stack:
            options, _, deeplink = self._switch_with_chat(
                stack, renderer_ready=False, server_alive=False
            )
            with self.assertRaisesRegex(RelayError, "app-server 已退出或重启"):
                switch(self.store, options)
        deeplink.assert_not_called()
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-a")
        self.assertFalse(self.store.journal_tail(1)[0]["ok"])

    def test_switch_rolls_back_if_written_identity_changes_during_wait(self) -> None:
        with ExitStack() as stack:
            options, renderer, deeplink = self._switch_with_chat(stack, renderer_ready=True)

            def change_identity(*_args, **_kwargs):
                write_auth(self.store.paths.auth_path, self.auth_a)
                return True

            renderer.side_effect = change_identity
            with self.assertRaisesRegex(RelayError, "身份与目标账号不一致"):
                switch(self.store, options)
        deeplink.assert_not_called()
        self.assertEqual(self.store.state["active_profile_id"], self.profile_a["id"])

    def test_ready_renderer_restores_selected_chat(self) -> None:
        with ExitStack() as stack:
            options, _, deeplink = self._switch_with_chat(stack, renderer_ready=True)
            result = switch(self.store, options)
        deeplink.assert_called_once()
        self.assertEqual(deeplink.call_args.args[0], "selected-chat")
        self.assertIsNone(result.get("thread_resume_error"))
        self.assertEqual(self.store.state["last_thread_id"], "selected-chat")

    def test_rollback_without_backup_restarts_if_app_was_stopped(self) -> None:
        with patch("codex_relay.switch.codex_env.launch_desktop") as launch:
            notes = _rollback(self.store, None, restarted=True)
        launch.assert_called_once()
        self.assertIn("尚未替换 auth.json；已重新启动 ChatGPT App", notes)

    def test_rollback_stops_app_started_by_failed_launch(self) -> None:
        patches = self._common_patches()
        for item in patches:
            item.start()
        try:
            # The app was not running before the switch, but a failed `open`
            # still managed to start it with the target auth.json.
            with patch(
                "codex_relay.switch.idle_check",
                return_value={"idle": True, "active": []},
            ), patch(
                "codex_relay.switch.codex_env.desktop_bundle_processes",
                side_effect=[[], [object()]],
            ), patch(
                "codex_relay.switch.codex_env.launch_desktop",
                side_effect=RelayError("launch failed"),
            ) as launch, patch(
                "codex_relay.switch.codex_env.quit_desktop"
            ) as quit_app:
                with self.assertRaises(RelayError):
                    switch(
                        self.store,
                        SwitchOptions(target="b", mode="desktop", thread="none", verify=False, allow_chatgpt_restart=True),
                    )
        finally:
            for item in patches:
                item.stop()
        quit_app.assert_called_once()
        # The app was not running before the switch, so it must stay closed.
        self.assertEqual(launch.call_count, 1)
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-a")

    def test_rollback_aborts_restore_when_failed_launch_instance_cannot_quit(self) -> None:
        patches = self._common_patches()
        for item in patches:
            item.start()
        try:
            with patch(
                "codex_relay.switch.idle_check",
                return_value={"idle": True, "active": []},
            ), patch(
                "codex_relay.switch.codex_env.app_running",
                return_value=False,
            ), patch(
                "codex_relay.switch.codex_env.desktop_bundle_processes",
                side_effect=[[], [object()]],
            ), patch(
                "codex_relay.switch.codex_env.quit_desktop",
                side_effect=RelayError("app is busy"),
            ), patch(
                "codex_relay.switch.codex_env.launch_desktop",
                side_effect=RelayError("launch failed"),
            ):
                with self.assertRaises(RelayError) as ctx:
                    switch(
                        self.store,
                        SwitchOptions(target="b", mode="desktop", thread="none", verify=False, allow_chatgpt_restart=True),
                    )
        finally:
            for item in patches:
                item.stop()
        self.assertIn("自动回滚未完成", str(ctx.exception))
        self.assertIn("auth.json 可能仍为目标账号", str(ctx.exception))
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-b")

    def test_rollback_aborts_restore_when_quitting_app_fails(self) -> None:
        patches = self._common_patches()
        for item in patches:
            item.start()
        try:
            with patch(
                "codex_relay.switch.idle_check",
                return_value={"idle": True, "active": []},
            ), patch(
                "codex_relay.switch.codex_env.app_running",
                return_value=True,
            ), patch(
                "codex_relay.switch.codex_env.quit_desktop",
                side_effect=[[], RelayError("app is busy")],
            ), patch(
                "codex_relay.switch.codex_env.desktop_bundle_processes",
                return_value=[object()],
            ), patch(
                "codex_relay.switch.codex_env.launch_desktop",
                side_effect=RelayError("launch failed"),
            ) as launch:
                with self.assertRaises(RelayError) as ctx:
                    switch(
                        self.store,
                        SwitchOptions(target="b", mode="desktop", thread="none", verify=False, allow_chatgpt_restart=True),
                    )
        finally:
            for item in patches:
                item.stop()
        # Restoring auth.json while the app still runs with the target account
        # could let the app overwrite it again. Abort and keep the backup.
        self.assertIn("自动回滚未完成", str(ctx.exception))
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-b")
        self.assertEqual(self.store.state["active_profile_id"], self.profile_b["id"])
        self.assertEqual(launch.call_count, 1)

    def test_rollback_relaunches_app_after_successful_quit(self) -> None:
        patches = self._common_patches()
        for item in patches:
            item.start()
        try:
            with patch(
                "codex_relay.switch.idle_check",
                return_value={"idle": True, "active": []},
            ), patch(
                "codex_relay.switch.codex_env.app_running",
                return_value=True,
            ), patch(
                "codex_relay.switch.codex_env.launch_desktop",
                side_effect=[RelayError("launch failed"), None],
            ) as launch:
                with self.assertRaises(RelayError):
                    switch(
                        self.store,
                        SwitchOptions(target="b", mode="desktop", thread="none", verify=False, allow_chatgpt_restart=True),
                    )
        finally:
            for item in patches:
                item.stop()
        self.assertEqual(launch.call_count, 2)
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-a")

    def test_already_active_does_not_rewrite_or_restart(self) -> None:
        with patch("codex_relay.switch.preflight_processes", return_value=[]):
            with patch("codex_relay.switch.codex_env.open_thread_deeplink") as deeplink:
                result = switch(
                    self.store,
                    SwitchOptions(target="a", mode="desktop", thread="none", verify=True, allow_chatgpt_restart=True),
                )
        self.assertFalse(result["changed"])
        self.assertEqual(result["reason"], "already-active")
        deeplink.assert_not_called()

    def test_preflight_refusal_leaves_auth_untouched(self) -> None:
        with patch(
            "codex_relay.switch.preflight_processes",
            side_effect=RelayError("busy"),
        ):
            with self.assertRaises(RelayError):
                switch(
                    self.store,
                    SwitchOptions(target="b", mode="desktop", thread="none", verify=False, allow_chatgpt_restart=True),
                )
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-a")

    def test_manual_switch_to_exhausted_target_without_force(self) -> None:
        usage = {
            "primary": {"used_percent": 100, "window_minutes": 300},
            "secondary": {"used_percent": 10, "window_minutes": 10080},
            "rate_limit_reached_type": "rate_limit_reached",
        }
        self.profile_b["usage"] = usage
        self.store.save_state()
        with ExitStack() as stack:
            for item in self._common_patches():
                stack.enter_context(item)
            stack.enter_context(patch("codex_relay.switch.idle_check", return_value={"idle": True}))
            stack.enter_context(patch("codex_relay.switch.codex_env.daemon_running", return_value=False))
            verify = stack.enter_context(patch("codex_relay.switch.verify_profile", return_value=({}, self.auth_b)))
            result = switch(self.store, SwitchOptions(target="b", mode="desktop", thread="none",
                                                      allow_chatgpt_restart=True))
        self.assertFalse(verify.call_args.kwargs["read_limits"])
        self.assertTrue(result["changed"])
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-b")
        self.assertEqual(self.store.current_profile()["usage"], usage)

    def test_requires_explicit_chatgpt_restart_permission(self) -> None:
        with self.assertRaises(RelayError) as ctx:
            switch(
                self.store,
                SwitchOptions(target="b", mode="desktop", thread="none", verify=False),
            )
        self.assertIn("allow-chatgpt-restart", str(ctx.exception))
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-a")

    def test_dry_run_does_not_touch_auth_or_processes(self) -> None:
        with patch("codex_relay.switch.preflight_processes", return_value=[]):
            with patch(
                "codex_relay.switch.idle_check",
                return_value={"idle": True, "active": []},
            ):
                result = switch(
                    self.store,
                    SwitchOptions(
                        target="b",
                        mode="desktop",
                        thread="none",
                        verify=False,
                        dry_run=True,
                    ),
                )
        self.assertEqual(result["reason"], "dry-run")
        self.assertFalse(result["changed"])
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-a")

    def test_real_desktop_quit_is_refused_in_test_mode(self) -> None:
        from codex_relay import codex_env

        with self.assertRaises(RelayError) as ctx:
            codex_env.quit_desktop()
        self.assertIn("test mode", str(ctx.exception))

    def test_active_turn_blocks_switch_without_force(self) -> None:
        rollout = self.store.paths.codex_home / "sessions" / "active.jsonl"
        write_rollout(rollout)
        write_state_db(
            self.store.paths,
            [
                {
                    "id": "active-thread",
                    "rollout_path": str(rollout),
                    "title": "Active",
                }
            ],
        )
        write_active_turn(self.store.paths, "active-thread", "active-turn")
        with patch("codex_relay.switch.preflight_processes", return_value=[]):
            with patch("codex_relay.switch.codex_env.app_running", return_value=True):
                with self.assertRaises(RelayError) as ctx:
                    switch(
                        self.store,
                        SwitchOptions(target="b", mode="desktop", thread="none", verify=False, allow_chatgpt_restart=True),
                    )
        self.assertIn("active-thread", str(ctx.exception))
        self.assertIn("active-turn", str(ctx.exception))
        self.assertEqual(read_auth(self.store.paths.auth_path)["tokens"]["refresh_token"], "refresh-a")


if __name__ == "__main__":
    unittest.main()
