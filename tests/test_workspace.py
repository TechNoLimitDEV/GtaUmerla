import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import main


class StudioUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = main.QApplication.instance() or main.QApplication([])

    def setUp(self):
        with patch("main.usb_capture.discover",return_value=[]), patch("main.detect_nvidia",return_value=[]):
            self.window = main.MainWindow()
        self.addCleanup(self.window.close)

    def wait_frame(self, condition):
        deadline = time.monotonic()+8
        while time.monotonic()<deadline:
            self.app.processEvents()
            if condition():
                return
            time.sleep(.01)
        self.fail("Timed out waiting for demo frame")

    def test_demo_compare_and_clean_output(self):
        w = self.window
        w.renderer.setCurrentIndex(w.renderer.findData("classic"))
        w.rows["neural"].slider.setValue(0)
        w.demo_button.click()
        self.wait_frame(lambda: w.last_image is not None and w.last_metrics)
        self.assertIn("DEMO",w.status.text())
        self.assertFalse(w.signal_timeout.isActive())
        self.assertEqual(w.last_metrics["fps"],"—")
        w.mode_group.buttons()[2].click()
        w.split.slider.setValue(25)
        self.wait_frame(lambda: w.last_image.pixelColor(240,20).getRgb()[:3]==(80,255,190))
        w.ls_scale.setCurrentIndex(1)
        w.open_clean()
        self.assertTrue(w.clean.isVisible())
        self.assertFalse(w.nis.isEnabled())
        w.nis.setChecked(True)
        self.assertEqual(w.options()["scale"],0)
        w.clean.close()
        self.assertEqual(w.options()["scale"],2)
        self.assertTrue(w.nis.isEnabled())
        w.demo_button.click()
        self.assertIsNone(w.worker)
        self.assertFalse(w.clean.isVisible())
        self.assertIsNone(w.last_image)

    def test_presets_and_ls_restore(self):
        w = self.window
        w.choose_look("Sunset")
        self.assertEqual(w.mode,"Processed")
        w.mix.slider.setValue(42)
        w.custom["trial"] = w.profile_data()
        w.choose_look("Noir")
        w.apply_profile("trial")
        self.assertEqual(w.options()["look"],"Sunset")
        self.assertEqual(w.options()["mix"],42)
        w.apply_profile("Natural")
        self.assertEqual(w.options()["look"],"Neutral")
        with tempfile.TemporaryDirectory() as folder, patch.object(main,"LS_PROFILE_FILE",Path(folder)/"ls.json"), \
                patch.object(main.QMessageBox,"information"), patch("main.usb_capture.discover",return_value=[]):
            w.ls_fg.setCurrentIndex(2)
            w.ls_scale.setCurrentIndex(3)
            w.save_ls()
            other=main.MainWindow()
            self.addCleanup(other.close)
            self.assertEqual(other.ls_fg.currentIndex(),2)
            self.assertEqual(other.ls_scale.currentIndex(),3)
