"""Frame generation and native presentation, independent of the Qt preview."""

import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from effects import configure

ROOT = (
    Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
)
RUNTIME = ROOT / "rtx"
HOST = "Projector.exe"


def gray(image):
    h, w = image.shape[:2]
    return cv2.cvtColor(
        cv2.resize(
            image, (min(480, w // 4), min(270, h // 4)), interpolation=cv2.INTER_AREA
        ),
        cv2.COLOR_BGR2GRAY,
    )


def cut(current, previous):
    return (
        previous is None
        or current.shape != previous.shape
        or cv2.mean(cv2.absdiff(current, previous))[0] > 55
    )


def flow(start, end, size):
    field = cv2.calcOpticalFlowFarneback(start, end, None, 0.5, 3, 13, 2, 5, 1.1, 0)
    field *= (size[0] / start.shape[1], size[1] / start.shape[0])
    return cv2.resize(field, size)


def midpoint(a, b, ga, gb):
    """Warp both frames halfway toward each other. Never blend across a cut."""
    if a is None or a.shape != b.shape or cut(gb, ga):
        return None
    h, w = b.shape[:2]
    size = min(w, 1280), min(h, 720)
    x = np.arange(size[0], dtype=np.float32)[None, :]
    y = np.arange(size[1], dtype=np.float32)[:, None]

    def warp(frame, start, end):
        field = flow(start, end, size)
        field *= -0.5
        field[:, :, 0] += x
        field[:, :, 1] += y
        return cv2.remap(
            cv2.resize(frame, size),
            field,
            None,
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )

    return cv2.resize(
        cv2.addWeighted(warp(a, ga, gb), 0.5, warp(b, gb, ga), 0.5, 0), (w, h)
    )


def packet(image, current=None, previous=None):
    """Single byte reset, RGBA and only for Streamline a half-size RG16F field."""
    rgba = cv2.cvtColor(image, cv2.COLOR_BGR2RGBA)
    if current is None:
        return (b"\0", memoryview(rgba))
    h, w = image.shape[:2]
    reset = cut(current, previous)
    mv = (
        np.zeros((h // 2, w // 2, 2), np.float16)
        if reset
        else flow(current, previous, (w // 2, h // 2)).astype(np.float16)
    )
    return bytes([reset]), memoryview(rgba), memoryview(mv)


class Presenter(threading.Thread):
    """Owns the pipe and waits for presents away from capture and UI threads."""

    def __init__(self, mode, preset, image, rate, folder=RUNTIME):
        super().__init__(daemon=True)
        self.mode, self.preset, self.folder = mode, preset, folder
        self.latest = image, rate
        self.condition = threading.Condition()
        self.stopping = threading.Event()
        self.proc = None
        self.waiting = None
        self.status = "Запуск проектора…"
        self.error = ""
        self.closed = False

    def submit(self, image, rate):
        with self.condition:
            self.latest = image, rate
            self.condition.notify()

    def cancel(self):
        self.stopping.set()
        with self.condition:
            self.condition.notify()

    def watchdog(self):
        waiting = self.waiting
        if waiting and time.monotonic() - waiting > (
            1.5 if self.stopping.is_set() else 12
        ):
            proc = self.proc
            if proc and proc.poll() is None:
                proc.kill()

    def receive(self):
        self.waiting = time.monotonic()
        line = self.proc.stdout.readline(256).decode("ascii", "replace").strip()
        self.waiting = None
        if line == "CLOSED":
            self.closed = True
            return -1
        if line == "READY":
            return 0
        if line.startswith("FRAME "):
            return int(line[6:])
        raise RuntimeError(line or "Нет ответа от DirectX")

    def send(self, image, current=None, previous=None):
        data = packet(image, current, previous)
        self.waiting = time.monotonic()
        try:
            for part in data:
                self.proc.stdin.write(part)
            self.proc.stdin.flush()
        except OSError:
            # Esc may arrive between our previous frame acknowledgement and
            # this write. Honor CLOSED instead of reopening the fallback host.
            if self.receive() == -1:
                return -1
            raise
        return self.receive()

    def stream(self, mode, preset, size):
        h, w = size
        nvidia = mode in ("dlss", "compat")
        args = [
            str(self.folder / HOST),
            str(w),
            str(h),
            "2" if nvidia else "1",
            str(int(mode == "compat")),
            str(int(bool(preset))),
            "normal",
        ]
        configure(self.folder, preset)
        self.proc = subprocess.Popen(
            args,
            cwd=self.folder,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if self.receive() < 0:
            return
        prev = prev_gray = None
        misses = 0
        while not self.stopping.is_set():
            with self.condition:
                if self.latest is None:
                    self.condition.wait(0.1)
                if self.latest is None:
                    if self.proc.poll() is not None:
                        self.receive()
                        return
                    continue
                image, rate = self.latest
                self.latest = None
            if image.shape[:2] != size:
                self.submit(image, rate)
                return
            start = time.monotonic()
            current = gray(image) if mode != "off" else None
            if mode == "flow":
                mid = midpoint(prev, image, prev_gray, current)
                if mid is not None:
                    if self.send(mid) < 0:
                        return
                    # Half of the remaining frame budget goes to the intermediate.
                    delay = (start + 1 / max(1, rate) - time.monotonic()) / 2
                    if self.stopping.wait(max(0, min(delay, 0.04))):
                        return
                state = "Интерполяция ×2" if mid is not None else "Исходный кадр"
            else:
                state = "Без генерации"
            count = self.send(image, current if nvidia else None, prev_gray)
            if count < 0:
                return
            if nvidia:
                misses = misses + 1 if count < 2 else 0
                if misses >= 90:
                    raise RuntimeError("DLSS FG не выдаёт дополнительные кадры")
                state = f"DLSS FG ×{count}" if count > 1 else "Ожидание DLSS FG"
                if mode == "compat":
                    state += " · MFG"
            prev, prev_gray = image, current
            self.status = state + ("  /  ReShade · " + preset if preset else "")

    def run(self):
        mode, preset = self.mode, self.preset
        while not self.stopping.is_set() and not self.closed:
            with self.condition:
                if self.latest is None:
                    self.condition.wait(0.1)
                    continue
                size = self.latest[0].shape[:2]
            try:
                self.stream(mode, preset, size)
            except (OSError, ValueError, RuntimeError, cv2.error) as exc:
                if self.stopping.is_set():
                    break
                self.error = str(exc)
                if mode in ("dlss", "compat"):
                    mode = "flow"
                elif preset:
                    preset = ""
                elif mode == "flow":
                    mode = "off"
                else:
                    return  # UI will open the Qt window with the unmodified feed.
            finally:
                proc = self.proc
                if proc:
                    try:
                        proc.stdin.close()
                        proc.wait(timeout=0.8)
                    except (OSError, subprocess.TimeoutExpired):
                        proc.kill()
                        proc.wait()
                    proc.stdout.close()
                    self.proc = None
                self.waiting = None
