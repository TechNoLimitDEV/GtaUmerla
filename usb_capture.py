"""Windows UVC inputs. Enumerate device names without opening the laptop camera."""
from dataclasses import dataclass,field
import queue
import re
import sys
import threading
import time
import directshow
import cv2
import numpy as np


@dataclass
class Input:
    name: str
    key: str
    routes: list = field(default_factory=list)
    ordinal: int = 0


def discover(enumerate_fn=None):
    if enumerate_fn is None:
        if sys.platform != "win32":
            return []
        from cv2_enumerate_cameras import enumerate_cameras as enumerate_fn
    devices={}
    errors=[]
    for api in (cv2.CAP_DSHOW,cv2.CAP_MSMF):
        try:
            cameras=enumerate_fn(api)
        except Exception as exc:
            errors.append(exc)
            continue
        same_name={}
        for cam in cameras:
            name=cam.name.strip() or "Video input"
            path=(cam.path or "").lower()
            # DirectShow may wrap the same USB symbolic link in a moniker.
            usb=re.search(r'usb#vid_[^#]+#[^#]+',path)
            key=usb[0] if usb else path or f"{api}:{name}:{cam.index}"
            if key in devices and any(route[0]==api for route in devices[key].routes):
                key+=f":{api}:{cam.index}"
            ordinal=same_name.get(name,0)
            same_name[name]=ordinal+1
            devices.setdefault(key,Input(name,key,ordinal=ordinal)).routes.append((api,cam.index))
    if len(errors)==2:
        raise RuntimeError(str(errors[0]))
    def rank(d):
        if re.search("integrated|webcam|built.in|front|facetime|virtual|infrared",d.name,re.I):
            return 2
        return 0 if re.search("hdmi|capture|usb[0-9. ]*video|elgato|avermedia|cam link|game video",d.name,re.I) else 1
    return sorted(devices.values(),key=rank)


MODES={"auto":[(1920,1080,60),(1920,1080,30)],
       "720p30":[(1280,720,30)],"720p60":[(1280,720,60)],
       "1080p30":[(1920,1080,30)],"1080p60":[(1920,1080,60)]}


def blank(image):
    # Black signal from UVC adapters may have a bright sync line or a noisy border.
    h,w=image.shape[:2]
    sample=image[h//16:h-h//16:8,w//16:w-w//16:8]
    return np.count_nonzero(sample>25) < max(1,sample.size//500) and np.std(sample)<6


class NativeVideo:
    """Use FFmpeg DirectShow by friendly name, independently of OpenCV indexes."""
    def __init__(self,device,fmt):
        import av
        w,h,fps=fmt
        options={"video_size":f"{w}x{h}","framerate":str(fps),
                 "video_device_number":str(device.ordinal),"rtbufsize":"32M"}
        self.container=av.open("video="+device.name,format="dshow",options=options,timeout=(4.,3.))
        self.frames=self.container.decode(video=0)
        self.rate=fps

    def isOpened(self):
        return True

    def get(self,key):
        return self.rate

    def read(self):
        frame=next(self.frames)
        return True,frame.to_ndarray(format="bgr24")

    def release(self):
        self.container.close()


def profiles(device,mode,route):
    for fmt in MODES[mode]:
        if any(api==cv2.CAP_DSHOW for api,_ in device.routes):
            if route in ("auto","native"):
                yield fmt,-2,0,None
            elif route.startswith("native-"):
                yield fmt,-2,0,route.split("-")[1]
        if route.startswith("native"):
            continue
        if route in ("auto","ffmpeg") and any(api==cv2.CAP_DSHOW for api,_ in device.routes):
            yield fmt,-1,0,None
        if route=="ffmpeg":
            continue
        formats=("MJPG","YUY2",None) if route=="auto" else (route,)
        for fourcc in formats:
            for api,index in device.routes:
                yield fmt,api,index,fourcc


def frames(device,mode,stop,progress,open_fn=None,timeout=3.0,codec="auto"):
    """Isolate blocking driver calls. Keep only the freshest frame while processing."""
    emulate=open_fn is not None or sys.platform!="win32"
    open_fn=open_fn or cv2.VideoCapture
    started=time.monotonic()
    for fmt,api,index,fourcc in profiles(device,mode,codec):
        if time.monotonic()-started>45:
            break
        if stop.is_set():
            return
        if api<0 and emulate:
            continue
        backend={-2:"DirectShow Native",-1:"FFmpeg",cv2.CAP_DSHOW:"DirectShow",cv2.CAP_MSMF:"Media Foundation"}[api]
        profile=f"{fourcc or 'UVC'} {fmt[1]}p{fmt[2]}"
        progress(backend+" · "+profile)
        inbox=queue.Queue(maxsize=1)
        cancelled=threading.Event()

        def pump(api=api,index=index,fmt=fmt,fourcc=fourcc,box=inbox,abort=cancelled):
            cap=None
            try:
                if api==-2:
                    cap=directshow.VideoSource(device,fmt,fourcc)
                elif api==-1:
                    cap=NativeVideo(device,fmt)
                else:
                    cap=open_fn(index,api)
                if abort.is_set() or not cap.isOpened():
                    return
                if api>=0:
                    width,height,fps=fmt
                    if fourcc:
                        cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*fourcc))
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH,width)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT,height)
                    cap.set(cv2.CAP_PROP_FPS,fps)
                    if fourcc and api==cv2.CAP_DSHOW:
                        cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*fourcc))
                rate=cap.get(cv2.CAP_PROP_FPS)
                rate=rate if rate and 1<=rate<=240 else 30
                while not abort.is_set() and not stop.is_set():
                    ok,image=cap.read()
                    if not ok or image is None or not image.size:
                        abort.wait(.03)
                        continue
                    if image.ndim==2:
                        image=cv2.cvtColor(image,cv2.COLOR_GRAY2BGR)
                    elif image.shape[2]==4:
                        image=cv2.cvtColor(image,cv2.COLOR_BGRA2BGR)
                    if box.full():
                        try:
                            box.get_nowait()
                        except queue.Empty:
                            pass
                    box.put_nowait((image,rate))
            except (cv2.error,RuntimeError,OSError,StopIteration,ValueError,ImportError):
                pass
            finally:
                if cap is not None:
                    cap.release()

        reader=threading.Thread(target=pump,daemon=True)
        reader.start()
        seen=False
        good=bad=0
        first=None
        black_since=None
        deadline=time.monotonic()+timeout
        try:
            while not stop.is_set() and time.monotonic()<deadline:
                try:
                    image,rate=inbox.get(timeout=.1)
                except queue.Empty:
                    if not reader.is_alive():
                        break
                    continue
                now=time.monotonic()
                h,w=image.shape[:2]
                if (w,h)!=fmt[:2]:
                    bad+=1
                    if bad>=3:
                        progress(f"{profile} → {w}×{h}")
                        break
                    continue
                if blank(image):
                    good=0
                    first=None
                    if black_since is None:
                        black_since=now
                    if now-black_since>(4 if seen else .8):
                        progress("black")
                        break
                    continue
                black_since=None
                if not seen:
                    if first is None:
                        first=now
                    good+=1
                    if good<3:
                        continue
                    if now-first>.65:
                        break
                    seen=True
                    window_start=now
                    count=0
                count+=1
                if now-window_start>2:
                    if count<=4:
                        break
                    window_start=now
                    count=0
                yield image,rate,backend+(" · "+fourcc if fourcc else ""),False
                deadline=time.monotonic()+timeout
                started=time.monotonic()
        finally:
            cancelled.set()
            reader.join(.35)
    if not stop.is_set():
        raise RuntimeError("no-video")
