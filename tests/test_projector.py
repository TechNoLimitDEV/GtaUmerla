import io
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
from PySide6.QtWidgets import QApplication
from capture import Input, discover, frames, profiles
from effects import configure, presets
from main import DEMO, STYLE, Workspace
from windows_input import Window, window_frames
from output import Presenter, gray, midpoint, packet


class CaptureTests(unittest.TestCase):
    def test_virtual_first_no_forced_size(self):
        def enum(api):
            return (
                [
                    SimpleNamespace(name=name, index=i, path="")
                    for i, name in enumerate(
                        ["USB HDMI", "Integrated Webcam", "Streamlabs Desktop"]
                    )
                ]
                if api == cv2.CAP_DSHOW
                else []
            )

        items = discover(enum, lambda: [("Streamlabs Desktop", "")])
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0].name, "Streamlabs Desktop")
        self.assertEqual(next(profiles(items[0])), ((0, 0, 0), -1, 0, None))

    def test_window_capture_selected_handle_and_owned_frame(self):
        target = Window("Окно · Projector", 811, 12)
        session = Mock()
        session.is_finished.return_value = False
        buffer = np.full((120, 320, 4), [35, 75, 95, 255], np.uint8)

        class FakeCapture:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

            def event(self, fn):
                setattr(self, fn.__name__, fn)

            def start_free_threaded(self):
                self.on_frame_arrived(SimpleNamespace(frame_buffer=buffer), None)
                buffer[:] = 0
                return session

        module = SimpleNamespace(WindowsCapture=Mock(side_effect=FakeCapture))
        with (
            patch.dict(sys.modules, {"windows_capture": module}),
            patch("windows_input.projectors", return_value=[target]),
        ):
            stream = window_frames(target, threading.Event(), lambda _: None)
            image, _, _, dark = next(stream)
            stream.close()
            module.WindowsCapture.assert_called_once_with(
                cursor_capture=False, window_hwnd=811
            )
            session.stop.assert_called_once()
            self.assertEqual(list(image[0, 0]), [35, 75, 95])
            self.assertFalse(dark)
            reused = Window("Окно · Other", 811, 13)
            with self.assertRaises(RuntimeError):
                next(window_frames(reused, threading.Event(), lambda _: None))

    def test_native_only_virtual_duplicates(self):
        cams = discover(lambda api: [], lambda: [("Virtual Camera", "")] * 2)
        self.assertEqual([x.ordinal for x in cams], [0, 1])
        self.assertEqual([next(profiles(x))[1] for x in cams], [-1, -1])

    def test_default_format_black_then_signal(self):
        stop = threading.Event()

        class Device:
            n = 0

            def isOpened(self):
                return True

            def get(self, k):
                return 60 if k == cv2.CAP_PROP_FPS else 0

            def release(self):
                pass

            def read(self):
                time.sleep(0.025)
                self.n += 1
                return True, np.full((288, 352, 3), 0 if self.n <= 2 else 80, np.uint8)

        source = Input("Streamlabs Desktop", "test", [(cv2.CAP_DSHOW, 0)])
        data = frames(
            source, stop, lambda info: None, lambda i, api: Device(), timeout=1
        )
        try:
            self.assertTrue(next(data)[3])
            for i in range(5):
                frame, rate, backend, dark = next(data)
                if not dark:
                    break
            self.assertFalse(dark)
            self.assertEqual(
                (rate, backend, frame.shape), (60, "DirectShow", (288, 352, 3))
            )
        finally:
            stop.set()
            data.close()


class GenerationTests(unittest.TestCase):
    def test_native_protocol(self):
        im = np.full((81, 127, 3), (10, 22, 44), np.uint8)
        b = b"".join(packet(im))
        self.assertEqual(b[:5], bytes([0, 44, 22, 10, 255]))
        self.assertEqual(len(b), 81 * 127 * 4 + 1)
        fg = b"".join(packet(im, gray(im)))
        self.assertEqual(len(fg), len(b) + 63 * 40 * 4)
        self.assertEqual(fg[0], 1)
        self.assertEqual(packet(im, gray(im), gray(im))[0], b"\0")

    def test_flow_and_cuts(self):
        a = np.zeros((144, 256, 3), np.uint8)
        cv2.rectangle(a, (30, 45), (70, 85), (230, 230, 230), -1)
        b = np.roll(a, 12, axis=1)
        mid = midpoint(a, b, gray(a), gray(b))
        center = np.nonzero(mid[:, :, 0] > 150)[1].mean()
        self.assertAlmostEqual(center, 56, delta=2)
        white = np.full_like(a, 255)
        self.assertIsNone(midpoint(a, white, gray(a), gray(white)))

    def test_compatibility_failure_keeps_effects(self):
        presenter = Presenter("compat", "Vice", np.zeros((16, 16, 3), np.uint8), 30)
        modes = []

        def attempt(mode, preset, size):
            modes.append((mode, preset))
            if mode == "compat":
                raise RuntimeError("No GPU")
            presenter.cancel()

        with patch.object(presenter, "stream", attempt):
            presenter.run()
        self.assertEqual(modes, [("compat", "Vice"), ("auto", "Vice")])

    def test_esc_while_sending_does_not_reopen(self):
        image = np.zeros((120, 160, 3), np.uint8)
        out = Presenter("dlss", "Vice", image, 60)
        out.proc = SimpleNamespace(stdin=Mock(), stdout=io.BytesIO(b"CLOSED\r\n"))
        out.proc.stdin.write.side_effect = BrokenPipeError()
        self.assertEqual(out.send(image), -1)
        self.assertTrue(out.closed)

    def test_all_presets(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(len(presets(root)), 16)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "Presets"
            directory.mkdir()
            for item in presets(root):
                (directory / item.name).write_bytes(item.read_bytes())
                session = configure(tmp, item.stem)
                with session as runtime_config:
                    self.assertEqual(
                        (Path(runtime_config) / "Active.ini").read_bytes(), item.read_bytes()
                    )
                self.assertFalse(Path(runtime_config).exists())
                self.assertIn("Coast@Coast.fx", item.read_text())
            with self.assertRaises(ValueError):
                configure(tmp, "../Active")


class WindowTests(unittest.TestCase):
    def test_start_signal_and_disconnect(self):
        app = QApplication.instance() or QApplication([])
        app.setStyleSheet(STYLE)
        w = Workspace(False)
        try:
            w.start(DEMO)
            until = time.monotonic() + 3
            while w.current is None and time.monotonic() < until:
                app.processEvents()
                time.sleep(0.01)
            self.assertTrue(w.launch.isEnabled())
            self.assertEqual(w.preview.frame.width(), 1280)
            w.disconnect()
            self.assertIsNone(w.preview.frame)
            self.assertFalse(w.launch.isEnabled())
        finally:
            w.close()
