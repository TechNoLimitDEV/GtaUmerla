import sys, os, json, time, subprocess, shutil, threading, re
from pathlib import Path
from datetime import datetime, timezone
from collections import deque

import cv2
import numpy as np
import psutil
try:
    import pytesseract
except Exception:
    pytesseract = None
try:
    import cupy as cp
    from cupyx.scipy.ndimage import gaussian_filter as cp_gaussian_filter
except Exception:
    cp = None
    cp_gaussian_filter = None
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QSlider, QComboBox, QSpinBox, QCheckBox,
    QFileDialog, QMessageBox, QInputDialog, QFrame, QScrollArea)

APP_VERSION = "0.2.0 BETA"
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
SLIDERS = [("contrast","Contrast / Контраст",50,160),("saturation","Saturation / Насыщенность",0,180),("exposure","Exposure / Экспозиция",-30,30),
 ("bloom","Bloom / Свечение",0,100),("glow","Headlight glow / Свечение фар",0,100),("shadow","Shadow lift / Осветление теней",0,100),
 ("sharpen","Sharpen / Резкость",0,100),("fog","Fog / Туман",0,100),("grain","Film grain / Зерно плёнки",0,100),("vignette","Vignette / Виньетка",0,100)]

def read_json(path, default):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except Exception: return default

def write_json(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)

def detect_nvidia():
    exe = shutil.which("nvidia-smi")
    if not exe:
        for candidate in (
            r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe",
            r"C:\Windows\System32\nvidia-smi.exe"
        ):
            if Path(candidate).exists():
                exe = candidate
                break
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


class NvidiaPerformanceEngine:
    """Optional CUDA image backend with a safe CPU fallback."""
    def __init__(self):
        self.cupy_enabled = False
        self.opencv_cuda_enabled = False
        self.last_used_cuda = False
        self._filters = {}
        try:
            if cp is not None and cp.cuda.runtime.getDeviceCount() > 0:
                self.cupy_enabled = True
        except Exception:
            self.cupy_enabled = False
        try:
            cuda = getattr(cv2, "cuda", None)
            self.opencv_cuda_enabled = bool(cuda is not None and
                hasattr(cuda, "getCudaEnabledDeviceCount") and
                hasattr(cuda, "createGaussianFilter") and
                cuda.getCudaEnabledDeviceCount() > 0)
        except Exception:
            self.opencv_cuda_enabled = False
        self.cuda_available = self.cupy_enabled or self.opencv_cuda_enabled
        self.backend_name = "CuPy CUDA / CUDA CuPy" if self.cupy_enabled else ("OpenCV CUDA / CUDA OpenCV" if self.opencv_cuda_enabled else "CPU adaptive fallback / CPU с адаптивным качеством")

    def gaussian_blur(self, image, sigma):
        if self.opencv_cuda_enabled:
            try:
                channels = 1 if image.ndim == 2 else image.shape[2]
                cv_type = cv2.CV_8UC1 if channels == 1 else cv2.CV_8UC3
                k = max(3, int(round(float(sigma)*6)) | 1)
                key = (cv_type, k, float(sigma))
                filt = self._filters.get(key)
                if filt is None:
                    filt = cv2.cuda.createGaussianFilter(cv_type, cv_type, (k,k), float(sigma))
                    self._filters[key] = filt
                gpu = cv2.cuda_GpuMat()
                gpu.upload(image)
                result = filt.apply(gpu).download()
                self.last_used_cuda = True
                return result
            except Exception:
                self.opencv_cuda_enabled = False
                self.cuda_available = self.cupy_enabled
                self.backend_name = "CPU adaptive fallback / CPU с адаптивным качеством"
        return cv2.GaussianBlur(image, (0,0), float(sigma))

    def process(self, frame, opts, rng):
        self.last_used_cuda = False
        if self.cupy_enabled:
            try:
                result = effects_cupy(frame, opts)
                self.last_used_cuda = True
                return result
            except Exception:
                self.cupy_enabled = False
                self.cuda_available = self.opencv_cuda_enabled
                self.backend_name = "OpenCV CUDA / CUDA OpenCV" if self.opencv_cuda_enabled else "CPU adaptive fallback / CPU с адаптивным качеством"
        return effects(frame, opts, rng, self)


