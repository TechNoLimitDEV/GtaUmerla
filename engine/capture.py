# SPDX-License-Identifier: GPL-2.0-or-later
"""Headless libobs host, Windows x64. No Qt, OBS frontend, or system camera fallback."""
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import struct
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

VERSION="32.0.4"
URL=f"https://github.com/obsproject/obs-studio/releases/download/{VERSION}/OBS-Studio-{VERSION}-Windows-x64.zip"
SHA="fd367a7f156319426f1a600720c1288ad0011da168dff41e0f94dbb18cc1dc0f"
P,S,I,U,B,L=c.c_void_p,c.c_char_p,c.c_int,c.c_uint32,c.c_bool,c.c_int64
W,H=1920,1080


def install(root,notify):
    target=root/VERSION
    if (target/"ready").is_file():
        return target
    root.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        archive=Path(tmp)/"obs.zip"
        digest=hashlib.sha256()
        with urllib.request.urlopen(URL,timeout=40) as response,archive.open("wb") as out:
            while chunk:=response.read(1024*1024):
                digest.update(chunk)
                out.write(chunk)
                notify(f"Загрузка libobs  ·  {out.tell()//1048576} / 176 МБ")
        if digest.hexdigest()!=SHA:
            raise ValueError("Контрольная сумма OBS не совпала")
        stage=Path(tmp)/"runtime"
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if ((name.startswith("bin/64bit/") and name.lower().endswith(".dll"))
                    or name.startswith(("data/libobs/","data/obs-plugins/win-dshow/"))
                    or name=="obs-plugins/64bit/win-dshow.dll"):
                    z.extract(name,stage)
        for name in ("bin/64bit/obs.dll","bin/64bit/libobs-d3d11.dll","obs-plugins/64bit/win-dshow.dll"):
            if not (stage/name).is_file():
                raise RuntimeError("Отсутствует "+name)
        (stage/"ready").write_text(SHA)
        if not target.exists():
            stage.rename(target)
    return target


class VideoInfo(c.Structure):
    _fields_=[("module",S)]+[(key,U) for key in "num den bw bh ow oh fmt adapter".split()]+[
        ("gpu",B),("space",I),("range",I),("scale",I)]


class Frame(c.Structure):
    _fields_=[("planes",P*8),("stride",U*8),("ts",c.c_uint64)]


Callback=c.CFUNCTYPE(None,P,c.POINTER(Frame))


def settings(cmd):
    resolution=cmd.get("resolution","")
    if resolution:
        match=re.fullmatch(r"(\d{2,5})[xX×](\d{2,5})",resolution)
        if not match or not all(64<=int(n)<=8192 for n in match.groups()):
            raise ValueError("Введите размер в виде 1920x1080")
        resolution="x".join(match.groups())
    fps=float(cmd.get("fps") or 0)
    if not 0<=fps<=240:
        raise ValueError("FPS вне диапазона 0–240")
    audio=cmd.get("audio","")
    return dict(video_device_id=cmd["device"],res_type=int(bool(resolution)),
                resolution=resolution,frame_interval=round(10000000/fps) if fps else -1,
                video_format=int(cmd.get("pixel",0)),color_space=cmd.get("space","default"),
                color_range=cmd.get("range","default"),buffering=int(cmd.get("buffer",0)),
                flip_vertically=cmd.get("flip",False),hw_decode=cmd.get("decode",False),
                use_custom_audio_device=bool(audio),audio_device_id=audio,
                audio_output_mode=0,active=True)


