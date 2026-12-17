import sys, os, json, time, subprocess, shutil, threading
from pathlib import Path
from datetime import datetime, timezone

import cv2
import numpy as np
import psutil
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QSlider, QComboBox, QSpinBox, QCheckBox,
    QFileDialog, QMessageBox, QInputDialog, QFrame, QScrollArea)

APP_VERSION = "0.1.0 BETA"
APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "GtaUmerla"
APP_DIR.mkdir(parents=True, exist_ok=True)
PRESETS_FILE = APP_DIR / "presets.json"
SETTINGS_FILE = APP_DIR / "settings.json"
LS_PROFILE_FILE = APP_DIR / "lossless_scaling_profile.json"
TELEGRAM = "https://t.me/Sokratsq"

PROFILES = {
 "Vice City": {"lut":"Vice City","contrast":108,"saturation":125,"exposure":0,"bloom":45,"glow":50,"shadow":25,"sharpen":45,"fog":0,"grain":8,"vignette":10},
 "Natural": {"lut":"Natural","contrast":102,"saturation":100,"exposure":0,"bloom":10,"glow":0,"shadow":15,"sharpen":40,"fog":0,"grain":0,"vignette":0},
 "Cinematic": {"lut":"Cinematic","contrast":112,"saturation":105,"exposure":-3,"bloom":30,"glow":25,"shadow":20,"sharpen":38,"fog":12,"grain":12,"vignette":22},
 "Night Drive": {"lut":"Night Drive","contrast":112,"saturation":112,"exposure":5,"bloom":45,"glow":70,"shadow":48,"sharpen":40,"fog":20,"grain":4,"vignette":15},
 "Performance": {"lut":"Natural","contrast":103,"saturation":100,"exposure":0,"bloom":0,"glow":0,"shadow":0,"sharpen":25,"fog":0,"grain":0,"vignette":0}
}
SLIDERS = [("contrast","Contrast",50,160),("saturation","Saturation",0,180),("exposure","Exposure",-30,30),
 ("bloom","Bloom",0,100),("glow","Headlight / Lamp Glow",0,100),("shadow","Shadow Lift",0,100),
 ("sharpen","Sharpen",0,100),("fog","Fog",0,100),("grain","Film Grain",0,100),("vignette","Vignette",0,100)]

def read_json(path, default):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except Exception: return default

def write_json(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)

def detect_nvidia():
    exe = shutil.which("nvidia-smi")
    if not exe: return []
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total,memory.used,driver_version,utilization.gpu,temperature.gpu",
            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3, check=True).stdout
        result = []
        for line in out.splitlines():
            parts = [x.strip() for x in line.split(",")]
            if len(parts) >= 6:
                try:
                    result.append({"name":parts[0],"vram_mb":int(float(parts[1])),"used_mb":int(float(parts[2])),
                        "driver":parts[3],"gpu":int(float(parts[4])),"temp":int(float(parts[5]))})
                except ValueError: pass
        return result
    except Exception: return []

def gpu_tier(gpu):
    v = int((gpu or {}).get("vram_mb", 0))
    return "entry" if v and v <= 4096 else "balanced" if v <= 8192 else "high" if v <= 12288 else "ultra"

