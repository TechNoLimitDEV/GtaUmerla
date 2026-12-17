"""Adapter between the standalone capture host and the WPF projector."""
import json
import os
from pathlib import Path
import queue
import struct
import subprocess
import sys
import threading
import time

import cv2
import numpy as np
from miami_gpu import LOOKS, Renderer


def read_exact(stream,size):
    block=stream.read(size)
    if len(block)!=size:
        raise EOFError
    return block


def packet(stream):
    size,=struct.unpack("<I",read_exact(stream,4))
    if size>2_000_000:
        raise ValueError("Oversized control message")
    if size:
        return json.loads(read_exact(stream,size))
    w,h=struct.unpack("<II",read_exact(stream,8))
    frame=read_exact(stream,1920*1080*4)
    return w,h,np.frombuffer(frame,np.uint8).reshape(1080,1920,4)


def draw(frame,options,renderer):
    look=options.get("look","Neutral")
    if look not in LOOKS or look=="Neutral" or not options.get("mix",0):
        return frame,"Оригинал"
    result=renderer.process(cv2.cvtColor(frame,cv2.COLOR_BGRA2BGR),options)
    if result is None:
        return frame,"WebGPU недоступен · оригинал · "+renderer.error[:85]
    if options.get("compare"):
        cut=frame.shape[1]//2
        result[:,:cut]=frame[:,:cut,:3]
        result[:,cut]=(185,252,110)
    return cv2.cvtColor(result,cv2.COLOR_BGR2BGRA),renderer.gpu.backend_name


def run(resources,cache):
    folder=Path(resources)/"projector"
    cache=Path(cache)
    cache.mkdir(exist_ok=True,parents=True)
    flags=dict(stdin=subprocess.PIPE,stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    lines=queue.Queue()
    frames=queue.Queue(1)
    renderer=Renderer()
    options={}
    with (cache/"projector.log").open("wb") as log:
        ui=subprocess.Popen([str(folder/"Miami.exe")],stderr=log,**flags)
        engine=None
        def send(data):
            encoded=json.dumps(data).encode()
            ui.stdin.write(struct.pack("<I",len(encoded))+encoded)
            ui.stdin.flush()
        def controls():
            try:
                for line in ui.stdout:
                    lines.put(json.loads(line))
            finally:
                lines.put({"action":"exit"})
        def receive():
            try:
                while True:
                    msg=packet(engine.stdout)
                    if isinstance(msg,dict):
                        lines.put(msg)
                    else:
                        if frames.full():
                            try: frames.get_nowait()
                            except queue.Empty: pass
                        frames.put_nowait(msg)
            except (EOFError,OSError,ValueError):
                lines.put({"ended":True})
        try:
            send({"looks":[[name,name] for name in LOOKS]})
            engine=subprocess.Popen([str(folder/"Capture"/"Capture.exe"),str(cache/"libobs")],stderr=log,**flags)
            threading.Thread(target=controls,daemon=True).start()
            threading.Thread(target=receive,daemon=True).start()
            active=False
            timestamp=0
            error=""
            while ui.poll() is None:
                while not lines.empty():
                    msg=lines.get()
                    action=msg.get("action")
                    if action=="exit":
                        return
                    if action=="look":
                        options=msg
                    elif msg.get("ended"):
                        active=False
                        send({"status":error or "libobs остановлен. Проверьте projector.log и перезапустите студию."})
                    elif action:
                        if engine.poll() is not None:
                            send({"status":"Перезапустите студию · "+error})
                            continue
                        if action in ("stop","scan","connect"):
                            active=action=="connect"
                            timestamp=0
                        engine.stdin.write(json.dumps(msg).encode()+b"\n")
                        engine.stdin.flush()
                    else:
                        if "status" in msg and not msg["status"].startswith("Загрузка"):
                            error=msg["status"]
                        send(msg)
                try:
                    w,h,frame=frames.get(timeout=.01)
                except queue.Empty:
                    continue
                if not active:
                    continue
                result,backend=draw(frame,options,renderer)
                if time.monotonic()-timestamp>1:
                    send({"status":f"LIBOBS   /   {w} × {h}   →   1920 × 1080    ·    {backend}"})
                    timestamp=time.monotonic()
                ui.stdin.write(b"\0"*4)
                ui.stdin.write(memoryview(result).cast("B"))
                ui.stdin.flush()
        except BrokenPipeError:
            pass
        finally:
            renderer.close()
            for child in (engine,ui):
                if not child: continue
                try: child.stdin.close()
                except OSError: pass
                try: child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