def effects_cupy(frame, opts):
    """Full-frame CUDA path for optional CuPy source installs."""
    x = cp.asarray(frame, dtype=cp.float32) / 255.0
    h, w = x.shape[:2]
    lut = opts.get("lut", "Natural")
    amount = float(opts.get("grade",35))/100.0
    lum = .114*x[:,:,0]+.587*x[:,:,1]+.299*x[:,:,2]
    if lut == "Vice City":
        x[:,:,0] += (1-lum)*.035*amount
        x[:,:,2] += (1-lum)*.075*amount + lum*.045*amount
    elif lut == "Cinematic":
        x[:,:,0] += (1-lum)*.045*amount
        x[:,:,2] += lum*.06*amount
    elif lut == "Night Drive":
        x[:,:,0] += (1-lum)*.07*amount
        x[:,:,2] += lum*.05*amount
    x = (x-.5)*(float(opts.get("contrast",100))/100.0)+.5
    x *= float(opts.get("saturation",100))/100.0
    x *= 2.0**(float(opts.get("exposure",0))/100.0)
    bloom=float(opts.get("bloom",0))/100.0
    glow=float(opts.get("glow",0))/100.0
    if bloom or glow:
        lum=.114*x[:,:,0]+.587*x[:,:,1]+.299*x[:,:,2]
        bright=cp.maximum(lum-.76,0)
        blurred=cp_gaussian_filter(x,sigma=(10,10,0))
        mask=cp_gaussian_filter(bright,sigma=9)
        x += blurred*mask[:,:,None]*(bloom*.32+glow*.42)
    shadow=float(opts.get("shadow",0))/100.0
    if shadow:
        lum=.114*x[:,:,0]+.587*x[:,:,1]+.299*x[:,:,2]
        x += ((1-cp.clip(lum,0,1))**2*shadow*.30)[:,:,None]
    sharp=float(opts.get("sharpen",0))/100.0
    if sharp:
        blurred=cp_gaussian_filter(x,sigma=(1,1,0))
        x=x*(1+sharp*.65)-blurred*(sharp*.65)
    fog=float(opts.get("fog",0))/100.0
    if fog:
        mask=cp.linspace(.02,.25,h,dtype=cp.float32)[:,None,None]*fog
        x=x*(1-mask)+(170/255.0)*mask
    grain=float(opts.get("grain",0))/100.0
    if grain:
        x += cp.random.normal(0,grain*9/255.0,(h,w,1)).astype(cp.float32)
    vignette=float(opts.get("vignette",0))/100.0
    if vignette:
        xx=cp.linspace(-1,1,w,dtype=cp.float32)[None,:]
        yy=cp.linspace(-1,1,h,dtype=cp.float32)[:,None]
        x *= cp.clip(1-vignette*.48*(xx*xx+yy*yy),.45,1)[:,:,None]
    return cp.asnumpy(cp.clip(x*255,0,255).astype(cp.uint8))


class AdaptiveQualityController:
    """Adjust expensive effects from measured processing time, not game FPS."""
    def __init__(self):
        self.level=0
        self.overload_frames=0
        self.headroom_frames=0
    def apply(self, options):
        out=dict(options)
        if self.level>=1:
            out["grain"]=0
            out["fog"]=0
        if self.level>=2:
            out["bloom"]=int(out.get("bloom",0)*.65)
            out["glow"]=int(out.get("glow",0)*.65)
        if self.level>=3:
            out["sharpen"]=int(out.get("sharpen",0)*.6)
            out["shadow"]=int(out.get("shadow",0)*.8)
        if self.level>=4:
            out["bloom"]=out["glow"]=out["sharpen"]=out["shadow"]=0
        return out
    def observe(self, frame_ms, target_ms, enabled=True):
        if not enabled:
            self.level=0
            self.overload_frames=self.headroom_frames=0
            return self.level
        if frame_ms>target_ms*.92:
            self.overload_frames+=1
            self.headroom_frames=0
            if self.overload_frames>=max(30,int(1.5*1000/max(target_ms,1))):
                self.level=min(4,self.level+1)
                self.overload_frames=0
        elif frame_ms<target_ms*.62:
            self.headroom_frames+=1
            self.overload_frames=0
            if self.headroom_frames>=max(90,int(4*1000/max(target_ms,1))):
                self.level=max(0,self.level-1)
                self.headroom_frames=0
        else:
            self.overload_frames=self.headroom_frames=0
        return self.level


OBJECTIVE_WORDS=re.compile(
    r"(mission|objective|new task|go to|reach|follow|find|deliver|collect|escape|eliminate|search|return to|drive to|press|hold|checkpoint|задан|цель|добер|следуй|найди|достав|собер|уничтож|нажм|удерж|вернись|покинь)",
    re.IGNORECASE
)

def summarize_hud_text(raw_text):
    lines=[re.sub(r"\s+"," ",x).strip(" -_|:") for x in (raw_text or "").splitlines()]
    lines=[x for x in lines if len(x)>=3]
    unique=[]
    seen=set()
    for line in lines:
        key=line.lower()
        if key not in seen:
            unique.append(line[:110])
            seen.add(key)
    if not unique:
        return "SMART HUD · текст пока не распознан"
    objectives=[x for x in unique if OBJECTIVE_WORDS.search(x)]
    if objectives:
        return "POSSIBLE OBJECTIVE / ВОЗМОЖНАЯ ЦЕЛЬ (OCR)\n"+"\n".join("• "+x for x in objectives[:4])
    return "ON-SCREEN TEXT / ТЕКСТ НА ЭКРАНЕ (OCR)\n"+"\n".join("• "+x for x in unique[:4])


