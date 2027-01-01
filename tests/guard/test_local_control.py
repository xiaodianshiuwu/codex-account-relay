import sys
import unittest
from unittest.mock import patch

from codex_relay import guard_cli as guard
from desktop_guard.desktop import AppError
from desktop_guard.policy import task
from desktop_guard.remote_control import LocalController, RemoteController
from .test_guard import THREAD, state


def local_state(status='inProgress', turn='turn1'):
    s = state(status, turn)
    s.update(hostId='local', canAcceptDirectInput=True)
    return s


@unittest.skipUnless(sys.platform.startswith('linux'), 'local daemon controller is Linux-gated')
class LocalControllerTests(unittest.TestCase):
    def controller(self):
        return LocalController('/usr/bin/codex', '/home/test/.codex')

    def test_proxy_command_and_home_environment(self):
        controller = self.controller()
        self.assertEqual(controller.command(), ['/usr/bin/codex', 'app-server', 'proxy'])
        self.assertEqual(controller.process_env()['CODEX_HOME'], '/home/test/.codex')
        self.assertEqual(controller.host, {'id': 'local'})
        self.assertTrue(controller.local)
        self.assertIsNone(controller.expected_key)

    def test_snapshot_reports_local_host_without_connection_key(self):
        controller = self.controller()
        thread = {'id': THREAD, 'sessionId': THREAD, 'ephemeral': False, 'model': 'original-model',
                  'cwd': '/synthetic', 'canAcceptDirectInput': True, 'status': {'type': 'active', 'activeFlags': []}}
        tail = {'data': [{'id': 'turn1', 'status': 'inProgress', 'error': None, 'rootTurnId': 'turn1'}]}
        with patch.object(controller, 'query', side_effect=[{'thread': thread}, tail, {'goal': None},
                                                           {'data': [], 'nextCursor': None}, {'thread': thread}, tail]):
            s = controller.snapshot(THREAD)
            self.assertEqual(s['hostId'], 'local')
            self.assertIsNone(s['remoteConnectionKey'])
            self.assertEqual(task(s, 'local').kind, 'running')

    def test_resume_uses_original_loaded_thread_and_does_not_override_execution_settings(self):
        controller = self.controller()
        s = local_state('interrupted'); s['turns'][0]['params'] = {'rootTurnId': 'root-turn'}
        with patch.object(controller, '_validate', return_value=s), \
                patch.object(controller, '_request', return_value={'turn': {'id': 'next-turn'}}) as request:
            self.assertEqual(controller.resume(THREAD, 'message-id', lambda s: True), 'next-turn')
            method, params = request.call_args.args
            self.assertEqual(method, 'turn/start')
            for key in ['model', 'cwd', 'permissions', 'approvalPolicy', 'sandboxPolicy', 'collaborationMode']:
                self.assertNotIn(key, params)
            self.assertEqual(params['parentTurnId'], 'turn1')
            self.assertEqual(params['rootTurnId'], 'root-turn')

    def test_interrupt_requires_matching_turn_to_become_interrupted(self):
        controller = self.controller()
        with patch.object(controller, '_validate'), \
                patch.object(controller, '_request', return_value={}) as request, \
                patch.object(controller, 'snapshot', return_value=local_state('interrupted')):
            self.assertEqual(controller.interrupt(THREAD, 'turn1', lambda s: True), 'turn1')
            request.assert_called_once_with('turn/interrupt', {'threadId': THREAD, 'turnId': 'turn1'})

    def test_empty_dispatch_ack_does_not_own_a_turn_that_completed_normally(self):
        controller = self.controller()
        with patch.object(controller, '_validate'), \
                patch.object(controller, '_request', return_value={}), \
                patch.object(controller, 'snapshot', return_value=local_state('completed')):
            with self.assertRaises(AppError):
                controller.interrupt(THREAD, 'turn1', lambda s: True)

    def test_quota_wait_context_exit_keeps_subscription_until_monitor_ends(self):
        controller = LocalController('/usr/bin/codex', '/home/test/.codex', keep_alive=True)
        with patch.object(controller, 'close') as close:
            controller.__exit__(None, None, None); close.assert_not_called()
            controller.__exit__(AppError, AppError(), None); close.assert_not_called()
            from desktop_guard.desktop import ConnectionUnavailable
            controller.__exit__(ConnectionUnavailable, ConnectionUnavailable(), None)
            close.assert_called_once()

    def test_loaded_subscription_reads_live_permissions_without_overrides(self):
        controller = LocalController('/usr/bin/codex', '/home/test/.codex', keep_alive=True)
        thread = {'id': THREAD, 'sessionId': THREAD, 'ephemeral': False, 'model': 'original-model',
                  'cwd': '/synthetic', 'canAcceptDirectInput': True, 'status': {'type': 'active', 'activeFlags': []}}
        tail = {'data': [{'id': 'turn1', 'status': 'inProgress', 'error': None, 'rootTurnId': 'turn1'}]}
        loaded = {'thread': thread, 'model': 'original-model', 'cwd': '/synthetic', 'approvalPolicy': 'on-request',
                  'sandbox': {'type': 'readOnly', 'networkAccess': False}}
        with patch.object(controller, 'query', side_effect=[{'thread': thread}, tail, {'goal': None},
                                                           {'data': [], 'nextCursor': None}, {'thread': thread}, tail]), \
                patch.object(controller, '_request', return_value=loaded) as request:
            snapshot = controller.snapshot(THREAD)
            request.assert_called_once_with('thread/resume', {'threadId': THREAD, 'excludeTurns': True})
            self.assertEqual(snapshot['latestThreadSettings']['sandbox']['type'], 'readOnly')
            self.assertTrue(controller.subscribed)

    def test_unloaded_thread_is_never_reopened_with_cli_default_permissions(self):
        controller = LocalController('/usr/bin/codex', '/home/test/.codex', keep_alive=True)
        thread = {'id': THREAD, 'model': 'original-model', 'status': {'type': 'notLoaded'}}
        tail = {'data': [{'id': 'turn1', 'status': 'interrupted'}]}
        with patch.object(controller, 'query', side_effect=[{'thread': thread}, tail, {'goal': None},
                                                           {'data': [], 'nextCursor': None}, {'thread': thread}, tail]), \
                patch.object(controller, '_request') as request:
            snapshot = controller.snapshot(THREAD)
            request.assert_not_called()
            self.assertEqual(snapshot['resumeState'], 'resuming')

    def test_guard_desktop_always_uses_local_controller_on_linux(self):
        args = type('Args', (), {'host': 'local', 'home': '/home/test/.codex',
                                 'app': '/usr/bin/codex', 'connection_key': None})()
        with patch.object(guard, 'binary_for', return_value='/usr/bin/codex'):
            controller = guard.desktop(args)
        self.assertIsInstance(controller, LocalController)
        self.assertEqual(controller.command(), ['/usr/bin/codex', 'app-server', 'proxy'])
        self.assertEqual(controller.home, '/home/test/.codex')

    def test_remote_hosts_still_use_remote_controller(self):
        args = type('Args', (), {'host': 'remote-ssh-discovered:example', 'home': '/home/test/.codex',
                                 'app': '/usr/bin/codex', 'connection_key': None})()
        with patch.object(guard, 'selected_host', return_value={'id': args.host}):
            self.assertIsInstance(guard.desktop(args), RemoteController)


if __name__ == '__main__':
    unittest.main()