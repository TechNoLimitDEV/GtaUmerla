"""DirectShow capture graph. Keep open, read and close on the same COM thread."""

import ctypes as c
from pathlib import Path

import numpy as np


def load():
    dll = c.CDLL(str(Path(__file__).with_name("capture_win.dll")))
    dll.video_open.argtypes = [
        c.c_wchar_p,
        c.c_int,
        c.c_int,
        c.c_int,
        c.c_int,
        c.c_int,
        c.POINTER(c.c_void_p),
    ]
    dll.video_open.restype = c.c_long
    dll.video_read.argtypes = [c.c_void_p, c.c_void_p, c.c_int]
    dll.video_read.restype = c.c_int
    dll.video_close.argtypes = [c.c_void_p]
    dll.video_close.restype = None
    return dll


class VideoSource:
    def __init__(self, device, fmt, fourcc=None):
        self.lib = load()
        self.handle = c.c_void_p()
        self.width, self.height, self.rate = fmt
        request = (
            fourcc
            if isinstance(fourcc, int)
            else int.from_bytes((fourcc or "").encode("ascii"), "little")
        )
        if self.rate < 0:
            self.rate = 10_000_000 / -self.rate
        hr = self.lib.video_open(*identity(device), *fmt, request, c.byref(self.handle))
        if hr < 0 or not self.handle.value:
            raise OSError(f"DirectShow 0x{hr & 0xFFFFFFFF:08X}")

    def isOpened(self):
        return bool(self.handle.value)

    def get(self, key):
        return self.rate

    def read(self):
        output = np.empty((self.height, self.width, 3), np.uint8)
        status = self.lib.video_read(self.handle, output.ctypes.data, output.nbytes)
        if status < 0:
            raise OSError("DirectShow buffer")
        return status == 1, output if status else None

    def release(self):
        if self.handle.value:
            self.lib.video_close(self.handle)
            self.handle = c.c_void_p()


def check(hr):
    if hr < 0:
        raise OSError(f"DirectShow 0x{hr & 0xFFFFFFFF:08X}")


def devices():
    dll = load()
    callback = c.CFUNCTYPE(None, c.c_wchar_p, c.c_wchar_p)
    dll.video_list.argtypes = [callback]
    dll.video_list.restype = c.c_long
    found = []
    check(dll.video_list(callback(lambda name, path: found.append((name, path)))))
    return found


def identity(device):
    path = getattr(device, "native_path", "")
    return (path, -1) if path else (device.name, device.ordinal)


def modes(device):
    dll = load()
    callback = c.CFUNCTYPE(
        None, c.c_int, c.c_int, c.c_uint32, c.c_int64, c.c_int64, c.c_int64
    )
    dll.video_modes.argtypes = [c.c_wchar_p, c.c_int, callback]
    dll.video_modes.restype = c.c_long
    found = []
    check(
        dll.video_modes(
            *identity(device), callback(lambda *values: found.append(values))
        )
    )
    return expand_modes(found)


def format_name(code):
    known = {0xE436EB7D: "RGB24", 0xE436EB7E: "RGB32", 0x773C9AC0: "ARGB32"}
    raw = code.to_bytes(4, "little")
    if all(32 <= ch <= 126 for ch in raw):
        return raw.decode("ascii")
    return known.get(code, f"0x{code:08X}")


def expand_modes(capabilities):
    """Keep each format tied to its actual dimensions and frame intervals."""
    choices = set()
    for width, height, code, default, minimum, maximum in capabilities:
        intervals = {default, minimum, maximum}
        if 0 < minimum < maximum:
            for fps in (60, 59.94, 50, 30, 29.97, 25, 24, 23.976, 20, 15):
                interval = round(10_000_000 / fps)
                if minimum <= interval <= maximum:
                    intervals.add(interval)
        for interval in intervals:
            if 166000 <= interval <= 10_000_000:
                choices.add((width, height, code, interval))
    return sorted(choices, key=lambda row: (-row[0], -row[1], row[3], row[2]))
