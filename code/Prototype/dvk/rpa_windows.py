"""A private unnamed Windows Job with no inheritable handle or breakaway."""
import ctypes as c
from ctypes import wintypes as w


class _Basic(c.Structure):
    _fields_ = [("user", c.c_int64), ("job", c.c_int64), ("flags", w.DWORD),
                ("min", c.c_size_t), ("max", c.c_size_t), ("limit", w.DWORD),
                ("affinity", c.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD)]


class _Limits(c.Structure):
    _fields_ = [("basic", _Basic), ("io", c.c_uint64 * 6), ("memory", c.c_size_t * 4)]


class _Accounting(c.Structure):
    _fields_ = [("times", c.c_int64 * 4), ("faults", w.DWORD), ("total", w.DWORD),
                ("active", w.DWORD), ("terminated", w.DWORD)]


class _Thread(c.Structure):
    _fields_ = [(name, w.DWORD) for name in
                ("size", "usage", "tid", "pid", "base", "delta", "flags")]


class Job:
    def __init__(self):
        self.api = c.WinDLL("kernel32", use_last_error=True)
        self.api.CreateJobObjectW.restype = w.HANDLE
        self.handle = self.api.CreateJobObjectW(None, None)
        if not self.handle:
            raise c.WinError(c.get_last_error())
        limits = _Limits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        try:
            self._call("SetInformationJobObject", 9, c.byref(limits), c.sizeof(limits))
        except OSError:
            self.close()
            raise

    def _call(self, name, *args):
        if not getattr(self.api, name)(w.HANDLE(self.handle), *args):
            raise c.WinError(c.get_last_error())

    def attach(self, process):
        self._call("AssignProcessToJobObject", w.HANDLE(int(process._handle)))

        # Attach even the venv redirector before it can create a child.
        api = self.api
        api.CreateToolhelp32Snapshot.restype = api.OpenThread.restype = w.HANDLE
        snapshot = w.HANDLE(api.CreateToolhelp32Snapshot(4, 0))  # TH32CS_SNAPTHREAD
        if snapshot.value == w.HANDLE(-1).value:
            raise c.WinError(c.get_last_error())
        try:
            row = _Thread(c.sizeof(_Thread))
            ok = api.Thread32First(snapshot, c.byref(row))
            while ok:
                if row.pid == process.pid:
                    thread = w.HANDLE(api.OpenThread(0x802, False, row.tid))
                    if not thread:
                        raise c.WinError(c.get_last_error())
                    try:
                        if api.GetProcessIdOfThread(thread) != process.pid or api.ResumeThread(thread) != 1:
                            raise OSError("Worker kon niet veilig starten.")
                        return
                    finally:
                        api.CloseHandle(thread)
                ok = api.Thread32Next(snapshot, c.byref(row))
            raise OSError("Worker ontbreekt.")
        finally:
            api.CloseHandle(snapshot)

    def active(self):
        info = _Accounting()
        self._call("QueryInformationJobObject", 1, c.byref(info), c.sizeof(info), None)
        return info.active

    def terminate(self):
        if self.active():
            self._call("TerminateJobObject", 1)

    def close(self):
        self._call("CloseHandle")
