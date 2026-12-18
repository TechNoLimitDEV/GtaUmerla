"""Frame generation and native presentation, independent of the Qt preview."""

import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from effects import configure, host_environment
from framegen import CPU_MODES, DEFAULT_CAP, FrameBudget, Interpolator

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


def cpu_status(detail):
    labels = {
        "Warming up": "Ожидание пары кадров",
        "Paused: source cadence": "Пауза FG · нестабильный источник",
        "Paused: output ceiling": "Пауза FG · лимит частоты",
        "Paused: frame budget": "Пауза FG · бюджет обработки",
        "Stale source": "Пауза FG · следующий кадр уже готов",
        "No signal": "Пауза FG · нет сигнала",
        "Scene cut": "Исходный кадр · смена сцены",
        "No motion": "Исходный кадр · нет движения",
        "Duplicate source": "Исходный кадр · нет движения",
    }
    return labels.get(detail, "Интерполяция ×2 · " + detail)


class Presenter(threading.Thread):
    """Owns the pipe and waits for presents away from capture and UI threads."""

    def __init__(self, mode, preset, image, rate, folder=RUNTIME, *,
                 max_fps=DEFAULT_CAP, captured_at=None, dark=False):
        super().__init__(daemon=True)
        self.mode, self.preset, self.folder = mode, preset, folder
        self.latest = image, rate, self._stamp(captured_at), dark
        self.max_fps = max_fps
        self.source_fps = 0.0
        self.synth_fps = 0.0
        self._rates_start = time.monotonic()
        self._delivered = self._generated = 0
        self.condition = threading.Condition()
        self.stopping = threading.Event()
        self.proc = None
        self.effect_session = None
        self.waiting = None
        self.status = "Запуск проектора…"
        self.error = ""
        self.closed = False

    @staticmethod
    def _stamp(captured_at):
        return time.monotonic() if captured_at is None else captured_at

    def _update_rates(self, now, delivered=0, generated=0):
        self._delivered += delivered
        self._generated += generated
        duration = now - self._rates_start
        if duration >= 1:
            self.source_fps = self._delivered / duration
            self.synth_fps = self._generated / duration
            self._rates_start = now
            self._delivered = self._generated = 0

    def submit(self, image, rate, *, captured_at=None, dark=False):
        with self.condition:
            self.latest = image, rate, self._stamp(captured_at), dark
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
        self.effect_session = configure(self.folder, preset)
        self.proc = subprocess.Popen(
            args,
            cwd=self.folder,
            env=host_environment(self.effect_session),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if self.receive() < 0:
            return
        prev_gray = None
        captured_previous = None
        synth = Interpolator() if mode in CPU_MODES else None
        budget = FrameBudget() if synth is not None else None
        real_cost = 0.
        misses = 0
        while not self.stopping.is_set():
            with self.condition:
                if self.latest is None:
                    self.condition.wait(0.1)
                if self.latest is None:
                    self._update_rates(time.monotonic())
                    if self.proc.poll() is not None:
                        self.receive()
                        return
                    continue
                image, rate, captured_at, dark = self.latest
                self.latest = None
            if image.shape[:2] != size:
                with self.condition:
                    # Do not replace a newer capture that arrived while popping
                    # this size-change frame from the mailbox.
                    if self.latest is None:
                        self.latest = image, rate, captured_at, dark
                return
            start = time.monotonic()
            gap = None if captured_previous is None else captured_at - captured_previous
            captured_previous = captured_at
            current = gray(image) if nvidia else None
            if nvidia and (dark or gap is None or gap > 2.0 / max(rate, 1)):
                prev_gray = None
            generated = 0
            state = "Без генерации"
            if synth is not None:
                blocked = None
                if dark:
                    blocked = "No signal"
                elif start - captured_at > 1 / max(1, rate):
                    blocked = "Stale source"
                decision = budget.choose(mode, self.max_fps, rate, real_cost, start, gap, blocked)
                if dark:
                    synth.reset()
                    mid, detail = None, decision.status
                else:
                    mid, detail = synth.update(image, decision.mode)
                state = cpu_status(detail if decision.mode is not None else decision.status)
                # Recheck the deadline after synthesizing. Never present an
                # intermediate when its deadline has already passed.
                if decision.mode is not None:
                    due = start + decision.delay
                    elapsed = time.monotonic() - start
                    if mid is not None and elapsed + real_cost >= decision.delay:
                        mid = None
                        state = cpu_status("Paused: frame budget")
                    if mid is not None:
                        with self.condition:
                            newer_frame = self.latest is not None
                        if newer_frame:
                            mid = None
                            state = cpu_status("Stale source")
                    if mid is not None:
                        if self.send(mid) < 0:
                            return
                        generated = 1
                        budget.record_output(time.monotonic())
                    budget.observe_cost(decision.mode, time.monotonic() - start,
                                        max(0., decision.delay - real_cost), time.monotonic())
                    if generated and self.stopping.wait(max(0., due - time.monotonic())):
                        return
            real_start = time.monotonic()
            count = self.send(image, current, prev_gray)
            if count < 0:
                return
            now = time.monotonic()
            # A present includes the host's blocking D3D acknowledgement. Use
            # this cost too, so expensive/slow output cannot drive extra work.
            if synth is not None:
                real_cost = max(now - real_start, real_cost * 0.9)
                budget.record_output(now)
            self._update_rates(now, 1, max(0, count - 1) if nvidia else generated)
            if nvidia:
                misses = misses + 1 if count < 2 else 0
                if misses >= 90:
                    raise RuntimeError("DLSS FG не выдаёт дополнительные кадры")
                state = f"DLSS FG ×{count}" if count > 1 else "Ожидание DLSS FG"
                if mode == "compat":
                    state += " · MFG"
            prev_gray = current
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
                    mode = "auto"
                elif preset:
                    preset = ""
                elif mode in CPU_MODES:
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
                if self.effect_session is not None:
                    self.effect_session.cleanup()
                    self.effect_session = None
                self.waiting = None
