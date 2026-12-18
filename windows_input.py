"""Capture only a chosen Streamlabs projector HWND. Never fall back to a monitor."""

import ctypes as c
import queue
import sys
import threading
import time
from ctypes import wintypes as wt
from dataclasses import dataclass

import cv2

from capture import blank


@dataclass(frozen=True)
class Window:
    name: str
    hwnd: int
    pid: int

    @property
    def key(self):
        return f"window:{self.pid}:{self.hwnd}"


def projectors():
    if sys.platform != "win32":
        return []
    user, kernel = c.windll.user32, c.windll.kernel32
    kernel.OpenProcess.restype = wt.HANDLE
    kernel.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel.QueryFullProcessImageNameW.argtypes = [
        wt.HANDLE,
        wt.DWORD,
        wt.LPWSTR,
        c.POINTER(wt.DWORD),
    ]
    kernel.CloseHandle.argtypes = [wt.HANDLE]
    user.IsWindowVisible.argtypes = [wt.HWND]
    user.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, c.c_int]
    user.GetWindowThreadProcessId.argtypes = [wt.HWND, c.POINTER(wt.DWORD)]
    found = []

    @c.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, _):
        if not user.IsWindowVisible(hwnd):
            return True
        title = c.create_unicode_buffer(512)
        if not user.GetWindowTextW(hwnd, title, len(title)):
            return True
        pid = wt.DWORD()
        user.GetWindowThreadProcessId(hwnd, c.byref(pid))
        handle = kernel.OpenProcess(0x1000, False, pid.value)
        if not handle:
            return True
        try:
            path, size = c.create_unicode_buffer(2048), wt.DWORD(2048)
            if kernel.QueryFullProcessImageNameW(handle, 0, path, c.byref(size)):
                exe = path.value.rsplit("\\", 1)[-1].lower()
                if "streamlabs" in exe or exe == "slobs-client.exe":
                    found.append(Window("Окно · " + title.value, hwnd, pid.value))
        finally:
            kernel.CloseHandle(handle)
        return True

    user.EnumWindows(visit, 0)
    return sorted(
        found,
        key=lambda x: not any(k in x.name.lower() for k in ("projector", "проектор")),
    )


def window_frames(source, stop, progress):
    from windows_capture import WindowsCapture

    if source.key not in {w.key for w in projectors()}:
        raise RuntimeError("Окно закрыто. Обновите список.")
    progress("Windows Graphics Capture")
    capture = WindowsCapture(cursor_capture=False, window_hwnd=source.hwnd)
    inbox = queue.Queue(maxsize=1)
    closed = threading.Event()

    @capture.event
    def on_frame_arrived(frame, control):
        if stop.is_set():
            control.stop()
            return
        if inbox.full():
            try:
                inbox.get_nowait()
            except queue.Empty:
                pass
        inbox.put_nowait(cv2.cvtColor(frame.frame_buffer, cv2.COLOR_BGRA2BGR))

    @capture.event
    def on_closed():
        closed.set()

    session = capture.start_free_threaded()
    try:
        until = time.monotonic() + 6
        while not stop.is_set() and not closed.is_set():
            try:
                image = inbox.get(timeout=0.1)
            except queue.Empty:
                if time.monotonic() >= until:
                    raise RuntimeError(
                        "Разверните проектор Streamlabs и подключитесь снова."
                    )
                continue
            until = time.monotonic() + 6
            yield image, 60, "Windows Graphics Capture", blank(image)
    finally:
        if not session.is_finished():
            session.stop()