def effects(frame, opts, rng):
    out = frame.copy()
    lut = opts.get("lut","Natural")
    amount = opts.get("grade",35)/100.0
    f = out.astype(np.float32)/255.0
    lum = .114*f[:,:,0]+.587*f[:,:,1]+.299*f[:,:,2]
    if lut == "Vice City":
        f[:,:,0] += (1-lum)*.035*amount
        f[:,:,2] += (1-lum)*.075*amount + lum*.045*amount
    elif lut == "Cinematic":
        f[:,:,0] += (1-lum)*.045*amount
        f[:,:,2] += lum*.06*amount
    elif lut == "Night Drive":
        f[:,:,0] += (1-lum)*.07*amount
        f[:,:,2] += lum*.05*amount
    f = (f-.5)*(opts.get("contrast",100)/100.0)+.5
    f *= opts.get("saturation",100)/100.0
    f *= 2.0**(opts.get("exposure",0)/100.0)
    out = np.clip(f*255,0,255).astype(np.uint8)
    bloom = opts.get("bloom",0)/100.0
    glow = opts.get("glow",0)/100.0
    if bloom or glow:
        bright = cv2.threshold(cv2.cvtColor(out,cv2.COLOR_BGR2GRAY),195,255,cv2.THRESH_BINARY)[1]
        blur = cv2.GaussianBlur(out,(0,0),10)
        mask = cv2.GaussianBlur(bright,(0,0),9).astype(np.float32)[...,None]/255.0
        out = np.clip(out.astype(np.float32)+blur.astype(np.float32)*mask*(bloom*.32+glow*.42),0,255).astype(np.uint8)
    shadow = opts.get("shadow",0)/100.0
    if shadow:
        lab=cv2.cvtColor(out,cv2.COLOR_BGR2LAB); l,a,b=cv2.split(lab); x=l.astype(np.float32)/255
        l=np.clip((x+(1-x)**2*shadow*.30)*255,0,255).astype(np.uint8)
        out=cv2.cvtColor(cv2.merge([l,a,b]),cv2.COLOR_LAB2BGR)
    sharp=opts.get("sharpen",0)/100.0
    if sharp:
        blur=cv2.GaussianBlur(out,(0,0),1.0)
        out=cv2.addWeighted(out,1+sharp*.65,blur,-sharp*.65,0)
    fog=opts.get("fog",0)/100.0
    if fog:
        h,w=out.shape[:2]; mask=np.linspace(.02,.25,h,dtype=np.float32)[:,None,None]*fog
        fog_color=np.full_like(out,170,dtype=np.float32)
        out=np.clip(out.astype(np.float32)*(1-mask)+fog_color*mask,0,255).astype(np.uint8)
    grain=opts.get("grain",0)/100.0
    if grain:
        noise=rng.normal(0,grain*9,out.shape[:2]).astype(np.float32)
        out=np.clip(out.astype(np.float32)+noise[:,:,None],0,255).astype(np.uint8)
    vig=opts.get("vignette",0)/100.0
    if vig:
        h,w=out.shape[:2]; x=np.linspace(-1,1,w)[None,:]; y=np.linspace(-1,1,h)[:,None]
        mask=np.clip(1-vig*.48*(x*x+y*y),.45,1).astype(np.float32)
        out=np.clip(out.astype(np.float32)*mask[:,:,None],0,255).astype(np.uint8)
    return out

