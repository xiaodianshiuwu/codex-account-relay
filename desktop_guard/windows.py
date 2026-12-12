"""Windows byte streams for the desktop named pipe and subprocess stdio."""
import _winapi
import msvcrt
import time

IPC = r'\\.\pipe\codex-ipc'


class Pipe:
    def __init__(self, path=IPC):
        self.handle = _winapi.CreateFile(
            path, _winapi.GENERIC_READ | _winapi.GENERIC_WRITE, 0, 0,
            _winapi.OPEN_EXISTING, _winapi.FILE_FLAG_OVERLAPPED, 0)
        self.timeout = 12

    def close(self):
        if self.handle is not None:
            _winapi.CloseHandle(self.handle)
            self.handle = None

    def settimeout(self, seconds):
        self.timeout = seconds

    def readable(self):
        return _winapi.PeekNamedPipe(self.handle)[0] > 0

    def _finish(self, operation, status):
        if status == _winapi.ERROR_IO_PENDING:
            try:
                if _winapi.WaitForSingleObject(operation.event, max(1, int(self.timeout * 1000))) != 0:
                    raise TimeoutError('Codex IPC timeout')
            except BaseException:
                operation.cancel()
                operation.GetOverlappedResult(True)
                raise
        count, error = operation.GetOverlappedResult(True)
        if error:
            raise OSError(error, 'Codex IPC failed')
        return count

    def recv(self, size):
        op, status = _winapi.ReadFile(self.handle, min(size, 65536), overlapped=True)
        self._finish(op, status)
        return op.getbuffer()

    def sendall(self, data):
        op, status = _winapi.WriteFile(self.handle, data, overlapped=True)
        if self._finish(op, status) != len(data):
            raise OSError('Incomplete IPC write')


class StdoutSelector:
    """select() on Windows cannot wait on the pipes created by Popen."""
    def register(self, stream, events):
        self.handle = msvcrt.get_osfhandle(stream.fileno())

    def select(self, timeout):
        deadline = time.monotonic() + timeout
        while True:
            if _winapi.PeekNamedPipe(self.handle)[0]:
                return True
            left = deadline - time.monotonic()
            if left <= 0:
                return False
            time.sleep(min(0.01, left))

    def close(self):
        self.handle = None
