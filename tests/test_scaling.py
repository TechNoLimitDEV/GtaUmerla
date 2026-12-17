import unittest
from unittest.mock import patch
import numpy as np
from scaling import VideoScaler


class ScalingTest(unittest.TestCase):
    def test_modes_and_fallback(self):
        img = np.full((72,128,3), (25,50,190), np.uint8)
        s = VideoScaler()
        with patch("scaling.ct.CDLL", side_effect=OSError) as load:
            for mode, size in enumerate([(90,160),(108,192),(144,256)],1):
                for strength in [0,50,100]:
                    out = s.process(img,mode,strength)
                    self.assertEqual(out.shape[:2],size)
                    self.assertTrue(np.all(out == img[0,0]))
                    self.assertIn("CPU",s.backend)
            self.assertEqual(load.call_count,3)
        self.assertIs(s.process(img,0,0),img)
        self.assertFalse(s.backend)

    def test_controls(self):
        from main import QApplication, MainWindow, QDialog, QTimer
        app = QApplication.instance() or QApplication([])
        w = MainWindow()
        self.assertEqual(w.options()["scale"],0)
        w.nis.click()
        self.assertEqual(w.mode,"Processed")
        self.assertEqual(w.options()["scale"],2)
        w.scale_mode.setCurrentIndex(2)
        self.assertEqual(w.options()["scale"],3)
        QTimer.singleShot(1,lambda: app.activeModalWidget().reject())
        w.settings_dialog()
        w.close()
