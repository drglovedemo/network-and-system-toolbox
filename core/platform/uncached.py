"""Reading a file straight from the drive, past the operating system's file cache (used by the Benchmark's disk test).

Without this a file that was just written is read back from memory, and the "disk read speed" would really be the memory's.
Windows opens the file with ``FILE_FLAG_NO_BUFFERING`` (ctypes, buffers aligned to the sector size); a Mac asks for
``F_NOCACHE``. Both return the number of bytes read, calling ``on_block(bytes_read_so_far)`` after every block (the caller
checks Cancel and its clock there), or raise ``OSError`` when the system refuses; the platform turns that into
``Unavailable``. No Qt, nothing is written.
"""
from __future__ import annotations

import os

ALIGN = 4096                # bytes: a multiple of every common sector size (512, 4096)


def read_windows(path, block: int, on_block=None) -> int:
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                   wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.ReadFile.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                wintypes.LPVOID]
    kernel.ReadFile.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    generic_read, share_read, open_existing, no_buffering, sequential = 0x80000000, 1, 3, 0x20000000, 0x08000000
    invalid = wintypes.HANDLE(-1).value
    handle = kernel.CreateFileW(str(path), generic_read, share_read, None, open_existing, no_buffering | sequential,
                                None)
    if handle in (None, invalid):
        raise ctypes.WinError(ctypes.get_last_error())
    block = max(ALIGN, block // ALIGN * ALIGN)
    raw = ctypes.create_string_buffer(block + ALIGN)
    start = ctypes.addressof(raw)
    aligned = start + (-start) % ALIGN                  # an address the drive can fill directly
    total = 0
    try:
        while True:
            got = wintypes.DWORD(0)
            if not kernel.ReadFile(handle, ctypes.c_void_p(aligned), block, ctypes.byref(got), None):
                raise ctypes.WinError(ctypes.get_last_error())
            if got.value == 0:
                return total
            total += got.value
            if on_block is not None:
                on_block(total)
            if got.value < block:
                return total
    finally:
        kernel.CloseHandle(handle)


def read_mac(path, block: int, on_block=None) -> int:
    import fcntl

    f_nocache = getattr(fcntl, 'F_NOCACHE', 48)         # 48 on macOS
    fd = os.open(path, os.O_RDONLY)
    try:
        fcntl.fcntl(fd, f_nocache, 1)
        total = 0
        while True:
            data = os.read(fd, block)
            if not data:
                return total
            total += len(data)
            if on_block is not None:
                on_block(total)
    finally:
        os.close(fd)