class SmartHUDWorker(QThread):
    text=Signal(str)
    status=Signal(str)
    def __init__(self,tesseract_path="",language="eng"):
        super().__init__()
        self.tesseract_path=tesseract_path
        self.language=language
        self._lock=threading.Lock()
        self._latest_frame=None
        self._stop_event=threading.Event()
        self._last_message=""
    def submit_frame(self,frame):
        with self._lock:
            self._latest_frame=frame.copy()
    def stop(self):
        self._stop_event.set()
        self.wait(4000)
    def run(self):
        if pytesseract is None:
            self.status.emit("OCR wrapper unavailable / Модуль OCR недоступен; reinstall GtaUmerla / переустановите GtaUmerla.")
            return
        while not self._stop_event.wait(1.5):
            with self._lock:
                frame=self._latest_frame
                self._latest_frame=None
            if frame is None:
                continue
            exe=self.tesseract_path or shutil.which("tesseract")
            if not exe:
                for candidate in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"):
                    if Path(candidate).exists():
                        exe=candidate
                        break
            if not exe or not Path(exe).exists():
                message="OCR not configured / OCR не настроен: install Tesseract / установите Tesseract и выберите tesseract.exe"
                if message!=self._last_message:
                    self.status.emit(message)
                    self.text.emit("SMART HUD / ИГРОВОЙ HUD · Install Tesseract OCR to read objectives / установите Tesseract OCR для чтения заданий")
                    self._last_message=message
                continue
            try:
                pytesseract.pytesseract.tesseract_cmd=str(exe)
                height,width=frame.shape[:2]
                scale=min(1.0,1280.0/max(width,1))
                if scale<1:
                    frame=cv2.resize(frame,(int(width*scale),int(height*scale)),interpolation=cv2.INTER_AREA)
                gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
                gray=cv2.threshold(gray,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)[1]
                raw=pytesseract.image_to_string(gray,lang=self.language,config="--oem 3 --psm 6",timeout=2)
                self.text.emit(summarize_hud_text(raw))
                self.status.emit("OCR active / OCR активен · visible text scan every ~1.5 sec / анализ видимого текста каждые ~1,5 сек")
                self._last_message=""
            except Exception as exc:
                message="OCR error / Ошибка OCR: "+str(exc)[:120]
                if message!=self._last_message:
                    self.status.emit(message)
                    self._last_message=message

