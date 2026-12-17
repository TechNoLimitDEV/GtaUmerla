import sys, os, json, time, subprocess, shutil, threading, re, importlib, contextlib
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
from PySide6.QtGui import QImage, QPixmap, QIcon, QPainter, QLinearGradient, QColor, QPen, QBrush, QFont, QPolygon
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QSlider, QComboBox, QSpinBox, QCheckBox,
    QFileDialog, QMessageBox, QInputDialog, QFrame, QScrollArea, QProgressDialog)

APP_VERSION = "0.4.0 BETA"
APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "GtaUmerla"
APP_DIR.mkdir(parents=True, exist_ok=True)
CUDA_RUNTIME_DIR = APP_DIR / "cuda_runtime"
CUDA_STATE_FILE = APP_DIR / "cuda_setup.json"
_CUDA_DLL_HANDLES = []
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

SHADER_PRESETS = {
 "Clean HDR Lite / Чистый HDR Lite": {"lut":"Natural","grade":30,"contrast":105,"saturation":108,"exposure":1,"bloom":10,"glow":5,"shadow":14,"sharpen":28,"fog":0,"grain":0,"vignette":4},
 "Cinematic Lite / Кино Lite": {"lut":"Cinematic","grade":32,"contrast":108,"saturation":104,"exposure":-2,"bloom":12,"glow":8,"shadow":18,"sharpen":26,"fog":0,"grain":0,"vignette":12},
 "Neon Night Lite / Неоновая ночь Lite": {"lut":"Night Drive","grade":35,"contrast":108,"saturation":112,"exposure":2,"bloom":14,"glow":12,"shadow":24,"sharpen":28,"fog":0,"grain":0,"vignette":10},
 "Vice City Lite / Vice City Lite": {"lut":"Vice City","grade":38,"contrast":106,"saturation":118,"exposure":0,"bloom":12,"glow":8,"shadow":18,"sharpen":28,"fog":0,"grain":0,"vignette":8},
 "Soft Bloom Lite / Мягкое свечение Lite": {"lut":"Natural","grade":28,"contrast":103,"saturation":105,"exposure":1,"bloom":16,"glow":6,"shadow":18,"sharpen":22,"fog":0,"grain":0,"vignette":5},
 "Sharp Clarity / Чёткость": {"lut":"Natural","grade":25,"contrast":106,"saturation":102,"exposure":0,"bloom":0,"glow":0,"shadow":10,"sharpen":32,"fog":0,"grain":0,"vignette":0},
 "Performance / Производительность": {"lut":"Natural","grade":20,"contrast":103,"saturation":100,"exposure":0,"bloom":0,"glow":0,"shadow":0,"sharpen":18,"fog":0,"grain":0,"vignette":0}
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



def resource_path(relative):
    """Resolve a resource both in source runs and PyInstaller one-file builds."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def find_bundled_tesseract():
    candidates = [
        resource_path("tesseract/tesseract.exe"),
        APP_DIR / "tesseract" / "tesseract.exe",
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe")
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which("tesseract") or ""


def make_hero_art(width=320, height=420):
    """Draw the app's neon Vice City-inspired brand art without external assets."""
    pix = QPixmap(width, height)
    pix.fill(QColor("#0a1020"))
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    sky = QLinearGradient(0, 0, 0, height)
    sky.setColorAt(0.0, QColor("#11152f"))
    sky.setColorAt(0.42, QColor("#63305f"))
    sky.setColorAt(0.72, QColor("#e77b69"))
    sky.setColorAt(1.0, QColor("#101d2a"))
    p.fillRect(0, 0, width, height, sky)
    # Sunset / Закат
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffcf83"))
    p.drawEllipse(int(width*.59), int(height*.18), int(width*.30), int(width*.30))
    # Skyline / Городской силуэт
    p.setBrush(QColor("#17233a"))
    skyline = [
        (0,.54,.13,.31),(.12,.45,.12,.40),(.23,.51,.11,.34),
        (.34,.39,.13,.46),(.47,.48,.10,.37),(.57,.43,.12,.42),
        (.69,.51,.12,.34),(.81,.46,.12,.39),(.91,.55,.12,.30)
    ]
    for x,y,w,h in skyline:
        p.drawRoundedRect(int(x*width),int(y*height),int(w*width),int(h*height),4,4)
    p.setPen(QPen(QColor("#ffbd77"),1))
    for bx,by,bw,bh in skyline:
        for row in range(3):
            for col in range(2):
                xx=int((bx+.025+col*.045)*width)
                yy=int((by+.05+row*.07)*height)
                p.drawPoint(xx,yy)
    # Palm tree / Пальма
    p.setPen(QPen(QColor("#101b29"),max(4,int(width*.018)),Qt.SolidLine,Qt.RoundCap))
    p.drawLine(int(width*.15),int(height*.83),int(width*.22),int(height*.30))
    p.setPen(QPen(QColor("#122b2d"),max(3,int(width*.014)),Qt.SolidLine,Qt.RoundCap))
    cx,cy=int(width*.22),int(height*.30)
    for ex,ey in [(-.18,-.10),(-.15,-.22),(-.04,-.18),(.08,-.22),(.19,-.13),(.20,-.02),(.06,.02)]:
        p.drawLine(cx,cy,int(cx+ex*width),int(cy+ey*height))
    # Two original silhouettes / Два оригинальных силуэта
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#101522"))
    p.drawEllipse(int(width*.38),int(height*.34),int(width*.12),int(height*.12))
    p.drawEllipse(int(width*.53),int(height*.38),int(width*.11),int(height*.11))
    p.drawRoundedRect(int(width*.35),int(height*.45),int(width*.18),int(height*.25),18,18)
    p.drawRoundedRect(int(width*.51),int(height*.48),int(width*.16),int(height*.22),18,18)
    # Sports car / Спорткар
    car = QPolygon([
        QPoint(int(width*.08),int(height*.78)), QPoint(int(width*.17),int(height*.70)),
        QPoint(int(width*.34),int(height*.68)), QPoint(int(width*.45),int(height*.74)),
        QPoint(int(width*.85),int(height*.74)), QPoint(int(width*.94),int(height*.80)),
        QPoint(int(width*.92),int(height*.86)), QPoint(int(width*.10),int(height*.86))
    ])
    p.setBrush(QColor("#111827"))
    p.setPen(QPen(QColor("#c7ff72"),max(2,int(width*.008))))
    p.drawPolygon(car)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#090d17"))
    p.drawEllipse(int(width*.22),int(height*.82),int(width*.13),int(width*.13))
    p.drawEllipse(int(width*.68),int(height*.82),int(width*.13),int(width*.13))
    p.setBrush(QColor("#8ce8e8"))
    p.drawRoundedRect(int(width*.37),int(height*.72),int(width*.18),int(height*.055),5,5)
    # Wordmark / Логотип
    p.setPen(QColor("#d3ff83"))
    font=QFont("Segoe UI",max(12,int(width*.075)),QFont.Bold)
    p.setFont(font)
    p.drawText(int(width*.07),int(height*.12),"GtaUmerla")
    p.setPen(QColor("#e2d7ee"))
    p.setFont(QFont("Segoe UI",max(7,int(width*.026)),QFont.DemiBold))
    p.drawText(int(width*.08),int(height*.16),"VISUAL ENHANCEMENT STUDIO")
    p.end()
    return pix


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
    if v <= 4096: return "entry"
    return "balanced" if v <= 8192 else "high" if v <= 12288 else "ultra"


def cuda_driver_supported(gpu):
    """CUDA 12.x on Windows requires a sufficiently recent NVIDIA driver."""
    version = str((gpu or {}).get("driver", ""))
    match = re.match(r"^\s*(\d+)\.(\d+)", version)
    return bool(match and (int(match.group(1)), int(match.group(2))) >= (528, 33))


def load_cuda_runtime():
    """Load optional per-user CUDA components installed beside the app."""
    global cp, cp_gaussian_filter
    if cp is not None:
        return True
    if not CUDA_RUNTIME_DIR.exists():
        return False
    runtime_path = str(CUDA_RUNTIME_DIR)
    if runtime_path not in sys.path:
        sys.path.insert(0, runtime_path)
    if os.name == "nt" and hasattr(os, "add_dll_directory"):
        for directory in CUDA_RUNTIME_DIR.rglob("bin"):
            try:
                if any(directory.glob("*.dll")):
                    _CUDA_DLL_HANDLES.append(os.add_dll_directory(str(directory)))
            except OSError:
                continue
    try:
        importlib.invalidate_caches()
        cupy_module = importlib.import_module("cupy")
        gaussian = importlib.import_module("cupyx.scipy.ndimage").gaussian_filter
        if cupy_module.cuda.runtime.getDeviceCount() < 1:
            return False
        cp = cupy_module
        cp_gaussian_filter = gaussian
        return True
    except Exception:
        cp = None
        cp_gaussian_filter = None
        return False


def install_cuda_runtime():
    """Install CuPy and matching CUDA 12 components locally, without admin rights."""
    if os.name != "nt":
        return False, "Automatic CUDA setup is currently available in the Windows release only."
    if not getattr(sys, "frozen", False):
        return False, "Run the official Windows EXE for automatic setup, or install requirements-gpu.txt in a source environment."
    if not detect_nvidia():
        return False, "No NVIDIA GPU/driver was detected. The CPU shader backend remains available."
    try:
        from pip._internal.cli.main import main as pip_main
    except Exception as exc:
        return False, "Bundled package installer is unavailable: " + str(exc)
    CUDA_RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    log_path = APP_DIR / "cuda_install.log"
    args = [
        "install", "--disable-pip-version-check", "--no-warn-script-location",
        "--only-binary=:all:", "--upgrade", "--timeout", "20", "--retries", "2",
        "--target", str(CUDA_RUNTIME_DIR), "cupy-cuda12x[ctk]>=13.3,<14"
    ]
    try:
        with log_path.open("w", encoding="utf-8") as log:
            with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                result = pip_main(args)
        if result != 0:
            details = log_path.read_text(encoding="utf-8", errors="replace")[-2400:]
            return False, "CUDA components could not be installed. CPU shaders are still available.\n\n" + details
        if not load_cuda_runtime():
            details = log_path.read_text(encoding="utf-8", errors="replace")[-1600:]
            return False, "CUDA components were downloaded, but the runtime could not initialize. Check the NVIDIA driver.\n\n" + details
        write_json(CUDA_STATE_FILE, {"status":"ready","package":"cupy-cuda12x[ctk]","cuda_family":"12.x"})
        return True, "CUDA 12 runtime is ready. It was installed only in your GtaUmerla user folder."
    except Exception as exc:
        return False, "CUDA setup failed safely. CPU shaders remain available.\n\n" + str(exc)


def ensure_cuda_setup(parent=None, force=False):
    """First-run installer; it never changes the system-wide CUDA installation."""
    if os.name != "nt":
        return False
    gpus = detect_nvidia()
    if not gpus:
        if force:
            QMessageBox.information(parent, "CUDA / CUDA", "CUDA acceleration requires an NVIDIA GPU. The lightweight shaders work through the CPU fallback on other GPUs.")
        return False
    if load_cuda_runtime():
        return True
    state = read_json(CUDA_STATE_FILE, {})
    if state.get("status") == "skipped" and not force:
        return False
    if not cuda_driver_supported(gpus[0]):
        QMessageBox.information(
            parent, "CUDA driver / Драйвер CUDA",
            "Your NVIDIA driver is too old for CUDA 12. Update the NVIDIA driver first (Windows driver 528.33 or newer), then use the CUDA setup button.\n\n"
            "Драйвер NVIDIA слишком старый для CUDA 12. Обновите драйвер (Windows 528.33 или новее), затем повторите настройку CUDA."
        )
        return False
    answer = QMessageBox.question(
        parent, "CUDA first-run setup / Первичная настройка CUDA",
        "NVIDIA GPU detected. GtaUmerla can download matching CUDA 12 runtime components into your user profile. This is a large download and requires internet access, but no administrator rights or system-wide CUDA Toolkit installation. If skipped, lightweight shaders still work through CPU fallback.\n\n"
        "Обнаружена NVIDIA. GtaUmerla может скачать компоненты CUDA 12 в папку пользователя. Это объёмная загрузка, нужен интернет, но права администратора и системная установка CUDA Toolkit не требуются. Если пропустить, лёгкие шейдеры продолжат работать через CPU.",
        QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes
    )
    if answer != QMessageBox.Yes:
        if not force:
            write_json(CUDA_STATE_FILE, {"status":"skipped"})
        return False
    progress = QProgressDialog(
        "Downloading and configuring CUDA 12 / Загрузка и настройка CUDA 12…",
        "", 0, 0, parent
    )
    progress.setWindowTitle("GtaUmerla CUDA setup / Настройка CUDA")
    progress.setCancelButton(None)
    progress.setWindowModality(Qt.ApplicationModal)
    progress.setMinimumDuration(0)
    progress.show()
    QApplication.processEvents()
    ok, message = install_cuda_runtime()
    progress.close()
    if ok:
        QMessageBox.information(parent, "CUDA ready / CUDA готова", message)
        return True
    write_json(CUDA_STATE_FILE, {"status":"failed","message":message[:500]})
    QMessageBox.warning(
        parent, "CUDA setup / Настройка CUDA",
        message + "\n\nThe application will continue safely without CUDA. Retry with the CUDA setup button.\n"
        "Приложение продолжит работу без CUDA. Повторить настройку можно кнопкой CUDA."
    )
    return False


class NvidiaPerformanceEngine:
    """Optional CUDA image backend with a safe CPU fallback."""
    def __init__(self):
        load_cuda_runtime()
        self.cupy_enabled = False
        self.opencv_cuda_enabled = False
        self.last_used_cuda = False
        self._filters = {}
        self._frames_since_memory_check = 0
        try:
            if cp is not None and cp.cuda.runtime.getDeviceCount() > 0 and self._has_memory_headroom():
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

    def _has_memory_headroom(self):
        try:
            free_bytes, total_bytes = cp.cuda.runtime.memGetInfo()
            minimum = max(512 * 1024 * 1024, int(total_bytes * 0.20))
            return free_bytes >= minimum
        except Exception:
            return False

    def _disable_cupy(self):
        self.cupy_enabled = False
        self.cuda_available = self.opencv_cuda_enabled
        self.backend_name = "OpenCV CUDA / CUDA OpenCV" if self.opencv_cuda_enabled else "CPU safe fallback / Безопасная обработка CPU"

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
            self._frames_since_memory_check += 1
            if self._frames_since_memory_check >= 60:
                self._frames_since_memory_check = 0
                try:
                    cp.get_default_memory_pool().free_all_blocks()
                except Exception:
                    pass
                if not self._has_memory_headroom():
                    self._disable_cupy()
            if self.cupy_enabled:
                try:
                    result = effects_cupy(frame, opts)
                    self.last_used_cuda = True
                    return result
                except Exception:
                    self._disable_cupy()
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
        overlay = bloom_overlay(frame)
        x += cp.asarray(overlay, dtype=cp.float32) / 255.0 * (bloom*.32+glow*.42)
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
        self.tesseract_path=tesseract_path or find_bundled_tesseract()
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
                data_dir=Path(exe).parent / "tessdata"
                config=f'--oem 3 --psm 6 --tessdata-dir "{data_dir}"' if data_dir.is_dir() else "--oem 3 --psm 6"
                raw=pytesseract.image_to_string(gray,lang=self.language,config=config,timeout=2)
                self.text.emit(summarize_hud_text(raw))
                self.status.emit("OCR active / OCR активен · visible text scan every ~1.5 sec / анализ видимого текста каждые ~1,5 сек")
                self._last_message=""
            except Exception as exc:
                message="OCR error / Ошибка OCR: "+str(exc)[:120]
                if message!=self._last_message:
                    self.status.emit(message)
                    self._last_message=message

def bloom_overlay(image):
    """Build a soft highlight halo at <=640px working size to cap temporary memory."""
    h, w = image.shape[:2]
    scale = min(1.0, 640.0 / max(w, h, 1))
    sw, sh = max(1, int(w * scale)), max(1, int(h * scale))
    small = cv2.resize(image, (sw, sh), interpolation=cv2.INTER_AREA) if (sw, sh) != (w, h) else image
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    bright = cv2.threshold(gray, 195, 255, cv2.THRESH_BINARY)[1]
    blur = cv2.GaussianBlur(small, (0, 0), 2.2)
    mask = cv2.GaussianBlur(bright, (0, 0), 2.0).astype(np.float32)[..., None] / 255.0
    halo = np.clip(blur.astype(np.float32) * mask, 0, 255).astype(np.uint8)
    return cv2.resize(halo, (w, h), interpolation=cv2.INTER_LINEAR) if (sw, sh) != (w, h) else halo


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
        halo = bloom_overlay(out)
        out = np.clip(out.astype(np.float32)+halo.astype(np.float32)*(bloom*.32+glow*.42),0,255).astype(np.uint8)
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
            if original.shape[1] > 1920 or original.shape[0] > 1080:
                scale = min(1920.0 / original.shape[1], 1080.0 / original.shape[0])
                original = cv2.resize(original, (int(original.shape[1] * scale), int(original.shape[0] * scale)), interpolation=cv2.INTER_AREA)
            h, w = original.shape[:2]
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
        super().__init__(); self.setWindowTitle(f"GtaUmerla {APP_VERSION} · Neon Visual Studio / Студия улучшения изображения")
        self.resize(1580,980)
        self.worker=None
        self.hud_worker=None
        self.low_latency=False
        self.mode="Processed"
        self.gpus=detect_nvidia()
        self.gpu=self.gpus[0] if self.gpus else {}
        settings=read_json(SETTINGS_FILE,{})
        self.ls_path=settings.get("ls_path","")
        self.tesseract_path=settings.get("tesseract_path","") or find_bundled_tesseract()
        self.custom=read_json(PRESETS_FILE,{})
        self.rows={}
        self.fullscreen=None
        self.last_metrics={}
        self.setWindowIcon(QIcon(make_hero_art(256,256)))
        self.build_ui(); self.apply_shader("Clean HDR Lite / Чистый HDR Lite")
    def panel(self):
        p=QFrame(); p.setObjectName("panel"); return p
    def build_ui(self):
        self.setMinimumSize(1180,740)
        self.setStyleSheet("""
        QMainWindow,QWidget{background:#080d16;color:#edf4fb;font-family:'Segoe UI';font-size:10pt}
        QLabel#brand{color:#d4ff86;font-size:24pt;font-weight:900}
        QLabel#section{color:#d0ff7c;font-size:11pt;font-weight:800}
        QLabel#muted{color:#94a6bb}
        QLabel#metricValue{color:#d5ff83;font-size:14pt;font-weight:800}
        QFrame#panel{background:#111c2b;border:1px solid #27394d;border-radius:14px}
        QFrame#header{background:#0b1421;border:0;border-bottom:1px solid #26374a}
        QPushButton{background:#1c2c40;border:1px solid #314860;border-radius:8px;padding:9px 12px;font-weight:650}
        QPushButton:hover{background:#2b425b;border-color:#8dbb63}
        QPushButton#primary{background:#caff78;color:#10190d;border:0;font-weight:900}
        QPushButton#primary:hover{background:#ddff9c}
        QPushButton#nav{background:transparent;border:0;color:#aab9c9;padding:9px 12px}
        QPushButton#nav:hover{background:#1a293b;color:#d6ff8a}
        QPushButton#preset{background:#18263a;border:1px solid #34485c;padding:12px 9px;font-weight:750}
        QPushButton#preset:hover{background:#253a50;border-color:#caff78}
        QComboBox,QSpinBox{background:#172638;border:1px solid #30465e;border-radius:7px;padding:7px;color:#eef4fb}
        QCheckBox{spacing:8px;color:#dbe6f2;font-weight:650}
        QCheckBox::indicator{width:17px;height:17px}
        QCheckBox::indicator:unchecked{background:#172638;border:1px solid #52677d;border-radius:4px}
        QCheckBox::indicator:checked{background:#caff78;border:1px solid #caff78;border-radius:4px}
        QSlider::groove:horizontal{height:6px;background:#26384b;border-radius:3px}
        QSlider::handle:horizontal{background:#caff78;width:15px;margin:-5px 0;border-radius:7px}
        QScrollArea{border:0;background:transparent}
        """)
        host=QWidget()
        root=QVBoxLayout(host); root.setContentsMargins(0,0,0,0); root.setSpacing(0)

        # Header / Шапка
        header=QFrame(); header.setObjectName("header"); header.setFixedHeight(76)
        hh=QHBoxLayout(header); hh.setContentsMargins(18,8,18,8); hh.setSpacing(12)
        logo=QLabel(); logo.setPixmap(make_hero_art(54,54)); logo.setFixedSize(54,54)
        hh.addWidget(logo)
        brandbox=QVBoxLayout(); brandbox.setSpacing(0)
        brand=QLabel("GtaUmerla"); brand.setObjectName("brand"); brandbox.addWidget(brand)
        subtitle=QLabel(f"NEON VISUAL STUDIO  ·  {APP_VERSION}  ·  ПУБЛИЧНАЯ БЕТА")
        subtitle.setObjectName("muted"); brandbox.addWidget(subtitle)
        hh.addLayout(brandbox); hh.addSpacing(18)
        self.nav_targets={}
        self.nav_buttons=[]
        for title,key in [
            ("OVERVIEW / ОБЗОР","preview"),
            ("SHADERS / ШЕЙДЕРЫ","shaders"),
            ("SMART HUD","hud"),
            ("PERFORMANCE / GPU","performance"),
            ("PROFILES / ПРОФИЛИ","profiles")
        ]:
            btn=QPushButton(title); btn.setObjectName("nav"); btn.setCursor(Qt.PointingHandCursor)
            self.nav_buttons.append((btn,key)); hh.addWidget(btn)
        hh.addStretch()
        beta=QLabel("BETA 0.4.0"); beta.setStyleSheet("background:#293b2b;color:#d4ff86;border:1px solid #617b45;border-radius:9px;padding:7px 10px;font-weight:900")
        hh.addWidget(beta)
        root.addWidget(header)

        # Main body / Основная область
        body=QHBoxLayout(); body.setContentsMargins(14,14,14,12); body.setSpacing(14)
        root.addLayout(body,1)

        # Brand sidebar / Боковая панель
        sidebar=QFrame(); sidebar.setObjectName("panel"); sidebar.setFixedWidth(254)
        side=QVBoxLayout(sidebar); side.setContentsMargins(12,12,12,12); side.setSpacing(11)
        art=QLabel(); art.setPixmap(make_hero_art(230,310)); art.setScaledContents(True); art.setFixedHeight(310)
        art.setStyleSheet("border:1px solid #4d4965;border-radius:11px")
        side.addWidget(art)
        side.addWidget(QLabel("YOUR VICE CITY SETUP / ТВОЯ СТУДИЯ"))
        gpu_card=QFrame(); gpu_card.setStyleSheet("background:#0c1522;border:1px solid #2b4055;border-radius:10px")
        gc=QVBoxLayout(gpu_card); gc.setContentsMargins(10,10,10,10); gc.setSpacing(7)
        gtitle=QLabel("GPU STATUS / ВИДЕОКАРТА"); gtitle.setObjectName("section"); gc.addWidget(gtitle)
        self.gpu_label=QLabel(self.gpu_text()); self.gpu_label.setWordWrap(True); self.gpu_label.setObjectName("muted"); gc.addWidget(self.gpu_label)
        self.cuda_status_label=QLabel("CUDA READY / CUDA ГОТОВА" if load_cuda_runtime() else ("NVIDIA CUDA OPTIONAL / CUDA ОПЦИОНАЛЬНА" if self.gpu else "CPU FALLBACK / РЕЗЕРВНЫЙ CPU")); self.cuda_status_label.setWordWrap(True); self.cuda_status_label.setStyleSheet("color:#caff78;font-weight:700"); gc.addWidget(self.cuda_status_label)
        self.hud_side_status=QLabel("OCR: bundled / встроен" if self.tesseract_path else "OCR: checking / проверка…")
        self.hud_side_status.setObjectName("muted"); gc.addWidget(self.hud_side_status)
        side.addWidget(gpu_card)
        connect_title=QLabel("CAPTURE INPUT / ВХОД ЗАХВАТА"); connect_title.setObjectName("section"); side.addWidget(connect_title)
        devrow=QHBoxLayout(); devrow.addWidget(QLabel("HDMI device / Устройство")); self.device=QSpinBox(); self.device.setRange(0,20); devrow.addWidget(self.device); side.addLayout(devrow)
        connect=QPushButton("CONNECT HDMI / ПОДКЛЮЧИТЬ"); connect.setObjectName("primary"); connect.clicked.connect(self.connect_capture); side.addWidget(connect)
        stop=QPushButton("DISCONNECT / ОТКЛЮЧИТЬ"); stop.clicked.connect(self.disconnect_capture); side.addWidget(stop)
        self.status=QLabel("● DISCONNECTED / НЕ ПОДКЛЮЧЕНО"); self.status.setWordWrap(True); self.status.setObjectName("muted"); side.addWidget(self.status)
        side.addStretch()
        disclaimer=QLabel("PS5 capture preview · 1080p60 max input / предпросмотр захвата · вход до 1080p60")
        disclaimer.setObjectName("muted"); disclaimer.setWordWrap(True); side.addWidget(disclaimer)
        body.addWidget(sidebar)

        # Scrollable dashboard / Прокручиваемая панель
        self.scroll=QScrollArea(); self.scroll.setWidgetResizable(True); self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content=QWidget(); page=QVBoxLayout(content); page.setContentsMargins(0,0,4,0); page.setSpacing(13)

        # Preview + Smart HUD / Предпросмотр + HUD
        top=QHBoxLayout(); top.setSpacing(13)
        self.preview_card=self.panel(); pv=QVBoxLayout(self.preview_card); pv.setContentsMargins(13,12,13,13); pv.setSpacing(10)
        pvhead=QHBoxLayout()
        preview_title=QLabel("LIVE HDMI PREVIEW / ПРЕДПРОСМОТР HDMI"); preview_title.setObjectName("section"); pvhead.addWidget(preview_title)
        live=QLabel("● LIVE  ·  1920 × 1080  ·  60 FPS"); live.setStyleSheet("color:#caff78;font-weight:800;background:#172b25;border:1px solid #3f6443;border-radius:8px;padding:6px 9px"); pvhead.addStretch(); pvhead.addWidget(live); pv.addLayout(pvhead)
        self.preview=QLabel("GTAUMERLA  /  HDMI PREVIEW\n\nConnect your PS5 capture card / Подключите карту захвата PS5")
        self.preview.setAlignment(Qt.AlignCenter); self.preview.setMinimumSize(680,370)
        self.preview.setStyleSheet("background:#050912;border:1px solid #30445b;border-radius:11px;color:#8da0b5;font-size:15pt;font-weight:700")
        self.hud_overlay=QLabel("SMART HUD / ИГРОВОЙ HUD · WAITING FOR SIGNAL / ОЖИДАНИЕ СИГНАЛА",self.preview)
        self.hud_overlay.setGeometry(16,16,390,88); self.hud_overlay.setWordWrap(True)
        self.hud_overlay.setStyleSheet("background:rgba(5,12,21,220);color:#d5ff83;border:1px solid #8aa95d;border-radius:9px;padding:9px;font-size:9pt;font-weight:700")
        self.hud_overlay.raise_(); pv.addWidget(self.preview,1)
        actions=QHBoxLayout()
        for label,mode in [("ORIGINAL / ОРИГИНАЛ","Original"),("ENHANCED / УЛУЧШЕНО","Processed"),("A/B COMPARE / СРАВНЕНИЕ","A/B")]:
            btn=QPushButton(label); btn.clicked.connect(lambda _,m=mode:self.set_mode(m)); actions.addWidget(btn)
        full=QPushButton("FULLSCREEN / ПОЛНЫЙ ЭКРАН  F11"); full.clicked.connect(self.open_fullscreen); actions.addWidget(full)
        self.latency=QPushButton("LOW INPUT LAG / НИЖЕ ЗАДЕРЖКА: OFF"); self.latency.clicked.connect(self.toggle_latency); actions.addWidget(self.latency)
        pv.addLayout(actions)
        top.addWidget(self.preview_card,3)

        # Smart HUD / Умный помощник
        rightcol=QVBoxLayout(); rightcol.setSpacing(13)
        self.hud_card=self.panel(); hc=QVBoxLayout(self.hud_card); hc.setContentsMargins(13,12,13,12); hc.setSpacing(9)
        htitle=QLabel("SMART HUD / УМНЫЙ ПОМОЩНИК"); htitle.setObjectName("section"); hc.addWidget(htitle)
        hdesc=QLabel("Reads visible mission text from the capture feed. It does not control the game.\nЧитает видимый текст заданий с карты захвата. Не управляет игрой.")
        hdesc.setObjectName("muted"); hdesc.setWordWrap(True); hc.addWidget(hdesc)
        self.hud_enabled=QCheckBox("Enable Smart HUD / Включить Smart HUD"); self.hud_enabled.setChecked(True); self.hud_enabled.toggled.connect(self.toggle_hud); hc.addWidget(self.hud_enabled)
        hrow=QHBoxLayout(); hrow.addWidget(QLabel("OCR language / Язык"))
        self.ocr_lang=QComboBox(); self.ocr_lang.addItem("English / Английский","eng"); self.ocr_lang.addItem("Русский / Russian","rus"); self.ocr_lang.addItem("EN + RU / Английский + русский","eng+rus"); hrow.addWidget(self.ocr_lang,1); hc.addLayout(hrow)
        self.hud_text_label=QLabel("Waiting for readable on-screen text / Ожидание распознаваемого текста")
        self.hud_text_label.setWordWrap(True); self.hud_text_label.setMinimumHeight(92)
        self.hud_text_label.setStyleSheet("background:#0a1420;border:1px solid #2b4055;border-radius:9px;padding:10px;color:#e3edfa")
        hc.addWidget(self.hud_text_label)
        self.hud_status=QLabel("Tesseract OCR bundled / Tesseract OCR уже встроен" if self.tesseract_path else "OCR runtime not found / OCR не найден")
        self.hud_status.setObjectName("muted"); self.hud_status.setWordWrap(True); hc.addWidget(self.hud_status)
        choose_ocr=QPushButton("MANUAL OCR PATH / ВЫБРАТЬ OCR ВРУЧНУЮ"); choose_ocr.clicked.connect(self.select_tesseract); hc.addWidget(choose_ocr)
        rightcol.addWidget(self.hud_card,2)

        # GPU engine / Движок GPU
        self.gpu_card=self.panel(); ge=QVBoxLayout(self.gpu_card); ge.setContentsMargins(13,12,13,12); ge.setSpacing(8)
        gtitle=QLabel("NVIDIA PERFORMANCE ENGINE / ДВИЖОК GPU"); gtitle.setObjectName("section"); ge.addWidget(gtitle)
        self.auto_optimize=QCheckBox("AUTO QUALITY / АДАПТИВНОЕ КАЧЕСТВО"); self.auto_optimize.setChecked(True); self.auto_optimize.toggled.connect(self.push); ge.addWidget(self.auto_optimize)
        ge.addWidget(QLabel("CUDA is optional; CPU fallback protects stability.\nCUDA опциональна; CPU fallback сохраняет стабильность."))
        grow=QHBoxLayout()
        auto=QPushButton("AUTO TUNE / АВТОНАСТРОЙКА"); auto.clicked.connect(self.auto_tune); grow.addWidget(auto)
        cuda_button=QPushButton("SET UP CUDA / НАСТРОИТЬ CUDA"); cuda_button.clicked.connect(self.setup_cuda); grow.addWidget(cuda_button)
        ge.addLayout(grow)
        rightcol.addWidget(self.gpu_card,1)
        top.addLayout(rightcol,2)
        page.addLayout(top)

        # Shader Lab / Лаборатория шейдеров
        self.shader_card=self.panel(); sh=QVBoxLayout(self.shader_card); sh.setContentsMargins(13,12,13,13); sh.setSpacing(10)
        shhead=QHBoxLayout(); st=QLabel("SHADER LAB / ЛАБОРАТОРИЯ ШЕЙДЕРОВ"); st.setObjectName("section"); shhead.addWidget(st); shhead.addStretch()
        self.shader=QComboBox(); self.shader.addItems(list(SHADER_PRESETS)+["Custom / Пользовательский"]); self.shader.setMinimumWidth(250); self.shader.currentTextChanged.connect(self.apply_shader); shhead.addWidget(self.shader)
        self.lut=QComboBox(); self.lut.addItems(["Natural","Vice City","Cinematic","Night Drive"]); self.lut.currentTextChanged.connect(self.push); self.lut.currentTextChanged.connect(self.mark_shader_custom); self.lut.setMaximumWidth(170); shhead.addWidget(self.lut)
        sh.addLayout(shhead)
        presetrow=QGridLayout(); presetrow.setSpacing(8)
        preset_names=list(SHADER_PRESETS)
        preset_labels=["CLEAN HDR LITE\nЧИСТЫЙ HDR","CINEMATIC LITE\nКИНО","NEON NIGHT\nНЕОН","VICE CITY\nВАЙС-СИТИ","SOFT BLOOM\nМЯГКОЕ СВЕЧЕНИЕ","SHARP CLARITY\nЧЁТКОСТЬ","PERFORMANCE\nFPS"]
        for i,name in enumerate(preset_names):
            btn=QPushButton(preset_labels[i] if i<len(preset_labels) else name); btn.setObjectName("preset"); btn.setMinimumHeight(62)
            btn.clicked.connect(lambda _,n=name:self.apply_shader(n))
            presetrow.addWidget(btn,i//4,i%4)
        sh.addLayout(presetrow)
        shnote=QLabel("Lightweight screen-space effects · no game files changed · presets are designed to limit GPU load.\nЛёгкие экранные эффекты · файлы игры не меняются · пресеты ограничивают нагрузку на GPU.")
        shnote.setObjectName("muted"); shnote.setWordWrap(True); sh.addWidget(shnote)
        page.addWidget(self.shader_card)

        # Performance dashboard / Мониторинг
        self.performance_card=self.panel(); perf=QVBoxLayout(self.performance_card); perf.setContentsMargins(13,12,13,13); perf.setSpacing(9)
        pt=QLabel("LIVE PERFORMANCE / МОНИТОРИНГ В РЕАЛЬНОМ ВРЕМЕНИ"); pt.setObjectName("section"); perf.addWidget(pt)
        grid=QGridLayout(); grid.setHorizontalSpacing(12); grid.setVerticalSpacing(8); self.metric_labels={}
        metric_items=[
            ("fps","CAPTURE FPS / FPS ЗАХВАТА"),("frame_ms","AVG FRAME / СРЕДНЕЕ ВРЕМЯ"),("p95","P95 FRAME / 95-Й ПЕРЦЕНТИЛЬ"),("backend","PROCESSING / ОБРАБОТКА"),
            ("gpu","GPU LOAD / ЗАГРУЗКА"),("temp","GPU TEMP / ТЕМПЕРАТУРА"),("vram","VRAM / ВИДЕОПАМЯТЬ"),("cuda","CUDA USE / CUDA"),
            ("quality","AUTO QUALITY / АВТОКАЧЕСТВО"),("cpu","CPU / ПРОЦЕССОР"),("ram","APP RAM / ПАМЯТЬ"),("over","OVER-BUDGET / ПРЕВЫШЕНИЕ")
        ]
        for i,(key,label) in enumerate(metric_items):
            cell=QFrame(); cell.setStyleSheet("background:#0b1522;border:1px solid #263a50;border-radius:9px")
            cl=QVBoxLayout(cell); cl.setContentsMargins(10,8,10,8); cl.setSpacing(3)
            name=QLabel(label); name.setObjectName("muted"); cl.addWidget(name)
            val=QLabel("--"); val.setObjectName("metricValue"); val.setWordWrap(True); cl.addWidget(val)
            grid.addWidget(cell,i//4,i%4); self.metric_labels[key]=val
        perf.addLayout(grid); page.addWidget(self.performance_card)

        # Image controls / Настройки изображения
        self.controls_card=self.panel(); ctrl=QVBoxLayout(self.controls_card); ctrl.setContentsMargins(13,12,13,13); ctrl.setSpacing(8)
        ct=QLabel("IMAGE TUNING / НАСТРОЙКА ИЗОБРАЖЕНИЯ"); ct.setObjectName("section"); ctrl.addWidget(ct)
        self.rows={}
        slider_grid=QGridLayout(); slider_grid.setHorizontalSpacing(20); slider_grid.setVerticalSpacing(7)
        visible_keys={"grade","contrast","saturation","sharpen"}
        for key,label,lo,hi,default in [("grade","COLOR GRADE / ЦВЕТОКОРРЕКЦИЯ",0,100,35)]+[(k,l,lo,hi,PROFILES["Natural"].get(k,0)) for k,l,lo,hi in SLIDERS]:
            row=SliderRow(key,label,lo,hi,default); self.rows[key]=row; row.changed.connect(self.push); row.changed.connect(self.mark_shader_custom)
            if key in visible_keys:
                idx=list(sorted(visible_keys)).index(key)
                slider_grid.addWidget(row,idx//2,idx%2)
        ctrl.addLayout(slider_grid)
        self.advanced_panel=QWidget(); advanced=QGridLayout(self.advanced_panel); advanced.setContentsMargins(0,0,0,0); advanced.setHorizontalSpacing(20)
        advanced_keys=[k for k,_,_,_ in SLIDERS if k not in visible_keys]
        for i,key in enumerate(advanced_keys):
            advanced.addWidget(self.rows[key],i//2,i%2)
        self.advanced_panel.setVisible(False); ctrl.addWidget(self.advanced_panel)
        self.advanced_toggle=QPushButton("ADVANCED EFFECTS + / ДОПОЛНИТЕЛЬНЫЕ ЭФФЕКТЫ +")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.toggled.connect(lambda v:(self.advanced_panel.setVisible(v),self.advanced_toggle.setText("ADVANCED EFFECTS − / ДОПОЛНИТЕЛЬНЫЕ ЭФФЕКТЫ −" if v else "ADVANCED EFFECTS + / ДОПОЛНИТЕЛЬНЫЕ ЭФФЕКТЫ +")))
        ctrl.addWidget(self.advanced_toggle)
        page.addWidget(self.controls_card)

        # Profiles and Lossless Scaling / Профили и Lossless Scaling
        self.profiles_card=self.panel(); prof=QVBoxLayout(self.profiles_card); prof.setContentsMargins(13,12,13,13); prof.setSpacing(8)
        proft=QLabel("PROFILES / ПОЛЬЗОВАТЕЛЬСКИЕ ПРОФИЛИ"); proft.setObjectName("section"); prof.addWidget(proft)
        prow=QHBoxLayout(); self.profile=QComboBox(); self.profile.addItems(list(PROFILES)+list(self.custom)); self.profile.currentTextChanged.connect(self.apply_profile); prow.addWidget(self.profile,1)
        save=QPushButton("SAVE PRESET / СОХРАНИТЬ"); save.clicked.connect(self.save_preset); prow.addWidget(save)
        exp=QPushButton("EXPORT / ЭКСПОРТ"); exp.clicked.connect(self.export_preset); prow.addWidget(exp)
        imp=QPushButton("IMPORT / ИМПОРТ"); imp.clicked.connect(self.import_preset); prow.addWidget(imp); prof.addLayout(prow)
        page.addWidget(self.profiles_card)

        self.ls_card=self.panel(); ls=QVBoxLayout(self.ls_card); ls.setContentsMargins(13,12,13,13); ls.setSpacing(8)
        lst=QLabel("LOSSLESS SCALING / УПРАВЛЕНИЕ LS · BETA / БЕТА"); lst.setObjectName("section"); ls.addWidget(lst)
        ll=QHBoxLayout(); self.ls_fg=QComboBox(); self.ls_fg.addItems(["Off / Выкл.","LSFG 2×","LSFG 3×","LSFG 4×"]); ll.addWidget(self.ls_fg)
        self.ls_scale=QComboBox(); self.ls_scale.addItems(["Off / Выкл.","LS1","FSR","NIS"]); ll.addWidget(self.ls_scale)
        pick=QPushButton("SELECT LS EXE / ВЫБРАТЬ LS EXE"); pick.clicked.connect(self.pick_ls); ll.addWidget(pick)
        launch=QPushButton("LAUNCH LS / ЗАПУСТИТЬ LS"); launch.clicked.connect(self.launch_ls); ll.addWidget(launch)
        apply=QPushButton("SAVE LS PROFILE / СОХРАНИТЬ ПРОФИЛЬ"); apply.clicked.connect(self.save_ls); ll.addWidget(apply)
        ls.addLayout(ll)
        lsnote=QLabel("GtaUmerla stores your preferred LS profile; LSFG is still processed by the Lossless Scaling app.\nGtaUmerla сохраняет предпочтения LS; генерация кадров LSFG выполняется самим приложением Lossless Scaling.")
        lsnote.setObjectName("muted"); lsnote.setWordWrap(True); ls.addWidget(lsnote)
        page.addWidget(self.ls_card)

        # Footer / Подвал
        footer=QHBoxLayout()
        beta_note=QLabel("PUBLIC BETA / ПУБЛИЧНАЯ БЕТА · NVIDIA CUDA optional / CUDA опциональна · CPU fallback on all GPUs / CPU fallback на любых GPU")
        beta_note.setObjectName("muted"); footer.addWidget(beta_note,1)
        bench=QPushButton("EXPORT BENCHMARK / ЭКСПОРТ СТАТИСТИКИ"); bench.clicked.connect(self.export_benchmark); footer.addWidget(bench)
        support=QPushButton("REPORT BUG / СООБЩИТЬ ОБ ОШИБКЕ"); support.clicked.connect(lambda:__import__("webbrowser").open(TELEGRAM)); footer.addWidget(support)
        page.addLayout(footer)
        note=QLabel("Screen-space effects cannot create real game geometry, dynamic lights or depth-aware shadows. App FPS is processing rate, not PS5 or LSFG FPS. For minimum input lag, connect HDMI passthrough directly to your TV.\nЭкранные эффекты не создают настоящую геометрию, динамическое освещение или тени с учётом глубины. FPS приложения — скорость обработки, а не FPS PS5 или LSFG. Для минимальной задержки подключите HDMI passthrough напрямую к телевизору.")
        note.setObjectName("muted"); note.setWordWrap(True); page.addWidget(note)
        page.addStretch()
        self.scroll.setWidget(content); body.addWidget(self.scroll,1)

        self.nav_targets={
            "preview":self.preview_card,"shaders":self.shader_card,"hud":self.hud_card,
            "performance":self.performance_card,"profiles":self.profiles_card
        }
        for btn,key in self.nav_buttons:
            btn.clicked.connect(lambda _,k=key:self.scroll.ensureWidgetVisible(self.nav_targets[k],10,12))
        self.setCentralWidget(host)

    def gpu_text(self):
        if not self.gpu:return "NVIDIA CUDA optional · CPU shaders available / CUDA опциональна · CPU-шейдеры доступны"
        return f"{self.gpu['name']} · {self.gpu['vram_mb']/1024:.1f} GB · {gpu_tier(self.gpu).upper()}"
    def mark_shader_custom(self,*_):
        if getattr(self,"_applying_shader",False) or not hasattr(self,"shader"): return
        custom="Custom / Пользовательский"
        if self.shader.currentText()!=custom:
            self.shader.blockSignals(True); self.shader.setCurrentText(custom); self.shader.blockSignals(False)
    def apply_shader(self,name):
        if name not in SHADER_PRESETS or not hasattr(self,"rows"): return
        self._applying_shader=True
        data=SHADER_PRESETS[name]
        self.lut.setCurrentText(data.get("lut","Natural"))
        for key,value in data.items():
            if key in self.rows: self.rows[key].slider.setValue(int(value))
        self._applying_shader=False
        self.push()
    def setup_cuda(self):
        ready=ensure_cuda_setup(self,force=True)
        self.gpus=detect_nvidia(); self.gpu=self.gpus[0] if self.gpus else {}
        self.gpu_label.setText(self.gpu_text())
        self.cuda_status_label.setText("CUDA READY / CUDA ГОТОВА" if ready or load_cuda_runtime() else "CPU FALLBACK / РЕЗЕРВНЫЙ CPU · CUDA НЕ АКТИВНА")
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self,"Restart capture / Перезапуск захвата","Reconnect the capture device to initialize the new CUDA backend.\nПереподключите карту захвата, чтобы активировать новый CUDA backend.")
    def auto_tune(self):
        if not self.gpu:
            self.apply_shader("Performance / Производительность")
            self.auto_optimize.setChecked(True)
            QMessageBox.information(self,"Safe shader mode / Безопасный режим","No NVIDIA CUDA device detected. Lightweight shader presets run through CPU fallback and remain available on AMD and Intel systems.\n\nNVIDIA CUDA не обнаружена. Лёгкие шейдеры работают через CPU и доступны на системах AMD и Intel.")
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
            self.hud_side_status.setText("OCR: custom path / пользовательский путь")
            settings=read_json(SETTINGS_FILE,{})
            settings["tesseract_path"]=path
            write_json(SETTINGS_FILE,settings)
            self.hud_status.setText("Tesseract selected / Tesseract выбран · reconnect / переподключите захват для перезапуска OCR")
            if self.hud_worker and self.hud_worker.isRunning():
                self.hud_worker.tesseract_path=path
    def update_hud_text(self,text):
        if hasattr(self,"hud_text_label"):
            self.hud_text_label.setText(text[:500])
        self.hud_overlay.setText(text[:500])
        self.hud_overlay.adjustSize()
        self.hud_overlay.setFixedWidth(440)
        self.hud_overlay.raise_()
        if self.fullscreen and self.fullscreen.isVisible():
            self.fullscreen.set_hud_text(text)
    def update_hud_status(self,text):
        self.hud_status.setText(text)
        if hasattr(self,"hud_side_status"):
            self.hud_side_status.setText("OCR: "+text[:110])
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
        if "cuda" in m:
            self.cuda_status_label.setText("CUDA ACTIVE / CUDA АКТИВНА" if "yes" in str(m["cuda"]).lower() or "cuda" in str(m["cuda"]).lower() else "CPU FALLBACK / РЕЗЕРВНЫЙ CPU")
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

def run_self_test():
    """Exercise the packaged GUI and bundled OCR without starting capture or CUDA downloads."""
    stage="QApplication"
    try:
        app=QApplication(["GtaUmerla","--self-test"])
        app.setStyle("Fusion")
        stage="MainWindow construction"
        window=MainWindow()
        stage="UI component validation"
        required=("preview","hud_overlay","hud_text_label","shader","metric_labels","latency","profiles_card")
        missing=[name for name in required if not hasattr(window,name)]
        if missing:
            raise RuntimeError("Missing UI components: "+", ".join(missing))
        if window.shader.count()<7 or len(window.metric_labels)<8:
            raise RuntimeError("Shader presets or performance metrics did not initialize.")
        stage="Bundled Tesseract discovery"
        exe=window.tesseract_path
        if not exe or not Path(exe).is_file():
            raise RuntimeError("Bundled Tesseract executable was not found.")
        stage="OCR language model validation"
        tessdata=Path(exe).parent/"tessdata"
        for language in ("eng","rus"):
            if not (tessdata/(language+".traineddata")).is_file():
                raise RuntimeError("Missing bundled OCR language model: "+language)
        stage="Tesseract executable self-test"
        result=subprocess.run([exe,"--list-langs"],capture_output=True,text=True,
            encoding="utf-8",errors="replace",timeout=20,check=True)
        available={line.strip() for line in result.stdout.splitlines()}
        if not {"eng","rus"}.issubset(available):
            raise RuntimeError("Bundled OCR language self-test failed. Output: "+result.stdout[-500:])
        stage="Window shutdown"
        window.close()
        return 0
    except Exception as exc:
        try:
            (APP_DIR/"self_test.log").write_text(
                f"Stage: {stage}\\nError: {type(exc).__name__}: {exc}\\n",
                encoding="utf-8")
        except Exception:
            pass
        raise


def main():
    app=QApplication(sys.argv); app.setStyle("Fusion")
    splash=QLabel("GtaUmerla  ·  0.4.0 BETA\n\nNEON VISUAL ENHANCEMENT STUDIO\nСТУДИЯ УЛУЧШЕНИЯ ИЗОБРАЖЕНИЯ\n\nPS5  ·  HDMI CAPTURE  ·  SMART HUD")
    splash.setWindowFlags(Qt.SplashScreen|Qt.FramelessWindowHint); splash.setAlignment(Qt.AlignCenter)
    splash.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #10152d,stop:0.55 #20213a,stop:1 #101d29);color:#d4ff86;font:bold 22px 'Segoe UI';padding:48px;border:2px solid #536d45;border-radius:18px")
    splash.show(); app.processEvents(); ensure_cuda_setup(); app.processEvents(); win=MainWindow()
    from PySide6.QtCore import QTimer
    QTimer.singleShot(800,splash.close); QTimer.singleShot(800,win.show)
    sys.exit(app.exec())
if __name__=="__main__":
    if "--self-test" in sys.argv:
        try:
            sys.exit(run_self_test())
        except Exception:
            sys.exit(1)
    main()
