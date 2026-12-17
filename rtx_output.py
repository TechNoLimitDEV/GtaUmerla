"""Bounded, independent output for moving video. Qt stays on its normal renderer."""
from pathlib import Path
import re
import subprocess
import sys
import threading

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

HOST = "GtaUmerla-RTX.exe"
UNLOCKER = "MFGUnlocker.dll"
RUNTIME = (HOST, "sl.interposer.dll", "sl.common.dll", "sl.dlss_g.dll",
           "sl.reflex.dll", "sl.pcl.dll", "nvngx_dlssg.dll")


def rtx_name(gpus):
    return next((str(g["name"]) for g in gpus
                 if re.search(r"\bRTX\s*[2345]0\d\d", str(g.get("name", "")), re.I)), "")


def unavailable(folder, gpus, unlock, tr):
    if sys.platform != "win32":
        return tr("Requires Windows x64", "Нужна Windows x64")
    if not rtx_name(gpus):
        return tr("No GeForce RTX 20–50 detected", "GeForce RTX 20–50 не найдена")
    files = RUNTIME + ((UNLOCKER,) if unlock else ())
    missing = next((name for name in files if not (folder / name).is_file()), None)
    if missing:
        return tr("Missing component", "Нет компонента") + " · " + missing
    return ""


def encode(image, previous):
    """RGBA8 and current-to-previous pixel motion, at half resolution, RG16F."""
    rgba = image.convertToFormat(QImage.Format_RGBA8888)
    w, h = rgba.width(), rgba.height()
    pixels = np.frombuffer(rgba.constBits(), np.uint8).reshape(h, w, 4)
    small = cv2.resize(pixels, (w//4, h//4), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_RGBA2GRAY)
    reset = previous is None or cv2.mean(cv2.absdiff(gray, previous))[0] > 55
    if reset:
        flow = np.zeros((h//2, w//2, 2), np.float16)
    else:
        field = cv2.calcOpticalFlowFarneback(gray, previous, None, .5, 3, 13, 2, 5, 1.1, 0)
        field *= ((w//2)/(w//4), (h//2)/(h//4))
        flow = cv2.resize(field, (w//2, h//2)).astype(np.float16)
    return bytes([reset]) + pixels.tobytes() + flow.tobytes(), gray


class Presenter(QThread):
    report = Signal(str)

    def __init__(self, folder, image, multiplier, unlock, tr):
        super().__init__()
        self.folder = Path(folder)
        self.size = image.size()
        self.args = [str(self.folder / HOST), str(image.width()), str(image.height()),
                     str(multiplier), str(int(unlock))]
        self.tr_text = tr
        self.latest = image
        self.lock = threading.Condition()
        self.stopping = False
        self.process = None
        self.error = ""

    def submit(self, image):
        with self.lock:
            self.latest = image
            self.lock.notify()

    def stop(self):
        with self.lock:
            self.stopping = True
            self.lock.notify()
        if not self.wait(400):
            if self.process:
                self.process.kill()
            self.wait()

    def run(self):
        tr = self.tr_text
        try:
            with subprocess.Popen(self.args, cwd=self.folder, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
                self.process = proc
                try:
                    self.stream(proc)
                finally:
                    if proc.poll() is None:
                        proc.kill()
        except (OSError, ValueError, RuntimeError, cv2.error) as exc:
            if not self.stopping:
                self.error = tr("RTX output stopped", "Вывод RTX остановлен") + " · " + str(exc)

    def stream(self, proc):
        previous = None
        tr = self.tr_text
        last = ""
        while not self.stopping:
            line = proc.stdout.readline(256).decode("ascii", "replace").strip()
            if line == "CLOSED":
                return
            if line.startswith("MAX "):
                raise RuntimeError(tr("Maximum", "Максимум") + " " + line[4:] + "×")
            if line.startswith("FRAME "):
                count = int(line[6:])
                state = (f"DLSS FG · {count}×  /  Reflex" if count > 1 else
                         tr("Reflex · waiting for generated frames", "Reflex · ожидание генерации"))
                if state != last:
                    self.report.emit(state)
                    last = state
            elif line != "READY":
                raise RuntimeError(line or tr("Check driver and GPU scheduling", "Проверьте драйвер и HAGS"))
            with self.lock:
                while self.latest is None and not self.stopping:
                    self.lock.wait(.1)
                    if proc.poll() is not None:
                        return
                if self.stopping:
                    break
                image, self.latest = self.latest, None
            if image.size() != self.size:
                raise RuntimeError(tr("Resolution changed. Reopen output.",
                                      "Разрешение изменилось. Откройте вывод снова."))
            packet, previous = encode(image, previous)
            proc.stdin.write(packet)
            proc.stdin.flush()
        proc.stdin.close()
        try:
            proc.wait(timeout=.25)
        except subprocess.TimeoutExpired:
            proc.kill()
