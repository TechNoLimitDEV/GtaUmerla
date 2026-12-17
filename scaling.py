"""Video scaling for processed SDR frames. Keep Direct3D resources on the worker."""
import ctypes as ct
from pathlib import Path

import cv2
import numpy as np

RATIOS = (1, 1.25, 1.5, 2)


class VideoScaler:
    def __init__(self, test_warp=False):
        self.test_warp = test_warp
        self.handle = self.size = None
        self.backend = ""

    def close(self):
        if self.handle:
            self.dll.nis_free(self.handle)
        self.handle = self.size = None
        self.backend = ""

    def _open(self, size):
        self.close()
        self.size = size
        self.backend = "CPU · Bicubic"
        try:
            dll = ct.CDLL(str(Path(__file__).with_name("nis_win.dll")))
            ptr = ct.c_void_p
            dll.nis_create.argtypes = [ct.c_uint] * 5
            dll.nis_create.restype = ptr
            dll.nis_frame.argtypes = [ptr, ptr, ptr, ct.c_float]
            dll.nis_frame.restype = ct.c_int
            dll.nis_free.argtypes = [ptr]
            dll.nis_free.restype = None
            self.dll = dll
            self.handle = dll.nis_create(*size, self.test_warp)
            if self.handle:
                self.backend = "NIS · D3D11"
        except (OSError, AttributeError):
            pass

    def process(self, frame, mode, sharpness):
        if not mode:
            self.close()
            return frame
        h, w = frame.shape[:2]
        W, H = round(w * RATIOS[mode]), round(h * RATIOS[mode])
        if self.size != (w, h, W, H):
            self._open((w, h, W, H))
        amount = sharpness / 100
        if self.handle:
            src = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
            dst = np.empty((H, W, 4), np.uint8)
            if self.dll.nis_frame(self.handle, src.ctypes.data, dst.ctypes.data, amount):
                return cv2.cvtColor(dst, cv2.COLOR_RGBA2BGR)
            self.close()
            self.size = (w, h, W, H)
            self.backend = "CPU · Bicubic"
        out = cv2.resize(frame, (W, H), interpolation=cv2.INTER_CUBIC)
        if amount:
            blur = cv2.GaussianBlur(out, (3, 3), 0)
            cv2.addWeighted(out, 1 + amount, blur, -amount, 0, dst=out)
        return out


def test_shader():
    scaler = VideoScaler(test_warp=True)
    try:
        frame = np.full((72, 128, 3), (28, 103, 215), np.uint8)
        for mode in (1, 2, 3):
            out = scaler.process(frame, mode, 35)
            assert scaler.handle, "Shader unavailable on Direct3D WARP"
            assert np.max(np.abs(out.astype(float) - frame[0, 0])) < 6
    finally:
        scaler.close()
