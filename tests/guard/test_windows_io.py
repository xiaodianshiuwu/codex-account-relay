"""Win32-only transport and detached monitor integration checks on synthetic data."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from .fixture import THREAD


@unittest.skipUnless(os.name == "nt", "Win32 pipes")
class WindowsIOTests(unittest.TestCase):
    def test_timeout_and_subprocess_stdout(self):
        from desktop_guard.windows import Pipe, StdoutSelector
        from .win_pipe import Listener
        listener = Listener()
        try:
            pipe = Pipe(listener.path)
            try:
                listener.accept()
                pipe.settimeout(0.05)
                with self.assertRaises(TimeoutError):
                    pipe.recv(1)
                listener.sendall(b'x')
                self.assertEqual(pipe.recv(1), b'x')
            finally:
                pipe.close()
        finally:
            listener.close()
        with subprocess.Popen([sys.executable, '-c', 'print(42)'], stdout=subprocess.PIPE) as process:
            selector = StdoutSelector()
            selector.register(process.stdout, 1)
            self.assertTrue(selector.select(5))
            self.assertEqual(process.stdout.readline().strip(), b'42')

    def test_detached_watch_stop_and_duplicate(self):
        from desktop_guard.store import Store, running, statuses
        runtime = os.environ.get("RELAY_TEST_PYTHON", sys.executable)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'Codex.exe').touch()
            state = root / 'state'
            env = dict(os.environ, CODEX_HOME=str(root / 'home'), CODEX_RELAY_HOME=str(root / 'relay'),
                       CODEX_RELAY_GUARD_HOME=str(state), CODEX_RELAY_TEST_MODE='1')
            # Supply a synthetic chat and quota source in the child only. Use the
            # actual launcher, settings file, locks, engine, ledger and stop command.
            watch = """
from codex_relay import guard_cli as g
g.Engine.step = lambda self: True
g.main()
"""
            start = """
import sys
from codex_relay import guard_cli as g
g.check = lambda args, tid: {'canMonitor':True,'kind':'running'}
g.backend_command = lambda: [sys.executable, '-X','utf8','-c',sys.argv[1]]
g.main(sys.argv[2:])
"""
            cmd = [runtime, '-X','utf8','-c',start,watch,'--app', str(root / 'Codex.exe'),
                   'background', THREAD, '--interval', '0.2']
            try:
                first = subprocess.run(cmd, capture_output=True, env=env, timeout=50)
                self.assertEqual(first.returncode, 0, first.stderr)
                self.assertTrue(statuses(state)[0]['monitoring'])
                another = subprocess.run(cmd, capture_output=True, env=env, timeout=30)
                self.assertNotEqual(another.returncode, 0)
                self.assertTrue(running(state, THREAD))
            finally:
                Store(state, THREAD).cancel()
                end = time.monotonic()+10
                while running(state, THREAD) and time.monotonic()<end:
                    time.sleep(.1)
            self.assertFalse(running(state, THREAD))
            self.assertEqual(Store(state, THREAD).read()['phase'], 'stopped')
            # The ledger lock is released before Python shuts down and closes
            # inherited stdout/stderr. Windows won't delete that log until then.
            log = state / (THREAD + '.log')
            while True:
                try:
                    log.unlink()
                    break
                except PermissionError as exc:
                    if exc.winerror != 32 or time.monotonic() >= end:
                        raise
                    time.sleep(.05)