class CaptureWorker(QThread):
    frame = Signal(QImage)
    status = Signal(str,bool)
    metrics = Signal(dict)
    def __init__(self,index,low_latency=False):
        super().__init__(); self.index=index; self.stop_event=threading.Event()
        self.lock=threading.Lock(); self.opts=dict(PROFILES["Natural"]); self.mode="Processed"
        self.low_latency=low_latency; self.rng=np.random.default_rng(); self.proc=psutil.Process(os.getpid())
    def configure(self,opts,mode,low_latency):
        with self.lock: self.opts=dict(opts); self.mode=mode; self.low_latency=low_latency
    def stop(self):
        self.stop_event.set(); self.wait(4000)
    def run(self):
        cap=cv2.VideoCapture(self.index,cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release(); self.status.emit("Не удалось открыть карту захвата. Проверьте устройство и драйвер.",False); return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,1920); cap.set(cv2.CAP_PROP_FRAME_HEIGHT,1080)
        cap.set(cv2.CAP_PROP_FPS,60); cap.set(cv2.CAP_PROP_BUFFERSIZE,1)
        w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        source_fps=cap.get(cv2.CAP_PROP_FPS) or 60
        self.status.emit(f"HDMI {w}×{h} · {source_fps:.0f} FPS (requested 1080p60)",True)
        n=0; over=0; t0=time.perf_counter()
        while not self.stop_event.is_set():
            ok,original=cap.read()
            if not ok: time.sleep(.004); continue
            with self.lock: opts=dict(self.opts); mode=self.mode; low=self.low_latency
            if low:
                opts["grain"]=0; opts["fog"]=0
            start=time.perf_counter()
            processed=effects(original,opts,self.rng)
            elapsed=(time.perf_counter()-start)*1000
            if elapsed>16.67: over+=1
            if mode=="Original": display=original
            elif mode=="A/B":
                display=processed.copy(); cut=display.shape[1]//2
                display[:,:cut]=original[:,:cut]; cv2.line(display,(cut,0),(cut,h-1),(190,255,80),2)
            else: display=processed
            rgb=cv2.cvtColor(display,cv2.COLOR_BGR2RGB)
            q=QImage(rgb.data,rgb.shape[1],rgb.shape[0],int(rgb.strides[0]),QImage.Format_RGB888).copy()
            self.frame.emit(q); n+=1
            now=time.perf_counter()
            if now-t0>=1:
                try: cpu=f"{self.proc.cpu_percent():.0f}%"; ram=f"{self.proc.memory_info().rss/1024**3:.2f} GB"
                except Exception: cpu=ram="N/A"
                gpu=detect_nvidia(); g=gpu[0] if gpu else {}
                self.metrics.emit({"fps":f"{n/(now-t0):.1f}","frame_ms":f"{elapsed:.1f} ms","over":str(over),
                    "cpu":cpu,"ram":ram,"gpu":f"{g.get('gpu','N/A')}%","temp":f"{g.get('temp','N/A')} °C",
                    "vram":f"{g.get('used_mb',0)/1024:.1f}/{g.get('vram_mb',0)/1024:.1f} GB" if g else "N/A"})
                n=0; over=0; t0=now
        cap.release(); self.status.emit("Захват остановлен",False)

class SliderRow(QWidget):
    changed=Signal()
    def __init__(self,key,label,lo,hi,value):
        super().__init__(); self.key=key
        row=QHBoxLayout(self); row.setContentsMargins(0,1,0,1)
        row.addWidget(QLabel(label),2); self.slider=QSlider(Qt.Horizontal); self.slider.setRange(lo,hi); self.slider.setValue(value)
        self.value=QLabel(str(value)); self.value.setFixedWidth(34)
        row.addWidget(self.slider,3); row.addWidget(self.value)
        self.slider.valueChanged.connect(lambda v:(self.value.setText(str(v)),self.changed.emit()))
    def get(self): return self.slider.value()

