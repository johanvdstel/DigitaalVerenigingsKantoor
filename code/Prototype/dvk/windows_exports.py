"""Windows-only primitives for local export directories."""
import ctypes
from ctypes import wintypes
from contextlib import contextmanager

_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_open = _kernel.CreateFileW
_open.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                  wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
_open.restype = wintypes.HANDLE
_close = _kernel.CloseHandle
_close.argtypes = (wintypes.HANDLE,)
_close.restype = wintypes.BOOL
_move = _kernel.MoveFileExW
_move.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD)
_move.restype = wintypes.BOOL


@contextmanager
def directory_access(directory, writing):
    # All participants request FILE_LIST_DIRECTORY. Readers share read access;
    # writers deny it. Windows checks both directions on the actual directory.
    FILE_LIST_DIRECTORY, FILE_SHARE_READ, FILE_SHARE_WRITE = 1, 1, 2
    # Moving children needs write sharing on the parent. Deny only the
    # directory read requested by every DVK participant during publication.
    sharing = FILE_SHARE_WRITE | (0 if writing else FILE_SHARE_READ)
    OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS = 3, 0x02000000
    handle = _open(str(directory), FILE_LIST_DIRECTORY, sharing,
                   None, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        _close(handle)


def replace_through(source, target):
    # Same-volume publication only. Flush file contents before renaming.
    MOVEFILE_REPLACE_EXISTING, MOVEFILE_WRITE_THROUGH = 1, 8
    if not _move(str(source), str(target), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH):
        raise ctypes.WinError(ctypes.get_last_error())