class Engine:
    def __init__(self,root):
        self.root=root.resolve()
        folder=self.root/"bin/64bit"
        os.chdir(folder)
        self.dll_dir=os.add_dll_directory(str(folder))
        dll=self.dll=c.CDLL(str(folder/"obs.dll"))
        # Keep the Windows graphics module loaded and resolve its dependent DLLs here.
        self.graphics=c.CDLL(str(folder/"libobs-d3d11.dll"))
        def bind(name,ret,*args):
            fn=getattr(dll,"obs_"+name)
            fn.restype,fn.argtypes=ret,args
            setattr(self,name,fn)
        bind("startup",B,S,S,P)
        bind("shutdown",None)
        bind("reset_video",I,P)
        bind("reset_audio",B,P)
        bind("open_module",I,P,S,S)
        bind("init_module",B,P)
        bind("post_load_modules",None)
        bind("get_source_properties",P,S)
        bind("properties_get",P,P,S)
        bind("properties_destroy",None,P)
        bind("property_modified",B,P,P)
        bind("property_button_clicked",B,P,P)
        bind("property_list_item_count",c.c_size_t,P)
        for key,kind in (("name",S),("string",S),("int",L),("disabled",B)):
            bind("property_list_item_"+key,kind,P,c.c_size_t)
        bind("data_create_from_json",P,S)
        bind("data_release",None,P)
        bind("source_create",P,S,S,P,P)
        bind("source_properties",P,P)
        bind("source_get_width",U,P)
        bind("source_get_height",U,P)
        bind("source_release",None,P)
        bind("source_set_monitoring_type",None,P,I)
        bind("scene_create",P,S)
        bind("scene_release",None,P)
        bind("scene_add",P,P,P)
        bind("sceneitem_set_bounds_type",None,P,I)
        bind("sceneitem_set_bounds",None,P,P)
        bind("scene_get_source",P,P)
        bind("set_output_source",None,U,P)
        bind("add_raw_video_callback",None,P,Callback,P)
        bind("remove_raw_video_callback",None,Callback,P)
        self.frames=queue.Queue(1)
        self.callback=Callback(self.copy)
        self.source=self.scene=None
        self.attached=False

    def start(self):
        if not self.startup(b"en-US",None,None):
            raise RuntimeError("obs_startup")
        self.started=True
        if not self.reset_audio((U*2)(48000,2)):
            raise RuntimeError("libobs audio")
        info=VideoInfo(b"libobs-d3d11",60,1,W,H,W,H,7,0,False,2,2,0)
        error=self.reset_video(c.byref(info))
        if error:
            raise RuntimeError(f"libobs D3D11: {error}")
        module=P()
        path=str(self.root/"obs-plugins/64bit/win-dshow.dll").replace(chr(92),"/").encode()
        data=str(self.root/"data/obs-plugins/win-dshow").replace(chr(92),"/").encode()
        if self.open_module(c.byref(module),path,data)!=0 or not self.init_module(module):
            raise RuntimeError("win-dshow.dll")
        self.post_load_modules()

    def options(self,cmd):
        props=self.get_source_properties(b"dshow_input")
        if not props:
            raise RuntimeError("OBS dshow_input")
        def field(key):
            return self.properties_get(props,key.encode())
        def choices(key,number=False):
            p=field(key)
            if not p:
                return []
            value=self.property_list_item_int if number else self.property_list_item_string
            return [[self.property_list_item_name(p,i).decode(errors="replace"),
                     str(value(p,i)) if number else value(p,i).decode(errors="replace")]
                    for i in range(self.property_list_item_count(p))
                    if not self.property_list_item_disabled(p,i)]
        data=None
        try:
            if "device" not in cmd:
                return dict(devices=choices("video_device_id"),audio=choices("audio_device_id"))
            config=settings(cmd)
            config["res_type"]=1
            data=self.data_create_from_json(json.dumps(config,ensure_ascii=False).encode())
            for key in ("video_device_id","res_type","resolution","frame_interval"):
                self.property_modified(field(key),data)
            return dict(sizes=choices("resolution"),rates=choices("frame_interval",True),
                        pixels=choices("video_format",True))
        finally:
            if data:
                self.data_release(data)
            self.properties_destroy(props)

    def connect(self,cmd):
        self.stop()
        data=self.data_create_from_json(json.dumps(settings(cmd),ensure_ascii=False).encode())
        self.source=self.source_create(b"dshow_input",b"Miami HDMI",data,None)
        self.data_release(data)
        if not self.source:
            raise RuntimeError("OBS не создал источник")
        self.source_set_monitoring_type(self.source,int(cmd.get("monitor",False)))
        self.scene=self.scene_create(b"Miami Projector")
        if not self.scene:
            raise RuntimeError("OBS scene")
        item=self.scene_add(self.scene,self.source)
        if not item:
            raise RuntimeError("OBS scene item")
        self.sceneitem_set_bounds_type(item,2)
        self.sceneitem_set_bounds(item,(c.c_float*2)(W,H))
        self.set_output_source(0,self.scene_get_source(self.scene))
        self.add_raw_video_callback(None,self.callback,None)
        self.attached=True

    def copy(self,_,ptr):
        if self.frames.full() or not ptr:
            return
        f=ptr.contents
        if f.planes[0] and f.stride[0]>=W*4:
            raw=c.string_at(f.planes[0],f.stride[0]*H)
            if f.stride[0]!=W*4:
                raw=b"".join(raw[i:i+W*4] for i in range(0,len(raw),f.stride[0]))
            self.frames.put_nowait(raw)

    def stop(self):
        if self.attached:
            self.remove_raw_video_callback(self.callback,None)
            self.attached=False
        if self.scene:
            self.set_output_source(0,None)
            self.scene_release(self.scene)
            self.scene=None
        if self.source:
            self.source_release(self.source)
            self.source=None
        while not self.frames.empty():
            self.frames.get_nowait()


