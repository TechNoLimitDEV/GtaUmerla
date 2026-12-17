"""DirectShow capture graph. Keep open, read and close on the same COM thread."""
import ctypes as c
from pathlib import Path
import numpy as np


def load():
    dll=c.CDLL(str(Path(__file__).with_name("capture_win.dll")))
    dll.video_open.argtypes=[c.c_wchar_p,c.c_int,c.c_int,c.c_int,c.c_int,c.c_int,c.POINTER(c.c_void_p)]
    dll.video_open.restype=c.c_long
    dll.video_read.argtypes=[c.c_void_p,c.c_void_p,c.c_int]
    dll.video_read.restype=c.c_int
    dll.video_close.argtypes=[c.c_void_p]
    dll.video_close.restype=None
    return dll


class VideoSource:
    def __init__(self,device,fmt,fourcc=None):
        self.lib=load()
        self.handle=c.c_void_p()
        self.width,self.height,self.rate=fmt
        request=int.from_bytes(fourcc.encode("ascii"),"little") if fourcc else 0
        hr=self.lib.video_open(device.name,device.ordinal,*fmt,request,c.byref(self.handle))
        if hr<0 or not self.handle.value:
            raise OSError(f"DirectShow 0x{hr & 0xffffffff:08X}")

    def isOpened(self):
        return bool(self.handle.value)

    def get(self,key):
        return self.rate

    def read(self):
        output=np.empty((self.height,self.width,3),np.uint8)
        status=self.lib.video_read(self.handle,output.ctypes.data,output.nbytes)
        if status<0:
            raise OSError("DirectShow buffer")
        return status==1,output if status else None

    def release(self):
        if self.handle.value:
            self.lib.video_close(self.handle)
            self.handle=c.c_void_p()
