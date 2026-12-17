import unittest
from unittest.mock import patch
import cv2
import directshow
import usb_capture as usb
import main


class SourceTests(unittest.TestCase):
    def test_independent_discovery(self):
        def broken(api):
            raise ImportError("camera extension unavailable")
        cards=usb.discover(broken,lambda:[("Generic","usb#vid_a#first"),("Generic","usb#vid_a#second")])
        self.assertEqual(len(cards),2)
        self.assertEqual(directshow.identity(cards[1]),("usb#vid_a#second",-1))
        routes=list(usb.profiles(cards[0],"auto","auto"))
        self.assertEqual(routes[0][1],-2)
        self.assertIn(((1280,720,30),-2,0,None),routes)
        self.assertTrue(all(row[1]<0 for row in routes))

    def test_intervals(self):
        code=int.from_bytes(b"MJPG","little")
        modes=directshow.expand_modes([(1920,1080,code,166833,166833,333667)])
        self.assertIn((1920,1080,code,166833),modes)
        self.assertIn((1920,1080,code,333667),modes)
        self.assertEqual(directshow.format_name(code),"MJPG")
        self.assertEqual(list(usb.profiles(None,modes[0],"native")),
                         [((1920,1080,-166833),-2,0,code)])

    def test_ui_modes(self):
        app=main.QApplication.instance() or main.QApplication([])
        source=usb.Input("USB Video","cam",[(cv2.CAP_DSHOW,0)])
        with patch("usb_capture.discover",return_value=[source]), patch("main.detect_nvidia",return_value=[]):
            w=main.MainWindow()
            self.addCleanup(w.close)
            w.show()
            app.processEvents()
            self.assertFalse(w.home.grab().isNull())
            self.assertEqual(w.home.device.currentText(),"USB Video")
            self.assertTrue(w.home.connect_button.isEnabled())
            mode=(1280,720,0x32595559,333667)
            with patch("directshow.modes",return_value=[mode]):
                main.QTimer.singleShot(10,lambda: app.activeModalWidget().accept())
                w.card_modes()
            self.assertEqual(w.input_mode.currentData(),mode)
            self.assertEqual(w.home.size_box.currentData(),mode)
            w.refresh_devices()
            self.assertEqual(w.input_mode.currentData(),mode)
            self.assertEqual(w.codec.currentData(),"native")
            w.show_studio()
            self.assertEqual(w.pages.currentIndex(),0)

    def test_capture_to_visible_monitor(self):
        import numpy as np
        import time
        app=main.QApplication.instance() or main.QApplication([])
        source=usb.Input("USB HDMI","cam",[(cv2.CAP_DSHOW,0)])
        class Card:
            def __init__(self,*args): pass
            def get(self,key): return 50 if key==cv2.CAP_PROP_FPS else 0
            def isOpened(self): return True
            def release(self): pass
            def read(self):
                time.sleep(.01)
                return True,np.full((480,720,3),(73,116,205),np.uint8)
        real_frames=usb.frames
        def stream(*args,**kwargs):
            return real_frames(*args,**kwargs,open_fn=Card)
        with patch("usb_capture.discover",return_value=[source]),patch("main.detect_nvidia",return_value=[]), \
                patch("usb_capture.frames",side_effect=stream):
            w=main.MainWindow()
            try:
                w.show()
                w.home.size_box.setCurrentIndex(w.input_mode.findData("driver"))
                w.home.size_box.activated.emit(w.home.size_box.currentIndex())
                self.assertFalse(w.codec.isEnabled())
                w.home.connect_button.click()
                end=time.monotonic()+5
                while time.monotonic()<end and w.last_image is None:
                    app.processEvents()
                    time.sleep(.01)
                self.assertIn("LIVE",w.status.text())
                self.assertTrue(w.preview.isVisible())
                self.assertEqual(w.preview.pixmap().toImage().pixelColor(10,10).getRgb()[:3],(205,116,73))
                w.disconnect_capture()
                self.assertIsNone(w.last_image)
                w.input_mode.setCurrentIndex(0)
                self.assertTrue(w.codec.isEnabled())
            finally:
                w.close()