def main():
    import msvcrt
    out=os.fdopen(os.dup(1),"wb")
    os.dup2(2,1)
    c.windll.kernel32.SetStdHandle(-11,c.c_void_p(msvcrt.get_osfhandle(2)))
    def send(**msg):
        raw=json.dumps(msg).encode()
        out.write(struct.pack("<I",len(raw))+raw)
        out.flush()
    def status(text):
        send(status=text)
    root=Path(sys.argv[1]).resolve()
    engine=None
    try:
        engine=Engine(install(root,status))
        if "--test" in sys.argv:
            return
        engine.start()
        send(**engine.options({}))
        commands=queue.Queue()
        def reader():
            for line in sys.stdin.buffer:
                commands.put(json.loads(line))
            commands.put({"action":"exit"})
        threading.Thread(target=reader,daemon=True).start()
        last=0
        while True:
            try:
                cmd=commands.get(timeout=0 if engine.attached else .1)
            except queue.Empty:
                cmd=None
            if cmd:
                action=cmd["action"]
                try:
                    if action=="exit":
                        break
                    if action=="stop":
                        engine.stop()
                        status("Отключено")
                    elif action=="connect":
                        engine.connect(cmd)
                        last=time.monotonic()
                        status("Ожидание сигнала HDMI")
                    elif action in ("video_config","xbar_config") and engine.source:
                        props=engine.source_properties(engine.source)
                        prop=engine.properties_get(props,action.encode())
                        if prop:
                            engine.property_button_clicked(prop,engine.source)
                        engine.properties_destroy(props)
                    elif action in ("query","scan"):
                        if action=="scan":
                            engine.stop()
                        send(**engine.options(cmd))
                except Exception as exc:
                    status(str(exc))
            if engine.attached:
                try:
                    frame=engine.frames.get(timeout=.025)
                except queue.Empty:
                    continue
                width=engine.source_get_width(engine.source)
                height=engine.source_get_height(engine.source)
                if not width or not height:
                    if time.monotonic()-last>5:
                        status("Нет видеокадров. Закройте Streamlabs и выберите формат устройства.")
                        last=time.monotonic()
                    continue
                out.write(struct.pack("<III",0,width,height))
                out.write(frame)
                out.flush()
    except Exception as exc:
        status(str(exc))
        raise
    finally:
        if engine and getattr(engine,"started",False):
            engine.stop()
            engine.shutdown()


if __name__=="__main__":
    main()
