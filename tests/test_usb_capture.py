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
                    def set(self,*args): return True
                    def get(self,key):
                        return 30
                    def read(self):
                        time.sleep(.005)
                        if self.first:
                            if failure=="stalled":
                                time.sleep(.5)
                            if failure=="empty":
                                return False,None
                            return True,np.zeros((1080,1920,3),np.uint8)
                        return True,np.full((1080,1920,3),100,np.uint8)
                    def release(self):
                        pass
                source=Input("USB","usb",[(cv2.CAP_DSHOW,1),(cv2.CAP_MSMF,0)])
                stream=frames(source,"auto",threading.Event(),lambda s:None,Stub,.15)
                try:
                    image,rate,backend,dark=next(stream)
                    self.assertFalse(dark)
                    self.assertTrue(backend.startswith("Media Foundation"))
                    self.assertEqual(calls,[(1,cv2.CAP_DSHOW),(0,cv2.CAP_MSMF)])
                finally:
                    stream.close()

    def test_black_with_sync_line(self):
        from usb_capture import blank
        frame=np.zeros((1080,1920,3),np.uint8)
        frame[:6]=255
        self.assertTrue(blank(frame))
        frame[300:800,400:1100]=125
        self.assertFalse(blank(frame))

    def test_1080p_fallback_rejects_vga(self):
        attempts=[]
        class Driver:
            def __init__(self,index,api):
                self.fps=0
            def set(self,key,value):
                if key==cv2.CAP_PROP_FPS:
                    self.fps=value
                    attempts.append(value)
            def isOpened(self):return True
            def get(self,key):return self.fps
            def release(self):pass
            def read(self):
                time.sleep(.004)
                shape=(480,640,3) if self.fps==60 else (1080,1920,3)
                return True,np.full(shape,100,np.uint8)
        source=Input("USB3 Video","usb",[(cv2.CAP_DSHOW,1)])
        stream=frames(source,"auto",threading.Event(),lambda s:None,Driver,1)
        try:
            image,fps,_,_=next(stream)
            self.assertEqual(image.shape[:2],(1080,1920))
            self.assertEqual(fps,30)
            self.assertEqual(attempts[0],60)
        finally:
            stream.close()

    def test_native_first_with_full_hd_fallback(self):
        from usb_capture import profiles
        source=Input("USB3 Video","usb",[(cv2.CAP_DSHOW,1)])
        self.assertEqual(list(profiles(source,"auto","native-MJPG")),
            [((1920,1080,60),-2,0,"MJPG"),((1920,1080,30),-2,0,"MJPG")])
        self.assertEqual(next(profiles(source,"auto","auto"))[1],-2)
        self.assertEqual(list(profiles(Input("cam","cam",[(cv2.CAP_MSMF,1)]),"auto","native")),[])

    def test_native_frame_and_close(self):
        from unittest.mock import patch
        from directshow import VideoSource
        import ctypes
        class FakeDLL:
            closed=False
            def video_open(self,name,ordinal,w,h,fps,fmt,result):
                self.params=(name,ordinal,w,h,fps,fmt)
                result._obj.value=9
                return 0
            def video_read(self,handle,data,size):
                ctypes.memset(data,84,size)
                return 1
            def video_close(self,handle):
                self.closed=True
        dll=FakeDLL()
        with patch("directshow.load",return_value=dll):
            source=VideoSource(Input("USB3 Video","device",ordinal=1),(1920,1080,60),"YUY2")
            ok,frame=source.read()
            self.assertTrue(ok)
            self.assertEqual(frame.shape,(1080,1920,3))
            self.assertEqual(frame[0,0,0],84)
            self.assertEqual(dll.params,("USB3 Video",1,1920,1080,60,int.from_bytes(b"YUY2","little")))
            source.release()
            self.assertTrue(dll.closed)

    def test_negotiated_hd_and_dark_transitions(self):
        dark=threading.Event()
        class Card:
            def __init__(self,*args): pass
            def isOpened(self): return True
            def get(self,key): return 50 if key==cv2.CAP_PROP_FPS else 0
            def set(self,*args): return False
            def release(self): pass
            def read(self):
                time.sleep(.005)
                return True,np.full((900,1600,3),0 if dark.is_set() else 90,np.uint8)
        source=Input("HDMI","key",[(cv2.CAP_DSHOW,0)])
        stream=frames(source,"auto",threading.Event(),lambda _:None,Card,.3)
        try:
            frame,rate,_,_=next(stream)
            self.assertEqual(frame.shape,(900,1600,3))
            self.assertEqual(rate,50)
            dark.set()
            self.assertTrue(any(next(stream)[3] for _ in range(4)))
            dark.clear()
            self.assertTrue(any(not next(stream)[3] for _ in range(4)))
        finally:
            stream.close()

    def test_driver_default_no_forced_properties(self):
        class Card:
            def __init__(self,*args): self.forced=False
            def isOpened(self): return True
            def get(self,key): return 25 if key==cv2.CAP_PROP_FPS else 0
            def set(self,*args): self.forced=True
            def release(self): pass
            def read(self):
                if self.forced: raise OSError("Driver rejected configuration")
                time.sleep(.005)
                return True,np.full((720,1280,2),128,np.uint8)
        source=Input("USB","key",[(cv2.CAP_DSHOW,0)])
        for mode in ("auto","driver"):
            with self.subTest(mode=mode):
                stream=frames(source,mode,threading.Event(),lambda _:None,Card,.35)
                try:
                    frame,rate,_,_=next(stream)
                    self.assertEqual(frame.shape,(720,1280,3))
                    self.assertEqual(rate,25)
                finally:
                    stream.close()

    def test_raw_usb_formats(self):
        from usb_capture import bgr_frame
        nv12=np.full((540,640),128,np.uint8)
        self.assertEqual(bgr_frame(nv12,"NV12",360).shape,(360,640,3))
        _,jpeg=cv2.imencode(".jpg",np.full((360,640,3),90,np.uint8))
        self.assertEqual(bgr_frame(jpeg.reshape(1,-1),"MJPG",360).shape,(360,640,3))
