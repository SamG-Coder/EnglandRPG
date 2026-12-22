"""How much of the graphics card other programs use. Windows only.

    python tools/card_load.py [SECONDS]

Programs share the card in slices of time. A pass that has to wait for the
slice of another program looks slow, although nothing about it has changed.
This reads the counters behind the task manager once a second.
"""

import ctypes
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

COUNTERS = r"\GPU Engine(*)\Utilization Percentage"
# Copies and video run beside a trace on parts of the card of their own.
SHARED = ("engtype_3d", "engtype_compute", "engtype_cuda")
DOUBLE = 0x200
QUERY_NAME = 0x1000


class Value(ctypes.Structure):
    _fields_ = [("status", wintypes.DWORD), ("value", ctypes.c_double)]


class Item(ctypes.Structure):
    _fields_ = [("name", wintypes.LPWSTR), ("reading", Value)]


def program(pid):
    """The path of a running program, or nothing if Windows keeps it back."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = wintypes.HANDLE(kernel.OpenProcess(QUERY_NAME, False, pid))
    if not handle:
        return None
    text, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
    found = kernel.QueryFullProcessImageNameW(handle, 0, text, ctypes.byref(size))
    kernel.CloseHandle(handle)
    return Path(text.value) if found else None


class CardLoad(threading.Thread):
    """Watches from start() to close(). One executable does not count."""

    def __init__(self, own=None):
        super().__init__(daemon=True)
        self.own = own and Path(own).resolve()
        self.done, self.names, self.seconds = threading.Event(), {}, []
        self.pdh = ctypes.WinDLL("pdh")
        self.query, self.counter = wintypes.HANDLE(), wintypes.HANDLE()
        path = ctypes.c_wchar_p(COUNTERS)
        if (self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.query))
                or self.pdh.PdhAddEnglishCounterW(self.query, path, 0, ctypes.byref(self.counter))):  # fmt: skip
            raise OSError("no counters for the graphics card")
        self.pdh.PdhCollectQueryData(self.query)

    def name(self, pid):
        if pid not in self.names:
            path = program(pid)
            own = path is not None and self.own is not None and path.resolve() == self.own
            self.names[pid] = None if own else path.name if path else f"process {pid}"
        return self.names[pid]

    def read(self):
        """Per cent of the time since the last reading, by program."""
        self.pdh.PdhCollectQueryData(self.query)
        size, count = wintypes.DWORD(0), wintypes.DWORD(0)

        def fetch(room):
            return self.pdh.PdhGetFormattedCounterArrayW(
                self.counter, DOUBLE, ctypes.byref(size), ctypes.byref(count), room)  # fmt: skip

        fetch(None)
        # Programs can start between the two calls.
        size = wintypes.DWORD(size.value + (1 << 16))
        room = ctypes.create_string_buffer(size.value)
        used = {}
        if fetch(room):
            return used
        for item in ctypes.cast(room, ctypes.POINTER(Item))[: count.value]:
            words = item.name.lower()
            if item.reading.value <= 0 or not any(part in words for part in SHARED):
                continue
            name = self.name(int(words.split("_")[1]))
            if name:
                used[name] = used.get(name, 0.0) + item.reading.value
        return used

    def run(self):
        while not self.done.wait(1):
            self.seconds.append(self.read())

    def close(self):
        self.done.set()
        if self.is_alive():
            self.join()
        self.pdh.PdhCloseQuery(self.query)
        total = [sum(s.values()) for s in self.seconds] or [0.0]
        names = {n: sum(s.get(n, 0.0) for s in self.seconds) / len(total)
                 for n in set().union(*self.seconds)}  # fmt: skip
        most = sorted(names.items(), key=lambda kv: -kv[1])
        return dict(mean=sum(total) / len(total), peak=max(total),
                    programs={n: round(v, 1) for n, v in most if v >= 0.5})  # fmt: skip


def watch(own=None):
    """A running watch, or nothing where Windows has no such counters."""
    try:
        load = CardLoad(own)
    except (AttributeError, OSError):
        return None
    load.start()
    return load


def main():
    load = watch()
    if load is None:
        sys.exit("This system does not count the use of its graphics card")
    time.sleep(float(sys.argv[1]) if len(sys.argv) > 1 else 5)
    seen = load.close()
    who = ", ".join(f"{n} {v}%" for n, v in seen["programs"].items()) or "nobody"
    print(f"{seen['mean']:.0f}% of the card in use, {seen['peak']:.0f}% at most: {who}")


if __name__ == "__main__":
    main()
