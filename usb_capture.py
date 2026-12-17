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


    native_path: str = ""


def device_key(path):
    path=(path or "").lower()
    usb=re.search(r'usb#vid_[^#]+#[^#]+',path)
    return usb[0] if usb else path


def discover(enumerate_fn=None,native_fn=None):
    if enumerate_fn is None:
        if sys.platform!="win32":
            return []
        native_fn=native_fn or directshow.devices
        def enumerate_fn(api):
            from cv2_enumerate_cameras import enumerate_cameras
            return enumerate_cameras(api)
    devices={}
    errors=[]
    for api in (cv2.CAP_DSHOW,cv2.CAP_MSMF):
        try:
            cameras=list(enumerate_fn(api))
        except Exception as exc:
            errors.append(exc)
            continue
        same_name={}
        for cam in cameras:
            name=(cam.name or "").strip() or "Video input"
            key=device_key(cam.path) or f"{api}:{name}:{cam.index}"
            if key in devices and any(route[0]==api for route in devices[key].routes):
                key+=f":{api}:{cam.index}"
            ordinal=same_name.get(name,0)
            same_name[name]=ordinal+1
            devices.setdefault(key,Input(name,key,ordinal=ordinal)).routes.append((api,cam.index))
    if native_fn:
        try:
            native=list(native_fn())
        except Exception as exc:
            errors.append(exc)
            native=[]
        counts={}
        for name,path in native:
            ordinal=counts.get(name,0)
            counts[name]=ordinal+1
            key=device_key(path)
            item=devices.get(key)
            if not key:
                item=next((d for d in devices.values() if d.name==name and d.ordinal==ordinal
                           and any(api==cv2.CAP_DSHOW for api,_ in d.routes)),None)
            if item is None:
                key=key or f"native:{name}:{ordinal}"
                item=devices[key]=Input(name,key)
            item.name,item.ordinal,item.native_path=name,ordinal,path
            if not any(api==cv2.CAP_DSHOW for api,_ in item.routes):
                item.routes.append((cv2.CAP_DSHOW,None))
    if not devices and len(errors)==(3 if native_fn else 2):
        raise RuntimeError(str(errors[-1]))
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
        options={"video_device_number":str(device.ordinal),"rtbufsize":"64M"}
        if w:
            options.update(video_size=f"{w}x{h}",framerate=str(fps))
        self.container=av.open("video="+device.name,format="dshow",options=options,timeout=(4.,3.))
        self.frames=self.container.decode(video=0)
        self.rate=float(self.container.streams.video[0].average_rate or fps or 30)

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
    if isinstance(mode,tuple):
        w,h,code,interval=mode
        yield (w,h,-interval),-2,0,code
        return
    if mode=="driver":
        yield from driver_profiles(device)
        return
    formats_to_try=MODES[mode]
    if mode=="auto" and route=="auto":
        formats_to_try=formats_to_try+MODES["720p60"]+MODES["720p30"]
        native=any(api==cv2.CAP_DSHOW for api,_ in device.routes)
        if native:
            for fmt in formats_to_try[:2]:
                yield fmt,-2,0,None
        # Give indexed inputs one full-HD attempt before accepting their defaults.
        for api,index in device.routes:
            if index is not None:
                yield formats_to_try[0],api,index,"MJPG"
        # Some UVC drivers only start if their negotiated media type is left alone.
        # Try these routes before spending the timeout on forced codecs.
        yield from driver_profiles(device)
        if native:
            for fmt in formats_to_try[2:]:
                yield fmt,-2,0,None
    for fmt in formats_to_try:
        if any(api==cv2.CAP_DSHOW for api,_ in device.routes):
            if route in ("auto","native") and not (mode=="auto" and route=="auto"):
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
            if route=="auto" and mode=="auto" and fmt==formats_to_try[0] and fourcc=="MJPG":
                continue
            for api,index in device.routes:
                if index is not None:
                    yield fmt,api,index,fourcc


def driver_profiles(device):
    for api,index in device.routes:
        if index is not None:
            yield (0,0,0),api,index,None
    if any(api==cv2.CAP_DSHOW for api,_ in device.routes):
        yield (0,0,0),-1,0,None


