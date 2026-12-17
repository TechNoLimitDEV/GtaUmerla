import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PySide6.QtGui import QImage

import main
import rtx_output as rtx
from tools import build_rtx


def english(en, ru):
    return en


def image(gray):
    return QImage(gray.data, gray.shape[1], gray.shape[0], gray.strides[0],
                  QImage.Format_Grayscale8).copy()


class RtxTests(unittest.TestCase):
    def test_video_packet_and_motion_direction(self):
        a = np.random.default_rng(0).integers(0, 255, (180, 320), dtype=np.uint8)
        packet, previous = rtx.encode(image(a), None)
        self.assertEqual(len(packet), 1 + a.size * 5)
        self.assertEqual(packet[0], 1)
        self.assertEqual(packet[1:5], bytes([a[0, 0]] * 3 + [255]))
        self.assertFalse(any(packet[1+a.size*4:]))
        packet, _ = rtx.encode(image(np.roll(a, 8, axis=1)), previous)
        self.assertEqual(packet[0], 0)
        flow = np.frombuffer(packet, np.float16, offset=1+a.size*4).reshape(90,160,2)
        self.assertAlmostEqual(np.median(flow[20:-20,20:-20,0]).item(), -4, delta=.6)
        self.assertAlmostEqual(np.median(flow[:,:,1]).item(), 0, delta=.3)
        self.assertEqual(rtx.encode(image(np.zeros_like(a)), previous)[0][0], 1)

    def test_gpu_and_optional_module(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(rtx.sys, "platform", "win32"):
            folder = Path(directory)
            for name in rtx.RUNTIME:
                (folder/name).touch()
            for gpu in ("RTX 2080 Ti","RTX 3060 Laptop","RTX 4090","GeForce RTX 5080"):
                adapters = [dict(name="GTX 1050"), dict(name=gpu)]
                self.assertFalse(rtx.unavailable(folder, adapters, False, english))
                self.assertIn(rtx.UNLOCKER, rtx.unavailable(folder, adapters, True, english))
            self.assertTrue(rtx.unavailable(folder, [], False, english))
            (folder/rtx.UNLOCKER).touch()
            self.assertFalse(rtx.unavailable(folder, adapters, True, english))
            (folder/"sl.reflex.dll").unlink()
            self.assertIn("sl.reflex.dll", rtx.unavailable(folder, adapters, True, english))

    def test_host_limits_and_feedback(self):
        frame = image(np.zeros((64,96), np.uint8))
        worker = rtx.Presenter(".", frame, 4, True, english)
        self.assertEqual(worker.args[1:], ["96", "64", "4", "1"])
        proc = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(b"MAX 2\n"))
        with self.assertRaisesRegex(RuntimeError,"Maximum 2"):
            worker.stream(proc)
        self.assertEqual(proc.stdin.tell(),0)
        proc.stdout=io.BytesIO(b"READY\nFRAME 2\nCLOSED\n")
        reports=[]
        def next_image(message):
            reports.append(message)
            worker.submit(frame)
        worker.report.connect(next_image)
        worker.stream(proc)
        self.assertEqual(reports,["DLSS FG · 2×  /  Reflex"])
        self.assertEqual(proc.stdin.tell(),2*(1+64*96*5))

    def test_resolution_change(self):
        worker = rtx.Presenter(".",image(np.zeros((32,64),np.uint8)),2,False,english)
        worker.submit(image(np.zeros((32,48),np.uint8)))
        with self.assertRaisesRegex(RuntimeError,"Resolution changed"):
            worker.stream(SimpleNamespace(stdout=io.BytesIO(b"READY\n")))

    def test_release_integrity(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(build_rtx,"urlopen",return_value=io.BytesIO(b"bad zip")):
            with self.assertRaisesRegex(ValueError,"SHA-256"):
                build_rtx.download(build_rtx.MFG,Path(folder))

    def test_controls_and_source_gating(self):
        app=main.QApplication.instance() or main.QApplication([])
        with patch("main.detect_nvidia",return_value=[]),patch("usb_capture.discover",return_value=[]):
            window=main.MainWindow()
        try:
            window.resize(980,600)
            window.show()
            window.show_studio()
            window.tabs.setCurrentIndex(1)
            app.processEvents()
            self.assertFalse(window.rtx_button.isEnabled())
            self.assertFalse(window.unlock.isChecked())
            window.multipliers.button(3).click()
            self.assertEqual(window.multipliers.checkedId(),3)
            with patch("rtx_output.unavailable",return_value=""):
                window.last_image=QImage(64,32,QImage.Format_RGBA8888)
                window.worker=SimpleNamespace(scene="demo")
                window.refresh_rtx()
                self.assertFalse(window.rtx_button.isEnabled())
                window.worker.scene=None
                window.refresh_rtx()
                self.assertTrue(window.rtx_button.isEnabled())
                window.reset_monitor()
                self.assertFalse(window.rtx_button.isEnabled())
        finally:
            window.worker=None
            window.close()
