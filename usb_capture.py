"""Windows UVC inputs. Enumerate device names without opening the laptop camera."""
from dataclasses import dataclass,field
import queue
import re
import sys
import threading
import time
import cv2
import numpy as np


@dataclass
class Input:
    name: str
    key: str
    routes: list = field(default_factory=list)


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
        for cam in cameras:
            name=cam.name.strip() or "Video input"
            path=(cam.path or "").lower()
            # DirectShow may wrap the same USB symbolic link in a moniker.
            usb=re.search(r'usb#vid_[^#]+#[^#]+',path)
            key=usb[0] if usb else path or f"{api}:{name}:{cam.index}"
            if key in devices and any(route[0]==api for route in devices[key].routes):
                key+=f":{api}:{cam.index}"
            devices.setdefault(key,Input(name,key)).routes.append((api,cam.index))
    if len(errors)==2:
        raise RuntimeError(str(errors[0]))
    def rank(d):
        if re.search("integrated|webcam|built.in|front|facetime|virtual|infrared",d.name,re.I):
            return 2
        return 0 if re.search("hdmi|capture|usb video|elgato|avermedia|cam link|game video",d.name,re.I) else 1
    return sorted(devices.values(),key=rank)


MODES={"auto":[None,(1280,720,30),(1920,1080,30),(1920,1080,60)],
       "720p30":[(1280,720,30)],"1080p30":[(1920,1080,30)],"1080p60":[(1920,1080,60)]}


def frames(device,mode,stop,progress,open_fn=None,timeout=3.5):
    """Isolate blocking driver calls. Keep only the freshest frame while processing."""
    open_fn=open_fn or cv2.VideoCapture
    for fmt in MODES[mode]:
        for api,index in device.routes:
            if stop.is_set():
                return
            backend="DirectShow" if api==cv2.CAP_DSHOW else "Media Foundation"
            profile="Auto" if fmt is None else f"MJPEG {fmt[1]}p{fmt[2]}"
            progress(backend+" · "+profile)
            inbox=queue.Queue(maxsize=1)
            cancelled=threading.Event()

            def pump(api=api,index=index,fmt=fmt,box=inbox,abort=cancelled):
                cap=None
                try:
                    cap=open_fn(index,api)
                    if abort.is_set() or not cap.isOpened():
                        return
                    if fmt:
                        width,height,fps=fmt
                        cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*"MJPG"))
                        cap.set(cv2.CAP_PROP_FRAME_WIDTH,width)
                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT,height)
                        cap.set(cv2.CAP_PROP_FPS,fps)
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
                except (cv2.error,RuntimeError,OSError):
                    pass
                finally:
                    if cap is not None:
                        cap.release()

            reader=threading.Thread(target=pump,daemon=True)
            reader.start()
            seen=False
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
                    sample=image[::16,::16]
                    dark=sample.max()<=18 and np.ptp(sample)<=5
                    if dark:
                        if black_since is None:
                            black_since=now
                        if now-black_since>1.2:
                            progress("black")
                            if seen and now-black_since>10:
                                break
                        if not seen:
                            continue
                    else:
                        black_since=None
                    seen=True
                    yield image,rate,backend,dark
                    deadline=time.monotonic()+timeout
            finally:
                cancelled.set()
                reader.join(.35)
    if not stop.is_set():
        raise RuntimeError("no-video")
