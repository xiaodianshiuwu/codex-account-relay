"""A private byte-mode pipe for the same fragmented frames as the macOS fixture."""
import _winapi
import uuid
from unittest.mock import patch
from desktop_guard.windows import Pipe


class Listener:
    def __init__(self):
        self.path = r'\\.\pipe\relay-test-' + str(uuid.uuid4())
        self.handle = _winapi.CreateNamedPipe(self.path, 3, 0, 1, 65536, 65536, 3000, 0)
        self.redirect = patch('desktop_guard.windows.Pipe', lambda: Pipe(self.path))
        self.redirect.start()

    def accept(self):
        try:
            _winapi.ConnectNamedPipe(self.handle, overlapped=False)
        except OSError as exc:
            if exc.winerror != 535:
                raise
        return (self,)

    def settimeout(self, _):
        pass

    def recv(self, n):
        try:
            return _winapi.ReadFile(self.handle, n)[0]
        except BrokenPipeError:
            return b''

    def sendall(self, data):
        assert _winapi.WriteFile(self.handle, data)[0] == len(data)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def close(self):
        self.redirect.stop()
        _winapi.CloseHandle(self.handle)
