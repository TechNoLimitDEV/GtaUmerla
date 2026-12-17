import threading
import time
import unittest
from types import SimpleNamespace
import cv2
import numpy as np
from usb_capture import Input,discover,frames


class USBTests(unittest.TestCase):
    def test_backend_remapping(self):
        def enumerate_fn(api):
            names=["Integrated Webcam","USB3.0 HDMI Capture"]
            if api==cv2.CAP_MSMF:
                names.reverse()
            return [SimpleNamespace(name=name,path="USB#VID_1234&PID_5678#"+name+"#link",index=i)
                    for i,name in enumerate(names)]
        devices=discover(enumerate_fn)
        self.assertEqual(len(devices),2)
        self.assertEqual(devices[0].name,"USB3.0 HDMI Capture")
        self.assertEqual(devices[0].routes,[(cv2.CAP_DSHOW,1),(cv2.CAP_MSMF,0)])
        self.assertEqual(discover(lambda api:[]),[])

    def test_black_and_stalled_fallback(self):
        for failure in ["black","stalled","closed","empty"]:
            with self.subTest(failure=failure):
                calls=[]
                class Stub:
                    def __init__(self,index,api):
                        calls.append((index,api))
                        self.first=api==cv2.CAP_DSHOW
                    def isOpened(self):
                        return not (self.first and failure=="closed")
                    def get(self,key):
                        return 30
                    def read(self):
                        time.sleep(.005)
                        if self.first:
                            if failure=="stalled":
                                time.sleep(.5)
                            if failure=="empty":
                                return False,None
                            return True,np.zeros((80,100,3),np.uint8)
                        return True,np.full((80,100,3),100,np.uint8)
                    def release(self):
                        pass
                source=Input("USB","usb",[(cv2.CAP_DSHOW,1),(cv2.CAP_MSMF,0)])
                stream=frames(source,"auto",threading.Event(),lambda s:None,Stub,.15)
                try:
                    image,rate,backend,dark=next(stream)
                    self.assertFalse(dark)
                    self.assertEqual(backend,"Media Foundation")
                    self.assertEqual(calls,[(1,cv2.CAP_DSHOW),(0,cv2.CAP_MSMF)])
                finally:
                    stream.close()
