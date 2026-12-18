"""Integration boundaries with the real Qt window and a simulated native presenter."""

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from main import DEMO, STYLE, Workspace


class Host:
    def __init__(self, mode, preset, image, rate, **options):
        self.mode, self.preset, self.options = mode, preset, options
        self.stopping = threading.Event()
        self.status = "ACTIVE"
        self.error = ""
        self.closed = False
        self.proc = None
        self.source_fps = 29.5
        self.synth_fps = 28.5
        self.submissions = []

    def start(self):
        pass

    def cancel(self):
        self.stopping.set()

    def is_alive(self):
        return not self.stopping.is_set()

    def watchdog(self):
        pass

    def join(self, timeout=None):
        pass

    def submit(self, image, rate, **options):
        self.submissions.append(options)


class ReworkControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.prefs = QSettings(str(Path(temp.name) / "settings.ini"), QSettings.IniFormat)
        runtime = patch("main.RUNTIME", Path(__file__).resolve().parents[1])
        runtime.start()
        self.addCleanup(runtime.stop)

    def make_window(self):
        window = Workspace(False, self.prefs)
        self.addCleanup(window.close)
        return window

    def wait(self, pred):
        deadline = time.monotonic() + 4
        while not pred() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertTrue(pred())

    def test_preset_restored_only_with_autoload(self):
        w = self.make_window()
        w.fx.setCurrentIndex(w.fx.findData("Noir"))
        self.assertEqual(self.make_window().fx.currentData(), "")
        w.autoload_fx.setChecked(True)
        self.assertEqual(self.make_window().fx.currentData(), "Noir")
        w.autoload_fx.setChecked(False)
        self.assertEqual(self.make_window().fx.currentData(), "")

    def test_rail_scrolls_instead_of_overlapping_on_small_window(self):
        w = self.make_window()
        w.show()
        w.resize(950, 640)
        self.app.processEvents()
        self.assertFalse(w.launch.geometry().intersects(w.ls_button.geometry()))
        scrollbar = w.controls.verticalScrollBar()
        self.assertGreater(scrollbar.maximum(), 0)
        scrollbar.setValue(scrollbar.maximum())
        self.app.processEvents()
        viewport = w.controls.viewport()
        self.assertTrue(viewport.rect().contains(w.ls_button.mapTo(viewport, w.ls_button.rect().center())))

    def test_lossless_clean_route_keeps_capture_and_excludes_processing(self):
        w = self.make_window()
        with patch("main.Presenter", Host):
            w.start(DEMO)
            self.wait(lambda: w.current is not None)
            feed = w.feed
            w.fg.setCurrentIndex(w.fg.findData("pan"))
            w.fg_cap.setCurrentIndex(w.fg_cap.findData(90))
            w.fx.setCurrentIndex(w.fx.findData("Noir"))
            w.project()
            studio = w.host
            self.assertEqual((studio.mode, studio.preset), ("pan", "Noir"))
            self.assertEqual(studio.options["max_fps"], 90)
            self.wait(lambda: bool(studio.submissions))
            self.assertGreater(studio.submissions[-1]["captured_at"], 0)
            self.assertTrue(w.output_rates.text())

            self.assertTrue(w.open_project(clean=True))
            self.wait(lambda: w.host is not studio)
            self.assertIs(w.feed, feed)
            self.assertTrue(feed.is_alive())
            self.assertEqual((w.host.mode, w.host.preset), ("off", ""))
            clean_host = w.host
            w.fg.setCurrentIndex(w.fg.findData("flow"))
            w.fx.setCurrentIndex(w.fx.findData("Vice"))
            self.app.processEvents()
            self.assertIs(w.host, clean_host)
            self.assertFalse(w.output_rates.text())

            w.project()
            self.wait(lambda: w.host is None)
            w.project()
            self.assertEqual((w.host.mode, w.host.preset), ("flow", "Vice"))
            self.assertIs(w.feed, feed)