def effects(frame, opts, rng, engine=None):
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
        blur = engine.gaussian_blur(out,10) if engine else cv2.GaussianBlur(out,(0,0),10)
        mask_blur = engine.gaussian_blur(bright,9) if engine else cv2.GaussianBlur(bright,(0,0),9)
        mask = mask_blur.astype(np.float32)[...,None]/255.0
        out = np.clip(out.astype(np.float32)+blur.astype(np.float32)*mask*(bloom*.32+glow*.42),0,255).astype(np.uint8)
    shadow = opts.get("shadow",0)/100.0
    if shadow:
        lab=cv2.cvtColor(out,cv2.COLOR_BGR2LAB); l,a,b=cv2.split(lab); x=l.astype(np.float32)/255
        l=np.clip((x+(1-x)**2*shadow*.30)*255,0,255).astype(np.uint8)
        out=cv2.cvtColor(cv2.merge([l,a,b]),cv2.COLOR_LAB2BGR)
    sharp=opts.get("sharpen",0)/100.0
    if sharp:
        blur=engine.gaussian_blur(out,1.0) if engine else cv2.GaussianBlur(out,(0,0),1.0)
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
    frame=Signal(QImage)
    status=Signal(str,bool)
    metrics=Signal(dict)
    def __init__(self,index,low_latency=False,auto_optimize=True,hud_worker=None):
        super().__init__()
        self.index=index
        self.stop_event=threading.Event()
        self.lock=threading.Lock()
        self.opts=dict(PROFILES["Natural"])
        self.mode="Processed"
        self.low_latency=low_latency
        self.auto_optimize=auto_optimize
        self.hud_worker=hud_worker
        self.rng=np.random.default_rng()
        self.proc=psutil.Process(os.getpid())
        self.engine=NvidiaPerformanceEngine()
        self.adaptive=AdaptiveQualityController()
    def configure(self,opts,mode,low_latency,auto_optimize=None):
        with self.lock:
            self.opts=dict(opts)
            self.mode=mode
            self.low_latency=low_latency
            if auto_optimize is not None:
                self.auto_optimize=auto_optimize
    def stop(self):
        self.stop_event.set()
        self.wait(4000)
    def run(self):
        cap=cv2.VideoCapture(self.index,cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release()
            self.status.emit("Cannot open capture device / Не удалось открыть карту захвата. Check device and driver / Проверьте устройство и драйвер.",False)
            return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,1920)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT,1080)
        cap.set(cv2.CAP_PROP_FPS,60)
        cap.set(cv2.CAP_PROP_BUFFERSIZE,1)
        w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        source_fps=cap.get(cv2.CAP_PROP_FPS) or 60
        target_ms=1000.0/max(source_fps,1)
        self.status.emit(f"HDMI {w}×{h} · {source_fps:.0f} FPS · {self.engine.backend_name} / режим обработки",True)
        n=0
        over=0
        cuda_frames=0
        t0=time.perf_counter()
        last_hud=0.0
        frame_times=deque(maxlen=120)
        while not self.stop_event.is_set():
            ok,original=cap.read()
            if not ok:
                time.sleep(.004)
                continue
            with self.lock:
                opts=dict(self.opts)
                mode=self.mode
                low=self.low_latency
                auto=self.auto_optimize
            if low:
                opts["grain"]=0
                opts["fog"]=0
            effective=self.adaptive.apply(opts) if auto else opts
            start=time.perf_counter()
            processed=self.engine.process(original,effective,self.rng)
            elapsed=(time.perf_counter()-start)*1000
            frame_times.append(elapsed)
            self.adaptive.observe(elapsed,target_ms,auto)
            if elapsed>target_ms:
                over+=1
            if self.engine.last_used_cuda:
                cuda_frames+=1
            if self.hud_worker and time.perf_counter()-last_hud>=1.5:
                self.hud_worker.submit_frame(original)
                last_hud=time.perf_counter()
            if mode=="Original":
                display=original
            elif mode=="A/B":
                display=processed.copy()
                cut=display.shape[1]//2
                display[:,:cut]=original[:,:cut]
                cv2.line(display,(cut,0),(cut,h-1),(190,255,80),2)
            else:
                display=processed
            rgb=cv2.cvtColor(display,cv2.COLOR_BGR2RGB)
            q=QImage(rgb.data,rgb.shape[1],rgb.shape[0],int(rgb.strides[0]),QImage.Format_RGB888).copy()
            self.frame.emit(q)
            n+=1
            now=time.perf_counter()
            if now-t0>=1:
                try:
                    cpu=f"{self.proc.cpu_percent():.0f}%"
                    ram=f"{self.proc.memory_info().rss/1024**3:.2f} GB"
                except Exception:
                    cpu=ram="N/A"
                gpu=detect_nvidia()
                g=gpu[0] if gpu else {}
                avg=float(np.mean(frame_times)) if frame_times else elapsed
                p95=float(np.percentile(frame_times,95)) if frame_times else elapsed
                cuda_state="ACTIVE / АКТИВНО" if cuda_frames else ("AVAILABLE / ДОСТУПНО" if self.engine.cuda_available else "OFF / ВЫКЛ")
                self.metrics.emit({
                    "fps":f"{n/(now-t0):.1f}",
                    "frame_ms":f"{avg:.1f} ms",
                    "p95":f"{p95:.1f} ms",
                    "over":str(over),
                    "cpu":cpu,
                    "ram":ram,
                    "gpu":f"{g.get('gpu','N/A')}%",
                    "temp":f"{g.get('temp','N/A')} °C",
                    "vram":f"{g.get('used_mb',0)/1024:.1f}/{g.get('vram_mb',0)/1024:.1f} GB" if g else "N/A",
                    "backend":self.engine.backend_name,
                    "cuda":cuda_state,
                    "quality":f"L{self.adaptive.level if auto else 0} · {'AUTO / АВТО' if auto else 'MANUAL / ВРУЧНУЮ'}"
                })
                n=0
                over=0
                cuda_frames=0
                t0=now
        cap.release()
        self.status.emit("Захват остановлен",False)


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
        super().__init__(parent)
        self.setWindowTitle("GtaUmerla Fullscreen Preview / Полноэкранный предпросмотр")
        self.label=QLabel("Waiting for HDMI signal / Ожидание HDMI-сигнала")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet("background:#000;color:#c7ff72;font-size:22px")
        self.hud_overlay=QLabel("SMART HUD · ожидание",self.label)
        self.hud_overlay.setGeometry(14,14,480,100)
        self.hud_overlay.setWordWrap(True)
        self.hud_overlay.setStyleSheet("background:rgba(5,10,16,210);color:#c7ff72;border:1px solid #78934c;border-radius:8px;padding:9px;font-size:11pt")
        self.hud_overlay.raise_()
        self.setCentralWidget(self.label)
    def show_frame(self,pix):
        self.label.setPixmap(pix.scaled(self.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.hud_overlay.raise_()
    def set_hud_text(self,text):
        self.hud_overlay.setText(text[:500])
        self.hud_overlay.adjustSize()
        self.hud_overlay.setFixedWidth(min(max(380,self.width()//3),620))
        self.hud_overlay.raise_()
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Escape,Qt.Key_F11):
            self.close()
        else:
            super().keyPressEvent(e)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle(f"GtaUmerla {APP_VERSION} · NVIDIA Visual Studio / Студия NVIDIA")
        self.resize(1360,900)
        self.worker=None
        self.hud_worker=None
        self.low_latency=False
        self.mode="Processed"
        self.gpus=detect_nvidia()
        self.gpu=self.gpus[0] if self.gpus else {}
        settings=read_json(SETTINGS_FILE,{})
        self.ls_path=settings.get("ls_path","")
        self.tesseract_path=settings.get("tesseract_path","")
        self.custom=read_json(PRESETS_FILE,{})
        self.rows={}
        self.fullscreen=None
        self.last_metrics={}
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
        sub=QLabel(f"VISUAL ENHANCEMENT STUDIO / СТУДИЯ УЛУЧШЕНИЯ ИЗОБРАЖЕНИЯ · {APP_VERSION}"); sub.setObjectName("muted"); head.addWidget(sub); head.addStretch()
        self.gpu_label=QLabel(self.gpu_text()); self.gpu_label.setObjectName("muted"); head.addWidget(self.gpu_label); root.addLayout(head)
        bar=self.panel(); b=QHBoxLayout(bar); b.addWidget(QLabel("PS5 / HDMI capture · Захват HDMI")); b.addWidget(QLabel("Device / Устройство"))
        self.device=QSpinBox(); self.device.setRange(0,20); b.addWidget(self.device)
        connect=QPushButton("Connect / Подключить"); connect.setObjectName("primary"); connect.clicked.connect(self.connect_capture); b.addWidget(connect)
        stop=QPushButton("Disconnect / Отключить"); stop.clicked.connect(self.disconnect_capture); b.addWidget(stop)
        self.status=QLabel("DISCONNECTED / НЕ ПОДКЛЮЧЕНО"); self.status.setObjectName("muted"); b.addStretch(); b.addWidget(self.status); root.addWidget(bar)
        body=QHBoxLayout(); root.addLayout(body,1)
        left=QVBoxLayout(); body.addLayout(left,3)
        self.preview=QLabel("GTAUMERLA · HDMI PREVIEW / ПРЕДПРОСМОТР HDMI\n\nConnect / Подключите карту захвата")
        self.preview.setAlignment(Qt.AlignCenter); self.preview.setMinimumSize(600,340)
        self.preview.setStyleSheet("background:#050910;border:1px solid #27394e;border-radius:10px;color:#8192a7;font-size:15pt")
        self.hud_overlay=QLabel("SMART HUD / ИГРОВОЙ HUD · подключите HDMI",self.preview)
        self.hud_overlay.setGeometry(14,14,440,88)
        self.hud_overlay.setWordWrap(True)
        self.hud_overlay.setStyleSheet("background:rgba(5,10,16,210);color:#c7ff72;border:1px solid #78934c;border-radius:8px;padding:8px;font-size:10pt")
        self.hud_overlay.raise_()
        left.addWidget(self.preview,1)
        actions=QHBoxLayout()
        for label,mode in [("Original / Оригинал","Original"),("Processed / Обработка","Processed"),("A/B Split / Сравнение","A/B")]:
            btn=QPushButton(label); btn.clicked.connect(lambda _,m=mode:self.set_mode(m)); actions.addWidget(btn)
        full=QPushButton("Fullscreen / Полный экран · F11"); full.clicked.connect(self.open_fullscreen); actions.addWidget(full)
        self.latency=QPushButton("Low Input Lag / Низкая задержка: OFF / ВЫКЛ"); self.latency.clicked.connect(self.toggle_latency); actions.addWidget(self.latency)
        self.auto_optimize=QCheckBox("Auto Optimize / Автооптимизация"); self.auto_optimize.setChecked(True); self.auto_optimize.toggled.connect(self.push); actions.addWidget(self.auto_optimize)
        self.hud_enabled=QCheckBox("Smart HUD / Игровой HUD"); self.hud_enabled.setChecked(True); self.hud_enabled.toggled.connect(self.toggle_hud); actions.addWidget(self.hud_enabled)
        left.addLayout(actions)
        hud_panel=self.panel(); hrow=QHBoxLayout(hud_panel)
        hud_title=QLabel("SMART HUD / РАСПОЗНАВАНИЕ ТЕКСТА · OCR"); hud_title.setObjectName("section"); hrow.addWidget(hud_title)
        self.ocr_lang=QComboBox(); self.ocr_lang.addItem("English / Английский","eng"); self.ocr_lang.addItem("Russian / Русский","rus"); self.ocr_lang.addItem("English + Russian / Английский + русский","eng+rus"); hrow.addWidget(self.ocr_lang)
        choose_ocr=QPushButton("Select Tesseract / Выбрать Tesseract"); choose_ocr.clicked.connect(self.select_tesseract); hrow.addWidget(choose_ocr)
        self.hud_status=QLabel("OCR optional / OCR необязателен · install Tesseract / установите Tesseract для чтения заданий"); self.hud_status.setObjectName("muted"); hrow.addWidget(self.hud_status,1)
        left.addWidget(hud_panel)
        prof=self.panel(); pl=QVBoxLayout(prof); title=QLabel("VISUAL PROFILES / ВИЗУАЛЬНЫЕ ПРОФИЛИ"); title.setObjectName("section"); pl.addWidget(title)
        prow=QHBoxLayout(); self.profile=QComboBox(); self.profile.addItems(list(PROFILES)+list(self.custom)); self.profile.currentTextChanged.connect(self.apply_profile); prow.addWidget(self.profile,1)
        save=QPushButton("Save preset / Сохранить пресет"); save.clicked.connect(self.save_preset); prow.addWidget(save)
        exp=QPushButton("Export / Экспорт"); exp.clicked.connect(self.export_preset); prow.addWidget(exp)
        imp=QPushButton("Import / Импорт"); imp.clicked.connect(self.import_preset); prow.addWidget(imp); pl.addLayout(prow); left.addWidget(prof)
        right=self.panel(); body.addWidget(right,2); rl=QVBoxLayout(right)
        title=QLabel("SHADER LAB / НАСТРОЙКА ЭФФЕКТОВ"); title.setObjectName("section"); rl.addWidget(title)
        self.lut=QComboBox(); self.lut.addItems(["Natural","Vice City","Cinematic","Night Drive"]); self.lut.currentTextChanged.connect(self.push); rl.addWidget(self.lut)
        auto=QPushButton("NVIDIA Auto Tune / Автонастройка NVIDIA · BETA / БЕТА"); auto.clicked.connect(self.auto_tune); rl.addWidget(auto)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); content=QWidget(); sl=QVBoxLayout(content)
        self.rows["grade"]=SliderRow("grade","Color grade / Цветокоррекция",0,100,35); sl.addWidget(self.rows["grade"]); self.rows["grade"].changed.connect(self.push)
        for key,label,lo,hi in SLIDERS:
            row=SliderRow(key,label,lo,hi,PROFILES["Natural"].get(key,0)); self.rows[key]=row; sl.addWidget(row); row.changed.connect(self.push)
        sl.addStretch(); scroll.setWidget(content); rl.addWidget(scroll,1)
        perf=self.panel(); pv=QVBoxLayout(perf); pt=QLabel("LIVE PERFORMANCE / ПРОИЗВОДИТЕЛЬНОСТЬ · APP METRICS / МЕТРИКИ"); pt.setObjectName("section"); pv.addWidget(pt)
        grid=QGridLayout(); self.metric_labels={}
        for i,(key,label) in enumerate([
            ("fps","Capture FPS / FPS захвата"),("frame_ms","Avg frame / Среднее время кадра"),("p95","P95 frame / 95-й перцентиль"),("backend","Backend / Режим обработки"),
            ("gpu","GPU load / Нагрузка GPU"),("temp","GPU temp / Температура GPU"),("vram","VRAM / Видеопамять"),("cuda","CUDA use / Использование CUDA"),
            ("quality","Auto quality / Автокачество"),("cpu","CPU / Процессор"),("ram","App RAM / Память приложения"),("over","Over-budget / Превышение времени")
        ]):
            grid.addWidget(QLabel(label),i//4*2,i%4)
            val=QLabel("--")
            val.setStyleSheet("color:#c7ff72;font-weight:700;font-size:11pt")
            grid.addWidget(val,i//4*2+1,i%4)
            self.metric_labels[key]=val
        pv.addLayout(grid); root.addWidget(perf)
        ls=self.panel(); ll=QHBoxLayout(ls); ll.addWidget(QLabel("LOSSLESS SCALING / УПРАВЛЕНИЕ · BETA / БЕТА"))
        self.ls_fg=QComboBox(); self.ls_fg.addItems(["Off / Выкл.","LSFG 2×","LSFG 3×","LSFG 4×"]); ll.addWidget(self.ls_fg)
        self.ls_scale=QComboBox(); self.ls_scale.addItems(["Off / Выкл.","LS1","FSR","NIS"]); ll.addWidget(self.ls_scale)
        pick=QPushButton("Select LS .exe / Выбрать LS .exe"); pick.clicked.connect(self.pick_ls); ll.addWidget(pick)
        launch=QPushButton("Launch LS / Запустить LS"); launch.clicked.connect(self.launch_ls); ll.addWidget(launch)
        apply=QPushButton("Save LS profile / Сохранить профиль LS"); apply.clicked.connect(self.save_ls); ll.addWidget(apply); root.addWidget(ls)
        foot=QHBoxLayout(); foot.addWidget(QLabel("PUBLIC BETA / ПУБЛИЧНАЯ БЕТА · NVIDIA only / только NVIDIA · AMD not supported yet / AMD пока не поддерживается")); foot.addStretch()
        bench=QPushButton("Export anonymous stats / Экспорт обезличенной статистики"); bench.clicked.connect(self.export_benchmark); foot.addWidget(bench)
        support=QPushButton("Bug report / Сообщить об ошибке · GPU support / Поддержка видеокарт"); support.clicked.connect(lambda:__import__("webbrowser").open(TELEGRAM)); foot.addWidget(support)
        root.addLayout(foot)
        note=QLabel("Screen-space effects cannot create true game lights, geometry or depth-aware shadows / Экранные эффекты не создают настоящую геометрию, освещение или тени с учётом глубины. App FPS is processing rate, not PS5 or LSFG FPS / FPS приложения — скорость обработки, а не FPS PS5 или LSFG. For lowest latency, connect capture-card HDMI passthrough directly to your TV / Для минимальной задержки подключите HDMI passthrough карты захвата напрямую к телевизору."); note.setObjectName("muted"); note.setWordWrap(True); root.addWidget(note)
        host=QWidget(); host.setLayout(root); self.setCentralWidget(host)
    def gpu_text(self):
        if not self.gpu:return "NVIDIA GPU not detected / Видеокарта NVIDIA не обнаружена · AMD unsupported in beta / AMD пока не поддерживается"
        return f"{self.gpu['name']} · {self.gpu['vram_mb']/1024:.1f} GB · {gpu_tier(self.gpu).upper()}"
    def auto_tune(self):
        if not self.gpu:
            QMessageBox.information(self,"NVIDIA Auto Tune","NVIDIA GPU was not detected / NVIDIA не обнаружена. AMD is not supported in this beta / AMD пока не поддерживается.")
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
        self.auto_optimize.setChecked(True)
        QMessageBox.information(self,"NVIDIA Auto Tune",f"Applied conservative settings / Применены безопасные настройки {tier.upper()} для {self.gpu.get('name','NVIDIA GPU')} ({v/1024:.1f} GB VRAM). CUDA is used only when compatible / CUDA используется только при наличии совместимой среды; otherwise CPU fallback / иначе включается CPU fallback. No FPS guarantee / FPS не гарантируется.")
        self.push()
    def options(self):
        d={k:r.get() for k,r in self.rows.items()}; d["lut"]=self.lut.currentText(); return d
    def push(self):
        if self.worker and self.worker.isRunning():
            self.worker.configure(self.options(),self.mode,self.low_latency,self.auto_optimize.isChecked())
    def select_tesseract(self):
        path,_=QFileDialog.getOpenFileName(self,"Select Tesseract OCR executable / Выберите исполняемый файл Tesseract OCR","","Tesseract executable / Исполняемый файл Tesseract (*.exe)")
        if path:
            self.tesseract_path=path
            settings=read_json(SETTINGS_FILE,{})
            settings["tesseract_path"]=path
            write_json(SETTINGS_FILE,settings)
            self.hud_status.setText("Tesseract selected / Tesseract выбран · reconnect / переподключите захват для перезапуска OCR")
            if self.hud_worker and self.hud_worker.isRunning():
                self.hud_worker.tesseract_path=path
    def update_hud_text(self,text):
        self.hud_overlay.setText(text[:500])
        self.hud_overlay.adjustSize()
        self.hud_overlay.setFixedWidth(440)
        self.hud_overlay.raise_()
        if self.fullscreen and self.fullscreen.isVisible():
            self.fullscreen.set_hud_text(text)
    def update_hud_status(self,text):
        self.hud_status.setText(text)
    def toggle_hud(self,enabled):
        if not hasattr(self,"hud_status"):
            return
        if enabled:
            self.hud_overlay.setText("SMART HUD / ИГРОВОЙ HUD · OCR starts on HDMI connect / запустится при подключении HDMI")
            if self.worker and self.worker.isRunning() and (self.hud_worker is None or not self.hud_worker.isRunning()):
                self.hud_worker=SmartHUDWorker(self.tesseract_path,self.ocr_lang.currentData())
                self.hud_worker.text.connect(self.update_hud_text)
                self.hud_worker.status.connect(self.update_hud_status)
                self.hud_worker.start()
                self.worker.hud_worker=self.hud_worker
        else:
            if self.worker:
                self.worker.hud_worker=None
            if self.hud_worker:
                self.hud_worker.stop()
                self.hud_worker=None
            self.hud_overlay.setText("SMART HUD / ИГРОВОЙ HUD · OFF / ВЫКЛЮЧЕН")
    def set_mode(self,m): self.mode=m; self.push()
    def connect_capture(self):
        self.disconnect_capture()
        self.hud_worker=None
        if self.hud_enabled.isChecked():
            self.hud_worker=SmartHUDWorker(self.tesseract_path,self.ocr_lang.currentData())
            self.hud_worker.text.connect(self.update_hud_text)
            self.hud_worker.status.connect(self.update_hud_status)
            self.hud_worker.start()
        self.worker=CaptureWorker(self.device.value(),self.low_latency,self.auto_optimize.isChecked(),self.hud_worker)
        self.worker.configure(self.options(),self.mode,self.low_latency,self.auto_optimize.isChecked())
        self.worker.frame.connect(self.show_frame)
        self.worker.status.connect(self.set_status)
        self.worker.metrics.connect(self.update_metrics)
        self.worker.start()
        self.status.setText("CONNECTING / ПОДКЛЮЧЕНИЕ…")
    def disconnect_capture(self):
        if self.worker:
            self.worker.stop()
            self.worker=None
        if self.hud_worker:
            self.hud_worker.stop()
            self.hud_worker=None
        self.status.setText("DISCONNECTED / НЕ ПОДКЛЮЧЕНО")
    def set_status(self,s,ok):
        self.status.setText(("● CONNECTED / ПОДКЛЮЧЕНО · " if ok else "● DISCONNECTED / ОТКЛЮЧЕНО · ")+s)
        if not ok and "Не удалось" in s: QMessageBox.warning(self,"Capture error / Ошибка захвата",s)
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
        name,ok=QInputDialog.getText(self,"Save preset / Сохранить пресет","Preset name / Название пресета:")
        if ok and name.strip():
            self.custom[name.strip()]=self.profile_data(); write_json(PRESETS_FILE,self.custom)
            if self.profile.findText(name.strip())<0:self.profile.addItem(name.strip())
            self.profile.setCurrentText(name.strip())
    def export_preset(self):
        path,_=QFileDialog.getSaveFileName(self,"Export community preset / Экспорт пресета сообщества","GtaUmerla.gtupreset","GtaUmerla preset (*.gtupreset)")
        if path: write_json(Path(path),{"schema":"gtau-preset-v1","beta":True,"name":self.profile.currentText(),"data":self.profile_data()})
    def import_preset(self):
        path,_=QFileDialog.getOpenFileName(self,"Import preset / Импорт пресета","","GtaUmerla preset (*.gtupreset *.json)")
        if not path:return
        try:
            obj=read_json(Path(path),{}); data=obj["data"]
            if obj.get("schema")!="gtau-preset-v1" or data.get("lut") not in ["Natural","Vice City","Cinematic","Night Drive"]: raise ValueError("Unsupported preset format / Неподдерживаемый формат пресета")
            for k,v in data.items():
                if k in self.rows and not -100<=int(v)<=200: raise ValueError("Invalid slider value")
            name=str(obj.get("name","Imported preset"))[:48]; self.custom[name]=data; write_json(PRESETS_FILE,self.custom)
            if self.profile.findText(name)<0:self.profile.addItem(name)
            self.profile.setCurrentText(name); self.apply_profile(name)
        except Exception as e: QMessageBox.warning(self,"Invalid preset / Ошибка пресета",str(e))
    def toggle_latency(self):
        self.low_latency=not self.low_latency; self.latency.setText("Low Input Lag / Низкая задержка: ON / ВКЛ" if self.low_latency else "Low Input Lag / Низкая задержка: OFF / ВЫКЛ")
        if self.low_latency:
            self.rows["grain"].slider.setValue(0); self.rows["fog"].slider.setValue(0)
        self.push()
    def open_fullscreen(self):
        self.fullscreen=Fullscreen(self)
        if self.preview.pixmap():self.fullscreen.show_frame(self.preview.pixmap())
        self.fullscreen.set_hud_text(self.hud_overlay.text())
        self.fullscreen.showFullScreen()
    def pick_ls(self):
        path,_=QFileDialog.getOpenFileName(self,"Select Lossless Scaling / Выберите Lossless Scaling","","Applications (*.exe)")
        if path:
            self.ls_path=path
            settings=read_json(SETTINGS_FILE,{})
            settings["ls_path"]=path
            write_json(SETTINGS_FILE,settings)
    def launch_ls(self):
        if not self.ls_path or not Path(self.ls_path).exists():
            QMessageBox.information(self,"Lossless Scaling","Select the installed Lossless Scaling executable first / Сначала выберите установленный файл Lossless Scaling.");return
        try:subprocess.Popen([self.ls_path],close_fds=True)
        except Exception as e:QMessageBox.warning(self,"Launch failed / Не удалось запустить",str(e))
    def save_ls(self):
        write_json(LS_PROFILE_FILE,{"beta":True,"frame_generation":self.ls_fg.currentText(),"scaling":self.ls_scale.currentText(),
            "note":"Saved handoff profile only / Сохранён только профиль-подсказка. This beta does not control undocumented Lossless Scaling settings / Эта бета не управляет скрытыми настройками Lossless Scaling."})
        QMessageBox.information(self,"Lossless Scaling","Profile saved in GtaUmerla / Профиль сохранён. Configure/apply LSFG inside Lossless Scaling / Настройте и примените LSFG внутри Lossless Scaling; внешнее управление пока не интегрировано.")
    def export_benchmark(self):
        path,_=QFileDialog.getSaveFileName(self,"Export local anonymous benchmark / Экспорт локального обезличенного теста","GtaUmerla_Benchmark.json","JSON (*.json)")
        if not path:return
        payload={"schema":"gtau-benchmark-v1","beta":True,"utc":datetime.now(timezone.utc).isoformat(),
            "gpu_model":self.gpu.get("name","Unknown"),"vram_mb":self.gpu.get("vram_mb"),"driver":self.gpu.get("driver","Unknown"),
            "profile":self.profile.currentText(),"metrics":self.last_metrics,
            "privacy":{"automatic_upload":False,"contains_username":False,"contains_serial":False}}
        write_json(Path(path),payload); QMessageBox.information(self,"Benchmark","Saved locally / Сохранено локально. Nothing was uploaded / Ничего не отправлено в сеть. Передавайте файл поддержке только по своему желанию.")
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_F11:self.open_fullscreen()
        else:super().keyPressEvent(e)
    def closeEvent(self,e):
        self.disconnect_capture()
        if self.fullscreen:self.fullscreen.close()
        e.accept()

def main():
    app=QApplication(sys.argv); app.setStyle("Fusion")
    splash=QLabel("GtaUmerla\n\nVISUAL ENHANCEMENT STUDIO / СТУДИЯ УЛУЧШЕНИЯ ИЗОБРАЖЕНИЯ\n\nPUBLIC BETA / ПУБЛИЧНАЯ БЕТА")
    splash.setWindowFlags(Qt.SplashScreen|Qt.FramelessWindowHint); splash.setAlignment(Qt.AlignCenter)
    splash.setStyleSheet("background:#090e17;color:#c7ff72;font:bold 25px 'Segoe UI';padding:55px;border:1px solid #34465c;border-radius:16px")
    splash.show(); app.processEvents(); win=MainWindow()
    from PySide6.QtCore import QTimer
    QTimer.singleShot(800,splash.close); QTimer.singleShot(800,win.show)
    sys.exit(app.exec())
if __name__=="__main__": main()
