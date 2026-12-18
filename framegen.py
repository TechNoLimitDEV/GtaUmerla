"""Small, bounded frame interpolation for the Studio preview.

No model downloads, GPU/API requirements, capture mutation, or buffering queue.
These modes produce at most one synthetic frame per pair of real frames.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math

import cv2
import numpy as np


CPU_MODES = ("auto", "blend", "pan", "flow")
MODES = ("off", *CPU_MODES)
CAPS = (60, 90, 120)
DEFAULT_CAP = 60
_WIDTH = 192
_HEIGHT = 108


@dataclass(frozen=True)
class Decision:
    mode: str | None
    status: str
    delay: float = 0.0


class FrameBudget:
    """Choose whether there is time for a midpoint before the next source frame."""

    def __init__(self) -> None:
        self.estimate: dict[str, float] = {}
        self.pause_until = 0.0
        self.recent_output: deque[float] = deque()

    def _trim_output(self, now: float) -> None:
        while self.recent_output and self.recent_output[0] <= now - 1.0:
            self.recent_output.popleft()

    def record_output(self, now: float) -> None:
        self._trim_output(now)
        self.recent_output.append(now)

    def observe_cost(self, mode: str, cost: float, limit: float, now: float) -> None:
        # Keep a decaying high-water mark to handle sporadic first-frame costs.
        self.estimate[mode] = max(cost, self.estimate.get(mode, 0.0) * 0.9)
        if cost > limit:
            self.pause_until = now + 1.0

    def choose(self, mode: str, cap: int, source_fps: float, processing: float,
               now: float, gap: float | None, disabled: str | None = None) -> Decision:
        if mode not in MODES or mode == "off":
            return Decision(None, "Off")
        if disabled:
            return Decision(None, disabled)
        if now < self.pause_until:
            return Decision(None, "Paused: frame budget")
        if not math.isfinite(source_fps) or source_fps < 12:
            return Decision(None, "Paused: source cadence")
        if cap not in CAPS:
            cap = DEFAULT_CAP
        self._trim_output(now)
        # Reserve one slot for the synthetic frame and one for the real frame.
        # Keeping an actual delivered-frame window also handles mislabeled or
        # bursty sources. Real frames always bypass this ceiling.
        if 2.0 * source_fps > cap + 0.05 or len(self.recent_output) + 2 > cap:
            return Decision(None, "Paused: output ceiling")
        period = 1.0 / source_fps
        if gap is None:
            return Decision(None, "Warming up")
        if not 0.60 * period <= gap <= 1.60 * period:
            return Decision(None, "Paused: source cadence")
        delay = period * 0.5
        # Reserve a quarter of the half-period for GUI copies, scheduler jitter,
        # and preserving margin ahead of the next capture frame.
        budget = delay * 0.75 - processing
        if budget < 0.0007:
            return Decision(None, "Paused: frame budget")
        # Auto never chooses the more expensive local-flow path.
        choices = ("pan", "blend") if mode == "auto" else (mode,)
        defaults = {"blend": 0.0007, "pan": 0.002, "flow": 0.005}
        for candidate in choices:
            if self.estimate.get(candidate, defaults[candidate]) <= budget:
                return Decision(candidate, candidate, delay)
        return Decision(None, "Paused: frame budget")


def _thumb(frame: np.ndarray) -> np.ndarray:
    # AREA directly from a 4K source scans nearly all source pixels. Instead
    # bilinearly sample a bounded 2× proxy, then area-average the proxy to
    # suppress aliasing before static/cut and motion analysis.
    h, w = frame.shape[:2]
    proxy_w, proxy_h = min(w, 2 * _WIDTH), min(h, 2 * _HEIGHT)
    if (proxy_w, proxy_h) != (w, h):
        frame = cv2.resize(frame, (proxy_w, proxy_h), interpolation=cv2.INTER_LINEAR)
    return cv2.resize(frame, (_WIDTH, _HEIGHT), interpolation=cv2.INTER_AREA)


def _blend(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return cv2.addWeighted(a, 0.5, b, 0.5, 0.0)


class Interpolator:
    """Cache two small analysis buffers and remap only the small preview proxy."""

    def __init__(self) -> None:
        self.previous: np.ndarray | None = None
        self.thumbnail: np.ndarray | None = None
        self.hann = None
        self.grid = None

    def reset(self) -> None:
        self.previous = self.thumbnail = None

    def update(self, frame: np.ndarray, mode: str | None) -> tuple[np.ndarray | None, str]:
        prior, small_prior = self.previous, self.thumbnail
        self.previous = frame
        self.thumbnail = None
        if mode is None or prior is None or prior.shape != frame.shape:
            return None, "Warming up"
        if frame is prior:
            return None, "Duplicate source"
        small_current = _thumb(frame)
        self.thumbnail = small_current
        if small_prior is None:
            small_prior = _thumb(prior)
        # Compare all channels: a scene cut at similar luma can still be obvious.
        delta = cv2.absdiff(small_prior, small_current)
        diff = sum(cv2.mean(delta)[:3]) / (3.0 * 255.0)
        if diff >= 0.26:
            return None, "Scene cut"
        if diff < 0.0015:
            return None, "No motion"
        if mode == "blend":
            return _blend(prior, frame), "Blend"

        old = cv2.cvtColor(small_prior, cv2.COLOR_BGR2GRAY)
        new = cv2.cvtColor(small_current, cv2.COLOR_BGR2GRAY)
        if mode == "pan":
            return self._pan(prior, frame, old, new)
        if mode == "flow":
            return self._flow(small_prior, small_current, old, new, frame.shape[:2])
        raise ValueError(f"Unknown interpolation mode: {mode}")

    def _pan(self, prior, frame, old, new):
        if self.hann is None:
            self.hann = cv2.createHanningWindow((_WIDTH, _HEIGHT), cv2.CV_32F)
        # OpenCV returns the shift from old to new. Both source frames can
        # therefore be projected halfway towards each other.
        (dx, dy), strength = cv2.phaseCorrelate(
            old.astype(np.float32), new.astype(np.float32), self.hann
        )
        if (not math.isfinite(strength) or strength < 0.18 or
                not math.isfinite(dx) or not math.isfinite(dy) or
                abs(dx) > _WIDTH * 0.15 or abs(dy) > _HEIGHT * 0.15):
            return _blend(prior, frame), "Pan → Blend"
        h_full, w_full = frame.shape[:2]
        # Limit the cost of the two warps; restore the source size for output.
        scale = min(1.0, 640 / w_full, 360 / h_full)
        w, h = max(1, round(w_full * scale)), max(1, round(h_full * scale))
        if scale < 1:
            prior = cv2.resize(prior, (w, h), interpolation=cv2.INTER_LINEAR)
            frame = cv2.resize(frame, (w, h), interpolation=cv2.INTER_LINEAR)
        dx *= 0.5 * w / _WIDTH
        dy *= 0.5 * h / _HEIGHT
        a = cv2.warpAffine(prior, np.float32(((1, 0, dx), (0, 1, dy))), (w, h),
                           flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        b = cv2.warpAffine(frame, np.float32(((1, 0, -dx), (0, 1, -dy))), (w, h),
                           flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        result = _blend(a, b)
        if scale < 1:
            result = cv2.resize(result, (w_full, h_full), interpolation=cv2.INTER_LINEAR)
        return result, "Pan"

    def _flow(self, prior, frame, old, new, shape):
        # Bidirectional flow improves moving regions over global pan. Using a
        # 192×108 proxy bounds the expensive work independently of source size.
        if self.grid is None:
            y, x = np.indices((_HEIGHT, _WIDTH), dtype=np.float32)
            self.grid = np.stack((x, y), axis=-1)
        def project(start, end, pixels):
            flow = cv2.calcOpticalFlowFarneback(start, end, None, 0.5, 2, 13, 2, 5, 1.1, 0)
            np.clip(flow, -20.0, 20.0, out=flow)
            midpoint_to_source = self.grid - 0.5 * flow
            return cv2.remap(pixels, midpoint_to_source, None, cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE)
        midpoint = _blend(project(old, new, prior), project(new, old, frame))
        return cv2.resize(midpoint, (shape[1], shape[0]), interpolation=cv2.INTER_LINEAR), "Flow (192×108)"