class Fullscreen(QMainWindow):
    def __init__(self,parent):
        super().__init__(parent); self.setWindowTitle("GtaUmerla Fullscreen Preview")
        self.label=QLabel("Ожидание HDMI-сигнала"); self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet("background:#000;color:#c7ff72;font-size:22px"); self.setCentralWidget(self.label)
    def show_frame(self,pix):
        self.label.setPixmap(pix.scaled(self.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Escape,Qt.Key_F11): self.close()
        else: super().keyPressEvent(e)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle(f"GtaUmerla {APP_VERSION} · NVIDIA Visual Studio")
        self.resize(1360,900); self.worker=None; self.low_latency=False; self.mode="Processed"
        self.gpus=detect_nvidia(); self.gpu=self.gpus[0] if self.gpus else {}
        self.ls_path=read_json(SETTINGS_FILE,{}).get("ls_path","")
        self.custom=read_json(PRESETS_FILE,{})
        self.rows={}; self.fullscreen=None; self.last_metrics={}
        self.build_ui(); self.apply_profile("Natural")
    def panel(self):
        p=QFrame(); p.setObjectName("panel"); return p
    def build_ui(self):
        self.setStyleSheet("""
        QMainWindow,QWidget{background:#0a1019;color:#edf3fa;font-family:'Segoe UI';font-size:10pt}
        QLabel#brand{color:#c7ff72;font-size:25pt;font-weight:800}
        QLabel#section{color:#c7ff72;font-weight:800}
        QLabel#muted{color:#91a1b5}
        QFrame#panel{background:#121d2b;border:1px solid #27394e;border-radius:11px}
        QPushButton{background:#23354a;border:1px solid #31465e;border-radius:7px;padding:8px 11px;font-weight:600}
        QPushButton:hover{background:#314b66}
        QPushButton#primary{background:#c7ff72;color:#10170b;border:0;font-weight:800}
        QSlider::groove:horizontal{height:6px;background:#26384b;border-radius:3px}
        QSlider::handle:horizontal{background:#c7ff72;width:14px;margin:-5px 0;border-radius:7px}
        QComboBox,QSpinBox{background:#172638;border:1px solid #30445b;border-radius:6px;padding:6px}
        """)
        root=QVBoxLayout(); root.setContentsMargins(16,12,16,12); root.setSpacing(9)
        head=QHBoxLayout(); brand=QLabel("GtaUmerla"); brand.setObjectName("brand"); head.addWidget(brand)
        sub=QLabel(f"VISUAL ENHANCEMENT STUDIO · {APP_VERSION}"); sub.setObjectName("muted"); head.addWidget(sub); head.addStretch()
        self.gpu_label=QLabel(self.gpu_text()); self.gpu_label.setObjectName("muted"); head.addWidget(self.gpu_label); root.addLayout(head)
        bar=self.panel(); b=QHBoxLayout(bar); b.addWidget(QLabel("PS5 / HDMI capture")); b.addWidget(QLabel("Device"))
        self.device=QSpinBox(); self.device.setRange(0,20); b.addWidget(self.device)
        connect=QPushButton("Connect"); connect.setObjectName("primary"); connect.clicked.connect(self.connect_capture); b.addWidget(connect)
        stop=QPushButton("Disconnect"); stop.clicked.connect(self.disconnect_capture); b.addWidget(stop)
        self.status=QLabel("DISCONNECTED"); self.status.setObjectName("muted"); b.addStretch(); b.addWidget(self.status); root.addWidget(bar)
        body=QHBoxLayout(); root.addLayout(body,1)
        left=QVBoxLayout(); body.addLayout(left,3)
        self.preview=QLabel("GTAUMERLA · HDMI PREVIEW\n\nПодключите карту захвата и нажмите Connect")
        self.preview.setAlignment(Qt.AlignCenter); self.preview.setMinimumSize(600,340)
        self.preview.setStyleSheet("background:#050910;border:1px solid #27394e;border-radius:10px;color:#8192a7;font-size:15pt")
        left.addWidget(self.preview,1)
        actions=QHBoxLayout()
        for label,mode in [("Original","Original"),("Processed","Processed"),("A/B Split","A/B")]:
            btn=QPushButton(label); btn.clicked.connect(lambda _,m=mode:self.set_mode(m)); actions.addWidget(btn)
        full=QPushButton("Fullscreen · F11"); full.clicked.connect(self.open_fullscreen); actions.addWidget(full)
        self.latency=QPushButton("Low Input Lag: OFF"); self.latency.clicked.connect(self.toggle_latency); actions.addWidget(self.latency)
        left.addLayout(actions)
        prof=self.panel(); pl=QVBoxLayout(prof); title=QLabel("VISUAL PROFILES"); title.setObjectName("section"); pl.addWidget(title)
        prow=QHBoxLayout(); self.profile=QComboBox(); self.profile.addItems(list(PROFILES)+list(self.custom)); self.profile.currentTextChanged.connect(self.apply_profile); prow.addWidget(self.profile,1)
        save=QPushButton("Save preset"); save.clicked.connect(self.save_preset); prow.addWidget(save)
        exp=QPushButton("Export"); exp.clicked.connect(self.export_preset); prow.addWidget(exp)
        imp=QPushButton("Import"); imp.clicked.connect(self.import_preset); prow.addWidget(imp); pl.addLayout(prow); left.addWidget(prof)
        right=self.panel(); body.addWidget(right,2); rl=QVBoxLayout(right)
        title=QLabel("SHADER LAB"); title.setObjectName("section"); rl.addWidget(title)
        self.lut=QComboBox(); self.lut.addItems(["Natural","Vice City","Cinematic","Night Drive"]); self.lut.currentTextChanged.connect(self.push); rl.addWidget(self.lut)
        auto=QPushButton("NVIDIA Auto Tune · Beta"); auto.clicked.connect(self.auto_tune); rl.addWidget(auto)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); content=QWidget(); sl=QVBoxLayout(content)
        self.rows["grade"]=SliderRow("grade","Color grade",0,100,35); sl.addWidget(self.rows["grade"]); self.rows["grade"].changed.connect(self.push)
        for key,label,lo,hi in SLIDERS:
            row=SliderRow(key,label,lo,hi,PROFILES["Natural"].get(key,0)); self.rows[key]=row; sl.addWidget(row); row.changed.connect(self.push)
        sl.addStretch(); scroll.setWidget(content); rl.addWidget(scroll,1)
        perf=self.panel(); pv=QVBoxLayout(perf); pt=QLabel("LIVE PERFORMANCE · APP METRICS"); pt.setObjectName("section"); pv.addWidget(pt)
        grid=QGridLayout(); self.metric_labels={}
        for i,(key,label) in enumerate([("fps","Capture FPS"),("frame_ms","Processing"),("gpu","GPU load"),("temp","GPU temp"),("vram","VRAM"),("cpu","CPU"),("ram","App RAM"),("over","Over-budget frames")]):
            grid.addWidget(QLabel(label),i//4*2,i%4); val=QLabel("--"); val.setStyleSheet("color:#c7ff72;font-weight:700;font-size:12pt"); grid.addWidget(val,i//4*2+1,i%4); self.metric_labels[key]=val
        pv.addLayout(grid); root.addWidget(perf)
        ls=self.panel(); ll=QHBoxLayout(ls); ll.addWidget(QLabel("LOSSLESS SCALING · BETA HANDOFF"))
        self.ls_fg=QComboBox(); self.ls_fg.addItems(["Off","LSFG 2×","LSFG 3×","LSFG 4×"]); ll.addWidget(self.ls_fg)
        self.ls_scale=QComboBox(); self.ls_scale.addItems(["Off","LS1","FSR","NIS"]); ll.addWidget(self.ls_scale)
        pick=QPushButton("Select LS .exe"); pick.clicked.connect(self.pick_ls); ll.addWidget(pick)
        launch=QPushButton("Launch LS"); launch.clicked.connect(self.launch_ls); ll.addWidget(launch)
        apply=QPushButton("Save LS profile"); apply.clicked.connect(self.save_ls); ll.addWidget(apply); root.addWidget(ls)
        foot=QHBoxLayout(); foot.addWidget(QLabel("PUBLIC BETA · NVIDIA only · AMD not supported yet")); foot.addStretch()
        bench=QPushButton("Export anonymous stats"); bench.clicked.connect(self.export_benchmark); foot.addWidget(bench)
        support=QPushButton("Bug report / GPU support"); support.clicked.connect(lambda:__import__("webbrowser").open(TELEGRAM)); foot.addWidget(support)
        root.addLayout(foot)
        note=QLabel("Screen-space effects cannot create true game lights, geometry or depth-aware shadows. FPS is GtaUmerla processing rate, not PS5 game FPS or LSFG output FPS. For lowest play latency, use capture-card HDMI passthrough to your TV."); note.setObjectName("muted"); note.setWordWrap(True); root.addWidget(note)
        host=QWidget(); host.setLayout(root); self.setCentralWidget(host)
    def gpu_text(self):
        if not self.gpu:return "NVIDIA GPU not detected · AMD unsupported in beta"
        return f"{self.gpu['name']} · {self.gpu['vram_mb']/1024:.1f} GB · {gpu_tier(self.gpu).upper()}"
    def auto_tune(self):
        if not self.gpu:
            QMessageBox.information(self,"NVIDIA Auto Tune","NVIDIA GPU was not detected. AMD is not supported in this beta.")
            return
        v=int(self.gpu.get("vram_mb",0))
        tier=gpu_tier(self.gpu)
        values={
            "entry":{"bloom":12,"glow":10,"shadow":20,"sharpen":28,"fog":0,"grain":0,"vignette":5},
            "balanced":{"bloom":25,"glow":22,"shadow":25,"sharpen":38,"fog":5,"grain":0,"vignette":8},
            "high":{"bloom":38,"glow":35,"shadow":32,"sharpen":48,"fog":10,"grain":3,"vignette":12},
            "ultra":{"bloom":48,"glow":45,"shadow":38,"sharpen":55,"fog":15,"grain":5,"vignette":15}
        }[tier]
        for key,value in values.items():
            self.rows[key].slider.setValue(value)
        QMessageBox.information(self,"NVIDIA Auto Tune",f"Applied conservative {tier.upper()} visual settings for {self.gpu.get('name','NVIDIA GPU')} ({v/1024:.1f} GB VRAM). Effects still run on CPU in this beta; this is not a CUDA acceleration switch or an FPS guarantee.")
        self.push()
    def options(self):
        d={k:r.get() for k,r in self.rows.items()}; d["lut"]=self.lut.currentText(); return d
    def push(self):
        if self.worker and self.worker.isRunning(): self.worker.configure(self.options(),self.mode,self.low_latency)
    def set_mode(self,m): self.mode=m; self.push()
    def connect_capture(self):
        self.disconnect_capture(); self.worker=CaptureWorker(self.device.value(),self.low_latency)
        self.worker.configure(self.options(),self.mode,self.low_latency)
        self.worker.frame.connect(self.show_frame); self.worker.status.connect(self.set_status); self.worker.metrics.connect(self.update_metrics); self.worker.start()
        self.status.setText("CONNECTING…")
    def disconnect_capture(self):
        if self.worker: self.worker.stop(); self.worker=None
        self.status.setText("DISCONNECTED")
    def set_status(self,s,ok):
        self.status.setText(("● CONNECTED · " if ok else "● DISCONNECTED · ")+s)
        if not ok and "Не удалось" in s: QMessageBox.warning(self,"Capture error",s)
    def show_frame(self,q):
        pix=QPixmap.fromImage(q).scaled(self.preview.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation)
        self.preview.setPixmap(pix)
        if self.fullscreen and self.fullscreen.isVisible(): self.fullscreen.show_frame(pix)
    def update_metrics(self,m):
        self.last_metrics=m
        for k,v in m.items():
            if k in self.metric_labels:self.metric_labels[k].setText(str(v))
    def apply_profile(self,name):
        data=PROFILES.get(name,self.custom.get(name))
        if not data:return
        self.lut.setCurrentText(data.get("lut","Natural"))
        for k,r in self.rows.items():
            if k in data:r.slider.setValue(int(data[k]))
        self.push()
    def profile_data(self):
        return {"lut":self.lut.currentText(),**{k:r.get() for k,r in self.rows.items()}}
    def save_preset(self):
        name,ok=QInputDialog.getText(self,"Save preset","Preset name:")
        if ok and name.strip():
            self.custom[name.strip()]=self.profile_data(); write_json(PRESETS_FILE,self.custom)
            if self.profile.findText(name.strip())<0:self.profile.addItem(name.strip())
            self.profile.setCurrentText(name.strip())
    def export_preset(self):
        path,_=QFileDialog.getSaveFileName(self,"Export community preset","GtaUmerla.gtupreset","GtaUmerla preset (*.gtupreset)")
        if path: write_json(Path(path),{"schema":"gtau-preset-v1","beta":True,"name":self.profile.currentText(),"data":self.profile_data()})
    def import_preset(self):
        path,_=QFileDialog.getOpenFileName(self,"Import preset","","GtaUmerla preset (*.gtupreset *.json)")
        if not path:return
        try:
            obj=read_json(Path(path),{}); data=obj["data"]
            if obj.get("schema")!="gtau-preset-v1" or data.get("lut") not in ["Natural","Vice City","Cinematic","Night Drive"]: raise ValueError("Unsupported preset format")
            for k,v in data.items():
                if k in self.rows and not -100<=int(v)<=200: raise ValueError("Invalid slider value")
            name=str(obj.get("name","Imported preset"))[:48]; self.custom[name]=data; write_json(PRESETS_FILE,self.custom)
            if self.profile.findText(name)<0:self.profile.addItem(name)
            self.profile.setCurrentText(name); self.apply_profile(name)
        except Exception as e: QMessageBox.warning(self,"Invalid preset",str(e))
    def toggle_latency(self):
        self.low_latency=not self.low_latency; self.latency.setText("Low Input Lag: ON" if self.low_latency else "Low Input Lag: OFF")
        if self.low_latency:
            self.rows["grain"].slider.setValue(0); self.rows["fog"].slider.setValue(0)
        self.push()
    def open_fullscreen(self):
        self.fullscreen=Fullscreen(self)
        if self.preview.pixmap():self.fullscreen.show_frame(self.preview.pixmap())
        self.fullscreen.showFullScreen()
    def pick_ls(self):
        path,_=QFileDialog.getOpenFileName(self,"Select Lossless Scaling","","Applications (*.exe)")
        if path:self.ls_path=path; write_json(SETTINGS_FILE,{"ls_path":path})
    def launch_ls(self):
        if not self.ls_path or not Path(self.ls_path).exists():
            QMessageBox.information(self,"Lossless Scaling","Select the installed Lossless Scaling executable first.");return
        try:subprocess.Popen([self.ls_path],close_fds=True)
        except Exception as e:QMessageBox.warning(self,"Launch failed",str(e))
    def save_ls(self):
        write_json(LS_PROFILE_FILE,{"beta":True,"frame_generation":self.ls_fg.currentText(),"scaling":self.ls_scale.currentText(),
            "note":"Saved handoff profile only. This beta does not control undocumented Lossless Scaling settings."})
        QMessageBox.information(self,"Lossless Scaling","Profile saved in GtaUmerla. Configure/apply LSFG inside Lossless Scaling; automatic external control is not integrated.")
    def export_benchmark(self):
        path,_=QFileDialog.getSaveFileName(self,"Export local anonymous benchmark","GtaUmerla_Benchmark.json","JSON (*.json)")
        if not path:return
        payload={"schema":"gtau-benchmark-v1","beta":True,"utc":datetime.now(timezone.utc).isoformat(),
            "gpu_model":self.gpu.get("name","Unknown"),"vram_mb":self.gpu.get("vram_mb"),"driver":self.gpu.get("driver","Unknown"),
            "profile":self.profile.currentText(),"metrics":self.last_metrics,
            "privacy":{"automatic_upload":False,"contains_username":False,"contains_serial":False}}
        write_json(Path(path),payload); QMessageBox.information(self,"Benchmark","Saved locally. Nothing was uploaded. Share it with support only if you choose.")
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_F11:self.open_fullscreen()
        else:super().keyPressEvent(e)
    def closeEvent(self,e):
        self.disconnect_capture()
        if self.fullscreen:self.fullscreen.close()
        e.accept()

def main():
    app=QApplication(sys.argv); app.setStyle("Fusion")
    splash=QLabel("GtaUmerla\n\nVISUAL ENHANCEMENT STUDIO\n\nPUBLIC BETA")
    splash.setWindowFlags(Qt.SplashScreen|Qt.FramelessWindowHint); splash.setAlignment(Qt.AlignCenter)
    splash.setStyleSheet("background:#090e17;color:#c7ff72;font:bold 25px 'Segoe UI';padding:55px;border:1px solid #34465c;border-radius:16px")
    splash.show(); app.processEvents(); win=MainWindow()
    from PySide6.QtCore import QTimer
    QTimer.singleShot(800,splash.close); QTimer.singleShot(800,win.show)
    sys.exit(app.exec())
if __name__=="__main__": main()
