# SPDX-License-Identifier: Apache-2.0
"""How much memory a process uses. Each system answers this in its own way."""

import subprocess
import sys


def used_memory(pid: int) -> int:
    """Bytes in use, or 0 when the process has ended."""
    if sys.platform == "win32":
        return _windows(pid)
    if sys.platform == "linux":
        try:
            with open(f"/proc/{pid}/status", encoding="ascii") as status:
                return next((int(line.split()[1]) * 1024 for line in status if line.startswith("VmRSS")), 0)
        except OSError:
            return 0
    answer = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True, check=False)
    return int(answer.stdout.strip() or 0) * 1024


def limit_memory(megabytes: int) -> None:
    """A second guard inside the process on Linux. Others are only watched from outside."""
    if sys.platform == "linux":
        import resource

        # Twice the limit, because reserved memory counts here and not only used memory
        size = 2 * megabytes * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (size, size))


def _windows(pid: int) -> int:
    if sys.platform != "win32":
        return 0
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (name, ctypes.c_size_t)
            for name in (
                "PeakWorkingSetSize",
                "WorkingSetSize",
                "a",
                "b",
                "c",
                "d",
                "PagefileUsage",
                "PeakPagefileUsage",
            )
        ]

    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return 0
    try:
        counters = Counters(cb=ctypes.sizeof(Counters))
        kernel.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        return int(counters.WorkingSetSize)
    finally:
        kernel.CloseHandle(handle)