def bgr_frame(image, fourcc, height):
    """OpenCV backends may deliver raw UVC data even with RGB conversion on."""
    if image.dtype!=np.uint8:
        raise ValueError("Unsupported sample type")
    if image.ndim==2 and image.shape[0]==1:
        decoded=cv2.imdecode(image,cv2.IMREAD_COLOR)
        if decoded is None:
            raise ValueError("Invalid MJPEG frame")
        return decoded
    if image.ndim==2:
        if fourcc=="NV12" and height and image.shape[0]==height*3//2:
            return cv2.cvtColor(image,cv2.COLOR_YUV2BGR_NV12)
        return cv2.cvtColor(image,cv2.COLOR_GRAY2BGR)
    if image.ndim!=3:
        raise ValueError("Invalid capture sample")
    if image.shape[2]==4:
        return cv2.cvtColor(image,cv2.COLOR_BGRA2BGR)
    if image.shape[2]==2:
        conversion=cv2.COLOR_YUV2BGR_UYVY if fourcc=="UYVY" else cv2.COLOR_YUV2BGR_YUY2
        return cv2.cvtColor(image,conversion)
    if image.shape[2]!=3:
        raise ValueError("Unsupported channel count")
    return image


def frames(device,mode,stop,progress,open_fn=None,timeout=3.0,codec="auto"):
    """Isolate blocking driver calls. Keep only the freshest frame while processing."""
    emulate=open_fn is not None or sys.platform!="win32"
    open_fn=open_fn or cv2.VideoCapture
    started=time.monotonic()
    failures=queue.SimpleQueue()
    for fmt,api,index,fourcc in profiles(device,mode,codec):
        if time.monotonic()-started>45:
            break
        if stop.is_set():
            return
        if api<0 and emulate:
            continue
        backend={-2:"DirectShow Native",-1:"FFmpeg",cv2.CAP_DSHOW:"DirectShow",cv2.CAP_MSMF:"Media Foundation"}[api]
        label=directshow.format_name(fourcc) if isinstance(fourcc,int) else fourcc
        if fmt[2]:
            fps_label=fmt[2] if fmt[2]>0 else round(-10_000_000/fmt[2],2)
            profile=f"{label or 'UVC'} {fmt[1]}p{fps_label}"
        else:
            profile="Driver default"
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
                if api>=0 and fmt[0]:
                    width,height,fps=fmt
                    if fourcc:
                        cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*fourcc))
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH,width)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT,height)
                    cap.set(cv2.CAP_PROP_FPS,fps)
                    if fourcc and api==cv2.CAP_DSHOW:
                        cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*fourcc))
                actual=fourcc
                height=fmt[1]
                if api>=0:
                    code=cap.get(cv2.CAP_PROP_FOURCC)
                    if code and 0<code<2**32:
                        actual=directshow.format_name(int(code))
                    height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or height)
                rate=cap.get(cv2.CAP_PROP_FPS)
                rate=rate if rate and 1<=rate<=240 else 30
                while not abort.is_set() and not stop.is_set():
                    ok,image=cap.read()
                    if not ok or image is None or not image.size:
                        abort.wait(.03)
                        continue
                    image=bgr_frame(image,actual,height)
                    if box.full():
                        try:
                            box.get_nowait()
                        except queue.Empty:
                            pass
                    box.put_nowait((image,rate))
            except (cv2.error,RuntimeError,OSError,StopIteration,ValueError,ImportError) as exc:
                if api==-2: failures.put(str(exc))
            finally:
                if cap is not None:
                    cap.release()

        reader=threading.Thread(target=pump,daemon=True)
        reader.start()
        seen=False
        bad=0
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
                # Preserve exact manual requests. In Auto, a working HD feed is
                # preferable to cycling through every nominal resolution.
                negotiated=mode=="driver" or (mode=="auto" and w>=1280 and h>=720)
                if not negotiated and (w,h)!=fmt[:2]:
                    bad+=1
                    if bad>=3:
                        progress(f"{profile} → {w}×{h}")
                        break
                    continue
                dark=blank(image)
                if dark and not seen:
                    if black_since is None:
                        black_since=now
                    if now-black_since>.8:
                        progress("black")
                        break
                    continue
                # Once connected, fades to black and loading screens are valid
                # video. Only a real read timeout should tear the route down.
                seen=True
                yield image,rate,backend+(" · "+label if label else ""),dark
                deadline=time.monotonic()+timeout
                started=time.monotonic()
        finally:
            cancelled.set()
            reader.join(.35)
    if not stop.is_set():
        if isinstance(mode,tuple) and not failures.empty():
            raise RuntimeError(failures.get())
        raise RuntimeError("no-video")

def local_video(path,stop):
    """Pace local playback by the video clock. No audio or network input."""
    cap=cv2.VideoCapture(path,cv2.CAP_FFMPEG)
    try:
        fps=cap.get(cv2.CAP_PROP_FPS)
        fps=fps if 1<=fps<=240 else 30
        deadline=time.monotonic()
        while not stop.is_set():
            ok,image=cap.read()
            if not ok:
                break
            if stop.wait(max(0,deadline-time.monotonic())):
                return
            yield image,fps,"File",False
            deadline=max(deadline+1/fps,time.monotonic())
    finally:
        cap.release()
