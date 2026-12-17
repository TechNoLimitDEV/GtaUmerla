import sys, os, json, time, subprocess, shutil, threading, re, importlib, contextlib
from pathlib import Path
from datetime import datetime, timezone
from collections import deque

import cv2
import usb_capture
import directshow
from launch_view import Home,select_mode
from studio_style import STUDIO_STYLE, icon, tool, section
from PySide6.QtWidgets import QStackedWidget
from miami_gpu import Renderer, LOOKS, configure_compositor
import gpu_probe
import rtx_output
from scaling import VideoScaler, RATIOS
from studio_engine import MODEL, ModelDownload, RussianTranslator, scan_hud, restore, detail_table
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
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl, QPoint, QLocale, QSize, QTimer
from PySide6.QtWidgets import QSizePolicy, QButtonGroup, QTabWidget
from PySide6.QtWidgets import (QApplication, QDialog, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QSlider, QComboBox, QSpinBox, QCheckBox,
    QFileDialog, QMessageBox, QInputDialog, QFrame, QScrollArea, QProgressDialog)

APP_VERSION = "0.8.0"
PORTABLE = getattr(sys,"frozen",False) and Path(sys.executable).with_name("portable.txt").is_file()
if PORTABLE:
    APP_DIR=Path(sys.executable).parent/"Data"
    temp_dir=APP_DIR/"Temp"
    temp_dir.mkdir(parents=True,exist_ok=True)
    os.environ.update(TEMP=str(temp_dir),TMP=str(temp_dir),TMPDIR=str(temp_dir))
    import tempfile
    tempfile.tempdir=str(temp_dir)
else:
    APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "GtaUmerla"
APP_DIR.mkdir(parents=True, exist_ok=True)
CUDA_RUNTIME_DIR = APP_DIR / "cuda_runtime_v14"
CUDA_ERROR = ""
CUDA_VALIDATED = False
CUDA_STATE_FILE = APP_DIR / "cuda_setup.json"
_CUDA_DLL_HANDLES = []
PRESETS_FILE = APP_DIR / "presets.json"
SETTINGS_FILE = APP_DIR / "settings.json"
LS_PROFILE_FILE = APP_DIR / "lossless_scaling_profile.json"
TELEGRAM = "https://t.me/Sokratsq"

RELEASES_URL = "https://github.com/TechNoLimitDEV/GtaUmerla/releases"
RELEASES_API = "https://api.github.com/repos/TechNoLimitDEV/GtaUmerla/releases?per_page=30"
BUILD_REVISION = 1


def available_update(releases, current=APP_VERSION, revision=BUILD_REVISION):
    """Accept published Windows builds, including GitHub prereleases on the beta channel."""
    from packaging.version import Version, InvalidVersion
    installed = Version(current.split()[0])
    best = (installed, revision)
    result = None
    if not isinstance(releases, list):
        raise ValueError("Invalid release list")
    for release in releases:
        if not isinstance(release, dict) or release.get("draft", True):
            continue
        tag = release.get("tag_name")
        if not isinstance(tag, str) or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?", tag):
            continue
        try:
            version = Version(tag[1:])
        except InvalidVersion:
            continue
        if "BETA" not in current and (release.get("prerelease") or version.is_prerelease):
            continue
        assets = release.get("assets")
        if not isinstance(assets, list) or not any(
            isinstance(a,dict) and a.get("name") == "GtaUmerla.exe" and a.get("state") == "uploaded"
            and a.get("browser_download_url") == f"{RELEASES_URL}/download/{tag}/GtaUmerla.exe"
            for a in assets
        ):
            continue
        marker = re.search(r"<!-- gtau-build:([0-9]{1,9}) -->", str(release.get("body","")))
        build = int(marker[1]) if marker else 1
        if (version, build) > best:
            best = version, build
            result = tag, build
    return result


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
    """Locate installed resources or the source checkout."""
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
    p.setBrush(QColor("#170f28"))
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
    return gpu_probe.detect()


def gpu_tier(gpu):
    v = int((gpu or {}).get("vram_mb", 0))
    if v <= 4096: return "entry"
    return "balanced" if v <= 8192 else "high" if v <= 12288 else "ultra"


def cuda_driver_supported(gpu):
    """CUDA 12.x on Windows requires a sufficiently recent NVIDIA driver."""
    if (gpu or {}).get("api",0) >= 12000:
        return True
    version = str((gpu or {}).get("driver", ""))
    match = re.match(r"^\s*(\d+)\.(\d+)", version)
    return bool(match and (int(match.group(1)), int(match.group(2))) >= (528, 33))


def load_cuda_runtime():
    """Load optional per-user CUDA components installed beside the app."""
    global cp, cp_gaussian_filter, CUDA_ERROR, CUDA_VALIDATED
    if CUDA_VALIDATED and cp is not None:
        return True
    if cp is None and not CUDA_RUNTIME_DIR.is_dir():
        return False
    runtime_path=str(CUDA_RUNTIME_DIR)
    if runtime_path not in sys.path:
        sys.path.append(runtime_path)
    if os.name=="nt" and not _CUDA_DLL_HANDLES:
        for directory in CUDA_RUNTIME_DIR.rglob("bin"):
            if any(directory.glob("*.dll")):
                try:
                    _CUDA_DLL_HANDLES.append(os.add_dll_directory(str(directory)))
                except OSError:
                    pass
    try:
        importlib.invalidate_caches()
        cupy_module=importlib.import_module("cupy")
        gaussian=importlib.import_module("cupyx.scipy.ndimage").gaussian_filter
        if cupy_module.cuda.runtime.getDeviceCount()<1:
            raise RuntimeError("CUDA returned zero devices")
        sample=cupy_module.ones((8,8),dtype=cupy_module.float32)
        if not np.allclose(cupy_module.asnumpy(gaussian(sample,sigma=1)),1):
            raise RuntimeError("GPU filter check failed")
        cp,cp_gaussian_filter=cupy_module,gaussian
        CUDA_VALIDATED=True
        CUDA_ERROR=""
        return True
    except Exception as exc:
        cp=cp_gaussian_filter=None
        CUDA_ERROR=f"{type(exc).__name__} · {exc}"[:360]
        return False


def install_cuda_runtime():
    """Install CuPy and matching CUDA 12 components locally, without admin rights."""
    if os.name != "nt":
        return False, "Automatic CUDA setup is currently available in the Windows release only."
    if not getattr(sys, "frozen", False):
        return False, "Run the official Windows EXE for automatic setup, or install requirements-gpu.txt in a source environment."
    try:
        from pip._internal.cli.main import main as pip_main
    except Exception as exc:
        return False, "Bundled package installer is unavailable: " + str(exc)
    CUDA_RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    log_path = APP_DIR / "cuda_install.log"
    args = [
        "install", "--disable-pip-version-check", "--no-warn-script-location",
        "--only-binary=:all:", "--upgrade", "--timeout", "20", "--retries", "2",
        "--target", str(CUDA_RUNTIME_DIR), "cupy-cuda12x[ctk]==14.3.0"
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
            return False, "CUDA runtime test failed / Ошибка проверки CUDA\n" + CUDA_ERROR + "\n\n" + details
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
            QMessageBox.information(parent, "CUDA / CUDA", "NVIDIA detection unavailable (NVML / CUDA / SMI). GPU не отвечает. Захват USB доступен на CPU. Проверьте режим дискретного GPU на ноутбуке.")
        return False
    if load_cuda_runtime():
        return True
    state = read_json(CUDA_STATE_FILE, {})
    if state.get("status") == "skipped" and not force:
        return False
    if not gpus[0].get("driver") and gpus[0].get("api",0)<12000:
        if force:
            QMessageBox.information(parent,"CUDA",local("GPU detected. CUDA 12 compatibility could not be verified.",
                "Карта обнаружена. Не удалось подтвердить поддержку CUDA 12. Проверьте версию драйвера в панели NVIDIA."))
        return False
    if not cuda_driver_supported(gpus[0]) and gpus[0].get("driver"):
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
    result=[]
    def run_setup():
        try:
            result.append(install_cuda_runtime())
        except BaseException as exc:
            result.append((False,str(exc)))
    worker=threading.Thread(target=run_setup)
    worker.start()
    while worker.is_alive():
        QApplication.processEvents()
        worker.join(.04)
    ok,message=result[0]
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
        frame = restore(frame,opts.get("neural",0))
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
    y = (.114*x[:,:,0]+.587*x[:,:,1]+.299*x[:,:,2])[:,:,None]
    x = y + (x-y)*(float(opts.get("saturation",100))/100.0)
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
        if self.level>=2:
            out["neural"]=0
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
    r"(get in|lose the|take out|meet |pick up|leave the|protect|steal|head to|потеряй|езжай|укради|защити|mission|objective|new task|go to|reach|follow|find|deliver|collect|escape|eliminate|search|return to|drive to|press|hold|checkpoint|задан|цель|добер|следуй|найди|достав|собер|уничтож|нажм|удерж|вернись|покинь)",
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


class InstalledOCR:
    """Keep non-ASCII installation and temporary paths out of Tesseract's argv."""
    class Output:
        DICT="dict"

    def __init__(self,path):
        self.path=Path(path).resolve()

    def run(self,args,payload=None,timeout=15):
        env=os.environ.copy()
        env["TESSDATA_PREFIX"]="./tessdata"
        result=subprocess.run([self.path.name,*args],executable=str(self.path),cwd=str(self.path.parent),
            env=env,input=payload,capture_output=True,timeout=timeout,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if result.returncode:
            raise RuntimeError(f"OCR exit {result.returncode} "+result.stderr.decode("utf-8","replace")[-480:])
        return result.stdout.decode("utf-8","replace")

    def image_to_data(self,image,lang,config,timeout,output_type):
        import csv
        import io
        ok,png=cv2.imencode(".png",image)
        if not ok:
            raise ValueError("OCR image encoding failed")
        text=self.run(["stdin","stdout","--tessdata-dir","./tessdata","-l",lang,
                       "--oem","3","--psm","11","-c","tessedit_create_tsv=1"],png.tobytes(),timeout)
        result={key:[] for key in ("text","conf","block_num","par_num","line_num")}
        for row in csv.DictReader(io.StringIO(text),delimiter="\t",quoting=csv.QUOTE_NONE):
            for key in result:
                result[key].append(row[key])
        return result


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
        self.translate=False
        self.area="auto"
        self.translator=None
    def submit_frame(self,frame):
        with self._lock:
            self._latest_frame=frame.copy()
    def stop(self):
        self._stop_event.set()
        self.wait()
    def run(self):
        if pytesseract is None:
            self.status.emit("OCR wrapper unavailable / Модуль OCR недоступен; reinstall GtaUmerla / переустановите GtaUmerla.")
            return
        while not self._stop_event.wait(.16):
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
                if (Path(exe).parent/"tessdata").is_dir():
                    ocr=InstalledOCR(exe)
                else:
                    pytesseract.pytesseract.tesseract_cmd=str(exe)
                    ocr=pytesseract
                lines=scan_hud(ocr,frame,self.language,"--oem 3 --psm 11",self.area)
                if self._stop_event.is_set():
                    return
                state="OCR  ·  "+self.language.upper()
                objectives=[bool(OBJECTIVE_WORDS.search(x)) for x in lines]
                if self.translate and lines:
                    try:
                        if self.translator is None:
                            self.translator=RussianTranslator(APP_DIR)
                        lines=[self.translator.translate(x) for x in lines]
                        state+="  ·  EN → RU"
                    except Exception as exc:
                        state+="  ·  "+local("Translation unavailable","Перевод недоступен")+"  "+str(exc)[:95]
                text="\n".join(("◆ " if flag else "")+line for line,flag in zip(lines[:4],objectives))
                self.text.emit(text)
                self.status.emit(state)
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
    y = cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)[:,:,None]
    f = y + (f-y)*(opts.get("saturation",100)/100.0)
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
        self.input_mode="auto"
        self.codec="auto"
        self.frame_pending=threading.Event()
        self.stop_event=threading.Event()
        self.lock=threading.Lock()
        self.opts=dict(PROFILES["Natural"])
        self.mode="Original"
        self.low_latency=low_latency
        self.auto_optimize=auto_optimize
        self.hud_worker=hud_worker
        self.rng=np.random.default_rng()
        self.proc=psutil.Process(os.getpid())
        self.engine=None
        self.scaler=VideoScaler()
        self.renderer=Renderer()
        self.scene=None
        self.video_path=None
        self.redraw=threading.Event()
        self.adaptive=AdaptiveQualityController()
    def configure(self,opts,mode,low_latency,auto_optimize=None):
        with self.lock:
            self.opts=dict(opts)
            self.mode=mode
            self.low_latency=low_latency
            if auto_optimize is not None:
                self.auto_optimize=auto_optimize
            self.redraw.set()

    def scene_frames(self):
        # Coalesce slider changes. An idle still must not consume a full GPU.
        while not self.stop_event.is_set():
            self.redraw.wait()
            if self.stop_event.is_set():
                return
            if self.frame_pending.is_set():
                self.stop_event.wait(.01)
                continue
            self.redraw.clear()
            yield self.scene, 30, "DEMO", False

    def stop(self):
        self.stop_event.set()
        self.redraw.set()
        self.wait()
    def run(self):
        try:
            self.capture()
        except Exception as exc:
            if not self.stop_event.is_set():
                self.status.emit(str(exc)[:180],False)

        finally:
            self.scaler.close()
            self.renderer.close()

    def capture(self):
        n=0
        over=0
        cuda_frames=0
        t0=time.perf_counter()
        last_hud=0.0
        frame_times=deque(maxlen=120)
        last_info=None
        def report(message):
            nonlocal last_info
            if message!=last_info:
                self.status.emit(message,True)
                last_info=message
        demo=self.scene is not None
        if demo:
            stream=self.scene_frames()
        elif self.video_path:
            stream=usb_capture.local_video(self.video_path,self.stop_event)
        else:
            stream=usb_capture.frames(self.index,self.input_mode,self.stop_event,report,codec=self.codec)
        for original,source_fps,backend,dark in stream:
            if not dark and not demo:
                report(f"{backend}  ·  {original.shape[1]} × {original.shape[0]}  ·  {source_fps:g} FPS")
            if not n and not frame_times:
                t0=time.perf_counter()
            if original.shape[1] > 1920 or original.shape[0] > 1080:
                scale = min(1920.0 / original.shape[1], 1080.0 / original.shape[0])
                original = cv2.resize(original, (int(original.shape[1] * scale), int(original.shape[0] * scale)), interpolation=cv2.INTER_AREA)
            h, w = original.shape[:2]
            with self.lock:
                opts=dict(self.opts)
                mode=self.mode
                low=self.low_latency
                auto=self.auto_optimize and not demo
            if low:
                opts["grain"]=0
                opts["fog"]=0
            target_ms=1000.0/max(opts.get("target") or source_fps,1)
            # Avoid processing frames that cannot enter the one-frame UI mailbox.
            if self.frame_pending.is_set() and not demo:
                continue
            effective=self.adaptive.apply(opts) if auto else opts
            start=time.perf_counter()
            backend_name="Original"
            if mode=="Original":
                effective["neural"]=0
                processed=original
            else:
                restored=restore(original,effective.get("neural",0))
                processed=self.renderer.process(restored,effective)
                if processed is None:
                    if self.engine is None:
                        self.engine=NvidiaPerformanceEngine()
                    processed=self.engine.process(restored,dict(effective,neural=0),self.rng)
                    backend_name=self.engine.backend_name.split(" / ")[0]
                    if self.engine.last_used_cuda:
                        cuda_frames+=1
                else:
                    backend_name=self.renderer.gpu.backend_name
            scale=opts.get("scale",0) if mode!="Original" else 0
            processed=self.scaler.process(processed,scale,opts.get("sharpness",35))
            h,w=processed.shape[:2]
            elapsed=(time.perf_counter()-start)*1000
            frame_times.append(elapsed)
            self.adaptive.observe(elapsed,target_ms,auto)
            if elapsed>target_ms:
                over+=1
            hud=self.hud_worker
            if hud and time.perf_counter()-last_hud>=.65:
                hud.submit_frame(original)
                last_hud=time.perf_counter()
            if mode=="Original":
                display=original
            elif mode=="A/B":
                if scale:
                    original=cv2.resize(original,(w,h),interpolation=cv2.INTER_LINEAR)
                display=processed.copy()
                cut=round(display.shape[1]*opts.get("split",50)/100)
                display[:,:cut]=original[:,:cut]
                cv2.line(display,(cut,0),(cut,h-1),(190,255,80),2)
            else:
                display=processed
            display=np.ascontiguousarray(display)
            q=QImage(display.data,w,h,int(display.strides[0]),QImage.Format_BGR888).copy()
            self.frame_pending.set()
            self.frame.emit(q)
            n+=1
            now=time.perf_counter()
            if demo or now-t0>=1:
                try:
                    cpu=f"{self.proc.cpu_percent()/max(1,psutil.cpu_count() or 1):.0f}%"
                    ram=f"{self.proc.memory_info().rss/1024**3:.2f} GB"
                except Exception:
                    cpu=ram="N/A"
                gpu=[] if demo else gpu_probe.telemetry()
                g=gpu[0] if gpu else {}
                avg=elapsed if demo else float(np.mean(frame_times))
                p95=float(np.percentile(frame_times,95)) if frame_times else elapsed
                cuda_state="ACTIVE / АКТИВНО" if cuda_frames else ("AVAILABLE / ДОСТУПНО" if self.engine and self.engine.cuda_available else "OFF / ВЫКЛ")
                self.metrics.emit({
                    "scale_info":f"{w} × {h}  ·  {self.scaler.backend or '1:1'}",
                    "samples":list(frame_times),
                    "budget":target_ms,
                    "neural":effective.get("neural",0),
                    "fps":"—" if demo else f"{n/(now-t0):.1f}",
                    "frame_ms":f"{avg:.1f} ms",
                    "p95":f"{p95:.1f} ms",
                    "over":str(over),
                    "cpu":cpu,
                    "ram":ram,
                    "gpu":f"{g['gpu']}%" if g.get("gpu") is not None else "—",
                    "temp":f"{g['temp']} °C" if g.get("temp") is not None else "—",
                    "vram":f"{g.get('used_mb',0)/1024:.1f}/{g.get('vram_mb',0)/1024:.1f} GB" if g.get("vram_mb") else "—",
                    "backend":backend_name,
                    "renderer_error":self.renderer.error if mode!="Original" else "",
                    "adapter":self.renderer.gpu.gpu_name if mode!="Original" and self.renderer.gpu else "",
                    "cuda":cuda_state,
                    "quality":f"L{self.adaptive.level if auto else 0} · {'AUTO / АВТО' if auto else 'MANUAL / ВРУЧНУЮ'}"
                })
                n=0
                over=0
                cuda_frames=0
                t0=now



def local(en, ru):
    return ru if QLocale().language() == QLocale.Russian else en


class FrameGraph(QWidget):
    """Rolling per-frame processing cost and target budget."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setMinimumHeight(67)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.values=[]
        self.target=16.67

    def set_data(self,values,target):
        self.values=values
        self.target=target
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(13,14,17,200))
        p.drawRoundedRect(self.rect(),10,10)
        p.setPen(QColor("#bcb5d7"))
        if not self.values:
            p.setPen(QPen(QColor("#41434e"),1,Qt.DashLine))
            p.drawLine(10,h//2,w-10,h//2)
            p.setPen(QColor("#bcb5d7"))
            p.drawText(10,20,"—  ms")
            return
        ceiling=max(1.5*self.target,max(self.values),1)
        y=lambda n: int(h-7-(h-29)*n/ceiling)
        p.drawText(10,16,f"{self.values[-1]:.1f} ms   /   {self.target:.1f} ms")
        p.setPen(QPen(QColor("#fa88b4"),1,Qt.DashLine))
        p.drawLine(8,y(self.target),w-8,y(self.target))
        p.setPen(QPen(QColor("#73f4e5"),1.6))
        p.drawPolyline(QPolygon([QPoint(8+int(i*(w-16)/max(len(self.values)-1,1)),y(v))
                                  for i,v in enumerate(self.values)]))


class Telemetry(QFrame):
    def __init__(self,parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setStyleSheet("Telemetry{background:rgba(12,8,30,214);border:1px solid #7662a1;border-radius:10px}")
        layout=QVBoxLayout(self)
        layout.setContentsMargins(7,6,7,6)
        self.line=QLabel()
        self.line.setStyleSheet("color:#f6f1ff;font:bold 12px 'Segoe UI';background:transparent")
        layout.addWidget(self.line)
        self.graph=FrameGraph()
        layout.addWidget(self.graph)
        self.setFixedSize(234,114)
        self.hide()

    def render_metrics(self,metrics,enabled):
        if not enabled or not metrics.get("samples"):
            self.hide()
            return
        self.line.setText(f"  {metrics['fps']} FPS    GPU {metrics['gpu']}    CPU {metrics['cpu']}")
        self.graph.set_data(metrics["samples"],metrics["budget"])
        self.move(max(4,self.parentWidget().width()-self.width()-12),12)
        self.show()
        self.raise_()


def paint_coast(p,w,h):
    from PySide6.QtGui import QRadialGradient, QPainterPath
    horizon=int(h*.78)
    cx,cy=int(.68*w),int(.59*h)
    r=min(int(.235*h),int(.2*w))
    sky=QLinearGradient(0,0,0,horizon)
    for pos,color in [(0,"#100c29"),(.28,"#2c1858"),(.56,"#673092"),(.84,"#db4b9c"),(1,"#ffa577")]:
        sky.setColorAt(pos,QColor(color))
    p.fillRect(0,0,w,horizon,sky)
    glow=QRadialGradient(cx,cy,r*2.4)
    glow.setColorAt(0,QColor("#effd7c48"))
    glow.setColorAt(1,QColor("#00ee5a74"))
    p.fillRect(0,0,w,horizon,glow)
    p.setPen(Qt.NoPen)
    rng=np.random.default_rng(27)
    for x,y in rng.random((140,2)):
        p.setBrush(QColor(255,238,250,int(rng.integers(50,185))))
        p.drawEllipse(int(w*x),int(.53*h*y),2,2)
    sun=QLinearGradient(0,cy-r,0,cy+r)
    sun.setColorAt(0,QColor("#fff5b0"))
    sun.setColorAt(.55,QColor("#ff9868"))
    sun.setColorAt(1,QColor("#ff388e"))
    p.setBrush(sun)
    p.drawEllipse(QPoint(cx,cy),r,r)
    for i in range(9):
        dy=int(r*(-.17+i*.125))
        dx=int((r*r-dy*dy)**.5)
        p.fillRect(cx-dx,cy+dy,dx*2,1+i//2,QColor("#d54990"))
    for layer,color in enumerate(["#793e87","#36235c","#170f38"]):
        x=0
        while x<w:
            bw=int(rng.uniform(.009,.041)*w)
            bh=int(h*(.04+rng.uniform(.02,.28)*min(1,abs(x-cx)/(.32*w)))*(1-layer*.2))
            top=horizon-bh
            p.fillRect(x,top,bw,bh,QColor(color))
            if rng.random()<.4:
                p.fillRect(x+bw//2,top-10,1,10,QColor(color))
                p.fillRect(x,top,bw,2,QColor("#ff6fb9"))
            if layer:
                for xx in range(x+3,x+bw-2,5):
                    for yy in range(top+4,horizon,7):
                        if rng.random()<.26:
                            p.fillRect(xx,yy,2,2,QColor(rng.choice(["#a184e4","#fc94c7","#52dbeb"])))
            x+=max(1,bw)
    ocean=QLinearGradient(0,horizon,0,h)
    ocean.setColorAt(0,QColor("#452868"))
    ocean.setColorAt(1,QColor("#120e32"))
    p.fillRect(0,horizon,w,h-horizon,ocean)
    for i in range(560):
        x=int(rng.random()*w)
        y=int(rng.uniform(horizon,h))
        tint=QColor("#ff916e" if abs(x-cx)<rng.uniform(.1,1.1)*r else rng.choice(["#b465ff","#62d6ff","#ff54ac"]))
        tint.setAlpha(int(rng.uniform(20,150)*(h-y)/(h-horizon)))
        p.fillRect(x,y,int(rng.uniform(3,45)),2,tint)
    for x,y,scale in [(.08,.19,.32),(.20,.5,.18),(.96,.34,.24)]:
        p.save()
        p.translate(x*w,y*h)
        p.scale(h*scale/100,h*scale/100)
        p.setBrush(QColor("#100e29"))
        tree=QPainterPath()
        tree.moveTo(0,0)
        tree.quadTo(-18,110,-4,300)
        tree.lineTo(12,300)
        tree.quadTo(-13,100,4,0)
        p.drawPath(tree)
        for angle in (-160,-130,-100,-60,-35,-5,25,58,112,145):
            p.save()
            p.rotate(angle)
            leaf=QPainterPath()
            leaf.moveTo(0,0)
            leaf.cubicTo(38,-36,82,-19,102,10)
            for i in range(9,0,-1):
                yy=-10+(i-5)**2*.84
                leaf.lineTo(i*10,yy+8)
                leaf.lineTo(i*10-2,yy)
                leaf.lineTo(i*10-6,yy+7)
            leaf.closeSubpath()
            p.drawPath(leaf)
            p.restore()
        p.restore()


def swatch(colors,size=22):
    image=QPixmap(size,size)
    image.fill(Qt.transparent)
    painter=QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    gradient=QLinearGradient(0,0,size,size)
    for i,c in enumerate(colors):
        gradient.setColorAt(i/(len(colors)-1),QColor(c))
    painter.setPen(Qt.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(0,0,size,size,size*.27,size*.27)
    painter.end()
    return image


class Monitor(QLabel):
    def paintEvent(self,event):
        if self.pixmap() and not self.pixmap().isNull():
            return super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()
        paint_coast(p,w,h)
        shade=QLinearGradient(0,0,w*.62,0)
        shade.setColorAt(0,QColor(10,8,29,215))
        shade.setColorAt(1,QColor(10,8,29,0))
        p.fillRect(self.rect(),shade)
        x=int(w*.07)
        y=int(h*.28)
        size=max(28,min(int(w*.084),int(h*.16),86))
        title=QFont("Segoe UI",12,QFont.Black,True)
        title.setPixelSize(size)
        p.setFont(title)
        p.setPen(QColor("#ea5d9b"))
        p.drawText(x+2,y+size+3,"Miami")
        p.setPen(QColor("#fff5ef"))
        p.drawText(x,y+size,"Miami")
        small=QFont("Segoe UI",10,QFont.Bold)
        small.setPixelSize(max(11,size//4))
        small.setLetterSpacing(QFont.AbsoluteSpacing,size*.13)
        p.setFont(small)
        p.setPen(QColor("#ffc7ac"))
        p.drawText(x+4,y+int(size*1.46),"STUDIO")
        p.setPen(QColor("#f6f1ff"))
        p.setFont(QFont("Segoe UI",11,QFont.Bold))
        p.drawText(x+3,h-53,self.text())
        p.setFont(QFont("Segoe UI",10))
        p.setPen(QColor("#dcd4f6"))
        p.drawText(x+3,h-29,local("Connect a capture card or select Demo",
                                   "Подключите карту захвата или выберите «Демо»"))
        p.end()


class CleanOutput(QLabel):
    """A stable window title and a bare video surface for external capture."""
    closed=Signal()

    def __init__(self):
        super().__init__(None,Qt.Window|Qt.FramelessWindowHint)
        self.setWindowTitle("GtaUmerla - Clean Output")
        self.setAccessibleName(self.windowTitle())
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background:black")
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)

    def open_image(self,pix,screen):
        if not self.isVisible():
            bounds=screen.availableGeometry()
            size=pix.size()/screen.devicePixelRatio()
            limit=bounds.size()
            if size.width()>limit.width() or size.height()>limit.height():
                size.scale(limit,Qt.KeepAspectRatio)
            if pix.size()==screen.size()*screen.devicePixelRatio():
                bounds=screen.geometry()
                size=bounds.size()
            self.resize(size)
            self.move(bounds.center()-self.rect().center())
        self.show_image(pix)
        self.show()
        self.raise_()
        self.activateWindow()

    def show_image(self,pix):
        ratio=self.devicePixelRatioF()
        size=self.size()*ratio
        if pix.size()!=size:
            pix=pix.scaled(size,Qt.KeepAspectRatio,Qt.FastTransformation)
        pix.setDevicePixelRatio(ratio)
        self.setPixmap(pix)

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.windowHandle().startSystemMove()
        else:
            super().mousePressEvent(event)

    def keyPressEvent(self,event):
        if event.key() in (Qt.Key_Escape,Qt.Key_F10):
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self,event):
        self.hide()
        self.closed.emit()
        super().closeEvent(event)


class Switch(QCheckBox):
    def __init__(self,text):
        super().__init__(text)
        self.setMinimumHeight(24)
        self.setCursor(Qt.PointingHandCursor)
    def sizeHint(self):
        return super().sizeHint()+QSize(25,4)
    def hitButton(self,pos):
        return self.rect().contains(pos)
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled(): p.setOpacity(.45)
        p.setPen(QColor("#fff1e1" if self.hasFocus() else "#e5e4f3"))
        p.drawText(self.rect().adjusted(0,0,-42,0),Qt.AlignVCenter|Qt.AlignLeft,self.text())
        x=self.width()-37
        y=self.height()//2-9
        p.setPen(QColor("#fff6ee" if self.hasFocus() else "#4a4c54"))
        p.setBrush(QColor("#ff9759" if self.isChecked() else "#383940"))
        p.drawRoundedRect(x,y,35,18,9,9)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#25190c" if self.isChecked() else "#f3f2ff"))
        p.drawEllipse(x+(19 if self.isChecked() else 3),y+3,12,12)
        p.end()


class SliderRow(QWidget):
    changed=Signal()
    def __init__(self,key,label,lo,hi,value):
        super().__init__(); self.key=key
        row=QHBoxLayout(self); row.setContentsMargins(0,1,0,1)
        row.addWidget(QLabel(label),2); self.slider=QSlider(Qt.Horizontal); self.slider.setRange(lo,hi); self.slider.setValue(value)
        self.value=QLabel(str(value)); self.value.setFixedWidth(40)
        self.value.setObjectName("number")
        self.value.setAlignment(Qt.AlignCenter)
        self.slider.setAccessibleName(label)
        self.slider.setMinimumHeight(21)
        row.addWidget(self.slider,3); row.addWidget(self.value)
        self.slider.valueChanged.connect(lambda v:(self.value.setText(str(v)),self.changed.emit()))
    def get(self): return self.slider.value()

class Fullscreen(QMainWindow):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle("GtaUmerla Fullscreen Preview / Полноэкранный предпросмотр")
        self.label=QLabel("Waiting for HDMI signal / Ожидание HDMI-сигнала")
        self.label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet("background:#000;color:#adfff7;font-size:22px")
        self.hud_overlay=QLabel("SMART HUD · ожидание",self.label)
        self.hud_overlay.setGeometry(14,14,480,100)
        self.hud_overlay.setTextFormat(Qt.PlainText)
        self.hud_overlay.setWordWrap(True)
        self.hud_overlay.setStyleSheet("background:rgba(5,10,16,210);color:#adfff7;border:1px solid #9762bc;border-radius:8px;padding:9px;font-size:11pt")
        self.hud_overlay.raise_()
        self.overlay=Telemetry(self.label)
        self.setCentralWidget(self.label)
    def show_frame(self,pix):
        self.label.setPixmap(pix.scaled(self.size(),Qt.KeepAspectRatio,Qt.FastTransformation))
        self.hud_overlay.raise_()
    def set_hud_text(self,text):
        self.hud_overlay.setText(text[:500])
        self.hud_overlay.adjustSize()
        self.hud_overlay.setFixedWidth(min(max(380,self.width()//2),820))
        self.hud_overlay.adjustSize()
        self.hud_overlay.move((self.width()-self.hud_overlay.width())//2,max(12,self.height()-self.hud_overlay.height()-55))
        self.hud_overlay.raise_()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_F8:self.parent().osd.toggle()
        elif e.key() in (Qt.Key_Escape,Qt.Key_F11):
            self.close()
        else:
            super().keyPressEvent(e)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle(f"GtaUmerla {APP_VERSION} · Miami Studio")
        self.signal_timeout = QTimer(self)
        self.signal_timeout.setSingleShot(True)
        self.signal_timeout.timeout.connect(self.reset_monitor)
        self.worker=None
        self.hud_worker=None
        self.low_latency=False
        self.mode="Original"
        self.gpus=detect_nvidia()
        self.gpu=self.gpus[0] if self.gpus else {}
        settings=read_json(SETTINGS_FILE,{})
        self.ls_path=settings.get("ls_path","")
        self.tesseract_path=settings.get("tesseract_path","") or find_bundled_tesseract()
        self.custom=read_json(PRESETS_FILE,{})
        self.rows={}
        self.fullscreen=None
        self.clean=None
        self.last_metrics={}
        self.setWindowIcon(QIcon(make_hero_art(256,256)))
        self.build_ui(); self.apply_shader("Clean HDR Lite / Чистый HDR Lite")
    def panel(self):
        p=QFrame(); p.setObjectName("panel"); return p
    def build_ui(self):
        self.setMinimumSize(980, 600)
        self.resize(self.screen().availableGeometry().size().boundedTo(QSize(1440, 900)) * .93)
        self.setStyleSheet(STUDIO_STYLE)
        host = QWidget()
        host.setObjectName("studio")
        self.pages=QStackedWidget()
        self.setCentralWidget(self.pages)
        self.pages.addWidget(host)
        root = QVBoxLayout(host)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(9)

        def label(layout, text, style="muted", wrap=False):
            widget = QLabel(text)
            widget.setObjectName(style)
            widget.setWordWrap(wrap)
            layout.addWidget(widget)
            return widget

        def action(layout, text, callback, primary=False):
            button = QPushButton(text)
            button.setCursor(Qt.PointingHandCursor)
            if primary:
                button.setObjectName("primary")
            button.clicked.connect(callback)
            layout.addWidget(button)
            return button

        header = QHBoxLayout()
        root.addLayout(header)
        logo = QLabel()
        logo.setPixmap(icon("logo","#ff9759").pixmap(32,32))
        header.addWidget(logo)
        self.home_button=action(header,"Miami",self.show_home)
        self.home_button.setToolTip(local("Home","Главная"))
        self.edition=label(header, APP_VERSION, "edition")
        header.addSpacing(8)
        self.device=QComboBox()
        self.device.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.device.setMinimumWidth(170)
        self.device.setMaximumWidth(420)
        self.device.setAccessibleName(local("Video input","Источник видео"))
        self.device.currentTextChanged.connect(self.device.setToolTip)
        header.addWidget(self.device,1)
        self.rescan=action(header,local("Refresh","Обновить"),self.refresh_devices)
        tool(self.rescan,"refresh")
        self.connect_button = action(header, local("Connect","Подключить"), self.connect_capture, True)
        self.stop_button = action(header, local("Disconnect","Отключить"), self.disconnect_capture)
        self.stop_button.setEnabled(False)
        tool(self.stop_button,"stop")
        header.addStretch()
        self.file_button=action(header,local("Open video","Открыть видео"),self.open_video)
        self.file_button.setIcon(icon("folder"))
        self.demo_button=action(header,local("Demo","Демо"),self.toggle_demo)
        self.demo_button.setCheckable(True)
        self.demo_button.setToolTip(local("Test effects without HDMI","Проверить эффекты без HDMI"))
        self.snap=action(header,local("Screenshot","Снимок"),self.save_frame)
        self.snap.setEnabled(False)
        tool(self.snap,"snap")
        tool(action(header,local("Settings","Настройки"),self.settings_dialog),"settings")
        self.last_image=None

        body = QHBoxLayout()
        body.setSpacing(10)
        root.addLayout(body, 1)
        left = QVBoxLayout()
        left.setSpacing(9)
        body.addLayout(left, 1)
        self.preview_card = self.panel()
        left.addWidget(self.preview_card, 1)
        pv = QVBoxLayout(self.preview_card)
        pv.setContentsMargins(7,7,7,7)
        pv.setSpacing(7)
        heading = QHBoxLayout()

        self.status = label(heading, "●  OFFLINE","signal")
        self.clean_button=action(heading,"LS  F10",self.open_clean)
        self.clean_button.setToolTip(local("Clean Lossless Scaling window","Чистое окно для Lossless Scaling"))
        self.clean_button.setEnabled(False)
        self.input_mode=QComboBox()
        self.input_mode.setAccessibleName(local("Input format","Формат захвата"))
        self.input_mode.addItem(local("Auto · 1080/720","Авто · 1080/720"),"auto")
        self.input_mode.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.input_mode.setMinimumWidth(148)
        self.input_mode.view().setMinimumWidth(265)
        for fmt in ("1080p60","1080p30","720p60","720p30"):
            self.input_mode.addItem(fmt,fmt)
        self.input_mode.addItem(local("Driver default","Как у карты"),"driver")
        self.input_mode.currentTextChanged.connect(self.input_mode.setToolTip)
        heading.addWidget(self.input_mode)
        self.codec=QComboBox()
        self.codec.addItem(local("Auto","Авто"),"auto")
        self.codec.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.codec.setMinimumWidth(104)
        self.codec.view().setMinimumWidth(205)
        self.codec.currentTextChanged.connect(self.codec.setToolTip)
        for name,key in (("DirectShow","native"),("DS · MJPEG","native-MJPG"),
                         ("DS · YUY2","native-YUY2"),("DS · NV12","native-NV12"),
                         ("FFmpeg","ffmpeg"),("MJPEG","MJPG"),("YUY2","YUY2"),("NV12","NV12")):
            self.codec.addItem(name,key)
        self.codec.setToolTip(local("Auto starts with native DirectShow","Авто начинает с прямого захвата DirectShow"))
        heading.addWidget(self.codec)
        heading.addStretch()
        self.latency = action(heading, local("Low latency","Малая задержка"), self.toggle_latency)
        self.latency.setCheckable(True)
        self.latency.setToolTip(local("Temporarily disable grain and fog","Временно отключить зерно и туман"))
        tool(action(heading, local("Fullscreen F11","Экран F11"), self.open_fullscreen),"expand")
        self.source_info=QLabel()
        self.source_info.setObjectName("muted")
        self.source_info.setWordWrap(True)
        self.source_info.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.source_info.setTextFormat(Qt.PlainText)
        self.standby = local("Waiting for HDMI","Ожидание HDMI")
        self.preview = Monitor(self.standby)
        self.preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background:#090a0c")
        pv.addWidget(self.preview,1)
        self.overlay=Telemetry(self.preview)
        self.hud_overlay = QLabel(self.preview)
        self.hud_overlay.setTextFormat(Qt.PlainText)
        self.hud_overlay.setWordWrap(True)
        self.hud_overlay.setStyleSheet("background:rgba(6,13,24,215);color:#adffef;padding:9px;border-radius:8px")
        self.hud_overlay.move(12,12)
        self.hud_overlay.hide()
        modes = QHBoxLayout()
        pv.insertLayout(0,heading)
        pv.addLayout(modes)
        self.mode_group = QButtonGroup(self)
        for title, mode in [(local("Original","Оригинал"),"Original"),
                            (local("Enhanced","С обработкой"),"Processed"),
                            (local("Compare A/B","Сравнить A/B"),"A/B")]:
            button = action(modes, title, lambda _, m=mode:self.set_mode(m))
            button.setObjectName("segment")
            self.mode_group.addButton(button)
            button.setCheckable(True)
            button.setChecked(mode == self.mode)

        self.split=SliderRow("split",local("Split A/B","Граница A/B"),5,95,50)
        self.split.changed.connect(self.push)
        self.split.hide()
        pv.addWidget(self.split)

        deck=QHBoxLayout()
        deck.setSpacing(8)
        left.addLayout(deck)
        signal_card=self.panel()
        deck.addWidget(signal_card,4)
        signal_box=QVBoxLayout(signal_card)
        signal_box.setContentsMargins(12,10,12,10)
        label(signal_box,local("Video input","Видеовход"),"section")
        signal_box.addWidget(self.source_info,1)
        metrics_card=self.panel()
        deck.addWidget(metrics_card,4)
        summary=QGridLayout(metrics_card)
        summary.setContentsMargins(12,9,12,9)
        summary.setVerticalSpacing(4)
        self.graph_card=self.panel()
        deck.addWidget(self.graph_card,4)
        timeline=QVBoxLayout(self.graph_card)
        timeline.setContentsMargins(10,8,10,8)
        label(timeline,local("Frame time","Время кадра"),"section")
        self.strip_graph=FrameGraph()
        timeline.addWidget(self.strip_graph)
        self.tabs = QTabWidget()
        self.tabs.setFixedWidth(350)
        self.tabs.tabBar().setExpanding(True)
        self.tabs.tabBar().setDrawBase(False)
        body.addWidget(self.tabs)

        def tab(title):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            content = QWidget()
            layout = QVBoxLayout(content)
            layout.setContentsMargins(0,10,0,0)
            layout.setSpacing(12)
            layout.setAlignment(Qt.AlignTop)
            scroll.setWidget(content)
            self.tabs.addTab(scroll,title)
            return layout

        card = section
        effects = tab(local("Quality","Качество"))
        ls_page = tab(local("Frames","Кадры"))
        color = tab(local("Color","Цвет"))
        hud = tab("HUD")
        stats = tab("GPU")

        profiles = tab(local("Profiles","Профили"))
        fx=card(effects,local("Video effects","Видеоэффекты"),"spark")
        self.renderer=QComboBox()
        self.renderer.setAccessibleName(local("Renderer","Рендерер"))
        self.renderer.addItem(local("Auto  ·  WebGPU first","Авто  ·  приоритет WebGPU"),"auto")
        self.renderer.addItem("WebGPU  ·  Direct3D 12","d3d12")
        self.renderer.addItem(local("Classic  ·  CUDA / CPU","Обычный  ·  CUDA / CPU"),"classic")
        fx.addWidget(self.renderer)
        self.look=QComboBox()
        self.look.setAccessibleName(local("WebGPU effect","Эффект WebGPU"))
        for name in LOOKS:
            self.look.addItem(local("No extra effect","Без эффекта") if name=="Neutral" else name,name)
        fx.addWidget(self.look)
        self.quick_looks={}
        quick=QHBoxLayout()
        fx.addLayout(quick)
        for name,colors in [("Sunset",("#ffd585","#ff5c91","#73297a")),
                            ("Neon Rain",("#23ffe0","#5155c7","#ff41ad")),
                            ("Noir",("#fff","#999","#171629"))]:
            button=action(quick,name,lambda _,n=name:self.choose_look(n))
            button.setIcon(QIcon(swatch(colors,16)))
            button.setCheckable(True)
            button.setProperty("preset",True)
            self.quick_looks[name]=button
        self.mix=SliderRow("mix",local("Intensity","Сила эффекта"),0,100,70)
        self.mix.changed.connect(self.push)
        self.mix.setEnabled(False)
        fx.addWidget(self.mix)
        self.render_state=label(fx,local("Original · effects off","Оригинал · эффекты выключены"),wrap=True)
        self.look.currentIndexChanged.connect(self.change_look)
        self.renderer.currentIndexChanged.connect(self.change_renderer)
        sr=card(effects,local("Super resolution","Масштабирование"))
        line=QHBoxLayout()
        sr.addLayout(line)
        self.nis=Switch("NVIDIA Image Scaling")
        line.addWidget(self.nis)
        self.scale_mode=QComboBox()
        for title,factor in zip((local("Performance","Скорость"),local("Balanced","Баланс"),local("Quality","Качество")),RATIOS[1:]):
            self.scale_mode.addItem(f"{title}   ·   ×{factor:g}")
        self.scale_mode.setCurrentIndex(1)
        sr.addWidget(self.scale_mode)
        self.sharpness=SliderRow("sharpness",local("Sharpness","Резкость"),0,100,35)
        sr.addWidget(self.sharpness)
        self.output_info=label(sr,local("Output  ·  Original","Выход  ·  Оригинал"))
        self.nis.toggled.connect(self.change_scale)
        self.scale_mode.currentIndexChanged.connect(self.change_scale)
        self.sharpness.changed.connect(self.push)
        self.sharpness.setEnabled(False)
        neural = card(effects,local("Neural detail","Нейрообработка"))
        self.rows["neural"]=SliderRow("neural",local("Denoise + detail","Шум и детали"),0,100,55)
        self.rows["neural"].changed.connect(self.push)
        neural.addWidget(self.rows["neural"])
        self.ai_state=label(neural,local("Paused","На паузе"))
        self.ai_state.setToolTip(local("Auto quality can suspend the filter at L2","При нагрузке L2 автоматика отключает фильтр"))
        sh = card(effects,local("Shader presets","Пресеты шейдеров"))
        self.shader = QComboBox()
        self.shader.addItems(list(SHADER_PRESETS)+["Custom / Пользовательский"])
        self.shader.currentTextChanged.connect(self.apply_shader)
        sh.addWidget(self.shader)
        grid = QGridLayout()
        sh.addLayout(grid)
        self.preset_buttons = {}
        palettes=[("#f4ffff","#6fe9fe","#534ccc"),("#fa9f71","#af6c74","#123856"),
                  ("#13e2ff","#692bef","#ff3697"),("#ffea83","#ff61ad","#7b40f0"),
                  ("#fffbd6","#ffb1c8","#bb81ff"),("#ddf8ff","#8093ae","#283552"),
                  ("#d6ffa5","#46dfbe","#215277")]
        for i,name in enumerate(SHADER_PRESETS):
            button = QPushButton(name.split(" / ")[0])
            button.setIcon(QIcon(swatch(palettes[i])))
            button.setIconSize(QSize(22,22))
            button.setProperty("preset",True)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _, n=name:self.apply_shader(n))
            grid.addWidget(button,i//2,i%2)
            self.preset_buttons[name] = button
        reset = QPushButton(local("Reset to HDR","Сбросить к HDR"))
        reset.clicked.connect(lambda: self.apply_shader(next(iter(SHADER_PRESETS))))
        grid.addWidget(reset,3,1)
        ctrl = card(color,local("Image tuning","Настройки изображения"),"settings")
        lutrow = QHBoxLayout()
        ctrl.addLayout(lutrow)
        label(lutrow,local("Color palette","Палитра"))
        self.lut = QComboBox()
        self.lut.addItems(["Natural","Vice City","Cinematic","Night Drive"])
        self.lut.currentTextChanged.connect(self.push)
        self.lut.currentTextChanged.connect(self.mark_shader_custom)
        lutrow.addWidget(self.lut,1)
        self.advanced_panel = QWidget()
        advanced = QVBoxLayout(self.advanced_panel)
        advanced.setContentsMargins(0,0,0,0)
        advanced.setSpacing(10)
        for key,title,lo,hi in [("grade","Color grade / Цветокоррекция",0,100)] + SLIDERS:
            row = SliderRow(key,local(*title.split(" / ")),lo,hi,PROFILES["Natural"].get(key,35))
            self.rows[key] = row
            row.changed.connect(self.push)
            row.changed.connect(self.mark_shader_custom)
            target = ctrl if key in ("grade","contrast","saturation","sharpen","exposure") else advanced
            target.addWidget(row)
        self.advanced_toggle = QPushButton(local("More effects","Дополнительные эффекты"))
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.toggled.connect(self.advanced_panel.setVisible)
        ctrl.addWidget(self.advanced_toggle)
        ctrl.addWidget(self.advanced_panel)
        self.advanced_toggle.setChecked(True)

        hc = card(hud,local("Mission text","Текст заданий"))
        self.hud_enabled = Switch(local("Enable Smart HUD","Включить Smart HUD"))
        self.hud_enabled.setChecked(self.translate_enabled_at_start())
        self.hud_enabled.toggled.connect(self.toggle_hud)
        hc.addWidget(self.hud_enabled)
        label(hc,local("Recognition language","Язык распознавания"))
        self.ocr_lang = QComboBox()
        for title,code in [("English","eng"),("Русский","rus"),("English + Русский","eng+rus")]:
            self.ocr_lang.addItem(title,code)
        hc.addWidget(self.ocr_lang)
        self.scan_area=QComboBox()
        for title,key in [(local("Objectives + subtitles","Задания и субтитры"),"auto"),
                          (local("Subtitles only","Только субтитры"),"bottom"),
                          (local("Full screen","Весь экран"),"full")]:
            self.scan_area.addItem(title,key)
        hc.addWidget(self.scan_area)
        self.translate=Switch(local("Offline translation · EN → RU","Локальный перевод · EN → RU"))
        hc.addWidget(self.translate)
        self.download=None
        self.download_button=action(hc,local("Download Argos · 196 MB","Скачать Argos · 196 МБ"),self.start_model_download)
        self.translate.setEnabled((APP_DIR/MODEL/"model/model.bin").is_file())
        self.translate.setChecked(self.translate.isEnabled() and read_json(SETTINGS_FILE,{}).get("translate",False))
        self.download_button.setVisible(not self.translate.isEnabled())
        self.translate.toggled.connect(self.configure_hud)
        self.translate.toggled.connect(self.save_language_choice)
        self.scan_area.currentIndexChanged.connect(self.configure_hud)
        self.ocr_lang.currentIndexChanged.connect(self.configure_hud)
        self.hud_text_label = label(hc,"—","section",True)
        self.hud_text_label.setTextFormat(Qt.PlainText)
        self.hud_status = label(hc,"Tesseract OCR" if self.tesseract_path else local("OCR unavailable","OCR не найден"),wrap=True)
        action(hc,local("Choose Tesseract","Выбрать Tesseract"),self.select_tesseract)
        label(hc,local("Select English for translation. Frames and text stay on this PC.",
                       "Для перевода выберите English. Кадры и текст остаются на компьютере."),wrap=True)

        ge = card(stats,local("Processing","Обработка"),"pulse")
        self.gpu_label = label(ge,self.gpu_text(),wrap=True)
        self.cuda_idle = "CUDA READY" if load_cuda_runtime() else "CPU"
        self.cuda_status_label = label(ge,self.cuda_idle,wrap=True)
        self.cuda_status_label.setToolTip(CUDA_ERROR)
        self.frame_target=QComboBox()
        self.frame_target.addItem(local("Auto · HDMI rate","Авто · частота HDMI"),0)
        for fps in (30,45,60):
            self.frame_target.addItem(f"{fps} FPS   ·   {1000/fps:.1f} ms",fps)
        self.frame_target.currentIndexChanged.connect(self.push)
        label(ge,local("Processing budget","Цель обработки"))
        ge.addWidget(self.frame_target)
        self.auto_optimize = Switch(local("Adaptive quality","Адаптивное качество"))
        self.auto_optimize.setChecked(True)
        self.auto_optimize.toggled.connect(self.push)
        neural.addWidget(self.auto_optimize)
        self.osd=Switch(local("Show overlay · F8","Показывать оверлей · F8"))
        self.osd.toggled.connect(self.refresh_overlay)
        neural.addWidget(self.osd)
        label(ge,local("Processing time · last 120 frames","Время обработки · 120 кадров"))
        self.chart=FrameGraph()
        ge.addWidget(self.chart)
        label(ge,local("Pink line = frame budget","Розовая линия — бюджет кадра"),wrap=True)
        action(sh,local("Auto tune","Автонастройка"),self.auto_tune)
        action(ge,local("Rescan GPU","Проверить GPU"),self.rescan_gpu)
        action(ge,local("Set up CUDA","Настроить CUDA"),self.setup_cuda)
        perf = card(stats,local("Live metrics","Мониторинг"))
        self.metric_labels = {}
        for i,(key,title) in enumerate([
            ("fps",local("App FPS","FPS приложения")), ("frame_ms",local("Frame","Кадр")),
            ("gpu","GPU"), ("cpu","CPU"), ("p95","P95"), ("backend",local("Backend","Обработка")),
            ("temp",local("Temperature","Температура")), ("vram","VRAM"), ("cuda","CUDA"),
            ("quality",local("Quality","Качество")), ("ram","RAM"), ("over",local("Over budget","Превышения"))]):
            row = QVBoxLayout() if i < 4 else QHBoxLayout()
            if i < 4:
                summary.addLayout(row,i//2,i%2)
                row.setSpacing(0)
            else:
                perf.addLayout(row)
            label(row,title)
            self.metric_labels[key] = label(row,"—","metricValue",i>=4)
        action(perf,local("Export benchmark","Экспорт статистики"),self.export_benchmark)

        prof = card(profiles,local("Image profiles","Профили изображения"))
        self.profiles_card = prof.parentWidget()
        self.profile = QComboBox()
        self.profile.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.profile.addItems(list(PROFILES)+list(self.custom))
        self.profile.setPlaceholderText(local("Select profile","Выберите профиль"))
        self.profile.setCurrentIndex(-1)
        self.profile.activated.connect(lambda _:self.apply_profile(self.profile.currentText()))
        prof.addWidget(self.profile)
        action(prof,local("Save preset","Сохранить пресет"),self.save_preset,True)
        action(prof,local("Import","Импорт"),self.import_preset)
        action(prof,local("Export","Экспорт"),self.export_preset)
        self.rtx_folder=resource_path("rtx")
        self.presenter=None
        self.rtx_error=""
        rtx=card(ls_page,"DLSS Frame Generation  ·  β","pulse")
        self.rtx_device=label(rtx,"",wrap=True)
        self.multipliers=QButtonGroup(self)
        choices=QHBoxLayout()
        rtx.addLayout(choices)
        for factor in (2,3,4):
            choice=QPushButton(f"{factor}×")
            choice.setObjectName("segment")
            choice.setCursor(Qt.PointingHandCursor)
            choice.setCheckable(True)
            choices.addWidget(choice)
            self.multipliers.addButton(choice,factor)
            choice.setChecked(factor==2)
        self.unlock=Switch("MFG-Unlocker  1.7.3")
        self.unlock.toggled.connect(self.refresh_rtx)
        rtx.addWidget(self.unlock)
        label(rtx,local("Reflex is automatic. RTX 20/30 require the community module. RTX 40 may need it above 2×.",
                        "Reflex включается автоматически. Для RTX 20/30 нужен модуль сообщества, для RTX 40 он может понадобиться выше 2×."),wrap=True)
        self.rtx_button=action(rtx,"",self.toggle_rtx,True)
        self.rtx_status=label(rtx,"",wrap=True)
        self.rtx_status.setTextFormat(Qt.PlainText)
        label(rtx,local("Separate D3D12 window · Esc to close. Motion is estimated from video. Requires hardware GPU scheduling.",
                        "Отдельное окно D3D12 · Esc для выхода. Движение оценивается по видео. Включите аппаратное планирование GPU в Windows."),wrap=True)
        self.refresh_rtx()
        ls = card(ls_page,"Lossless Scaling")
        self.ls_fg = QComboBox()
        self.ls_scale = QComboBox()
        for title,combo,items in [(local("Frame generation","Генерация кадров"),self.ls_fg,["LSFG 2×","LSFG 3×","LSFG 4×"]),
                                  (local("Scaling","Масштабирование"),self.ls_scale,["LS1","FSR","NIS"])]:
            label(ls,title)
            combo.addItems(["Off / Выкл."]+items)
            ls.addWidget(combo)
        saved=read_json(LS_PROFILE_FILE,{})
        if isinstance(saved,dict):
            for field,combo in (("frame_generation",self.ls_fg),("scaling",self.ls_scale)):
                combo.setCurrentText(str(saved.get(field,"")))
        self.ls_scale.currentIndexChanged.connect(self.update_handoff)
        self.ls_fg.currentIndexChanged.connect(self.update_handoff)
        self.ls_plan=label(ls,"","metricValue",True)
        self.ls_window=action(ls,local("Clean output  ·  F10","Чистое окно  ·  F10"),self.open_clean,True)
        self.ls_window.setEnabled(False)
        self.ls_note=label(ls,"",wrap=True)
        self.update_handoff()
        action(ls,local("Select LS executable","Выбрать файл LS"),self.pick_ls)
        action(ls,local("Launch LS","Запустить LS"),self.launch_ls)
        action(ls,local("Save LS profile","Сохранить профиль LS"),self.save_ls)
        label(ls,local("Apply the settings in Lossless Scaling. Focus the clean window and use your LS shortcut. Esc closes the window.",
                       "Выставьте параметры в Lossless Scaling. Выберите чистое окно и нажмите горячую клавишу LS. Esc закрывает окно."),wrap=True)
        action(profiles,local("Report a bug","Сообщить об ошибке"),lambda:__import__("webbrowser").open(TELEGRAM))

        self.setup_updates(root,profiles)
        self.manual=None
        self.mode_key=None
        self.device.currentIndexChanged.connect(self.reset_card_mode)
        self.input_mode.currentIndexChanged.connect(self.sync_codec)
        action(ge,local("Device modes","Режимы карты"),self.card_modes)
        self.refresh_devices()
        self.home=Home(self,APP_VERSION)
        self.pages.addWidget(self.home)
        self.home.theme.setCurrentText(read_json(SETTINGS_FILE,{}).get("theme","Orbit"))
        self.home.theme.currentTextChanged.connect(self.save_theme)
        self.show_home()

    def save_theme(self,name):
        data=read_json(SETTINGS_FILE,{})
        data["theme"]=name
        try:
            write_json(SETTINGS_FILE,data)
        except OSError:
            pass

    def show_home(self):
        if not self.worker:
            self.home.sync()
            self.pages.setCurrentWidget(self.home)

    def show_studio(self):
        self.pages.setCurrentIndex(0)

    def sync_codec(self):
        mode=self.input_mode.currentData()
        custom=isinstance(mode,tuple)
        if custom or mode=="driver":
            if self.codec.isEnabled():
                self.previous_codec=self.codec.currentIndex()
            self.codec.setCurrentIndex(self.codec.findData("native" if custom else "auto"))
        elif hasattr(self,"previous_codec"):
            self.codec.setCurrentIndex(self.previous_codec)
            del self.previous_codec
        self.codec.setEnabled(not self.worker and not custom and mode!="driver")

    def reset_card_mode(self):
        source=self.device.currentData()
        if source and self.mode_key and self.mode_key!=source.key:
            self.input_mode.setCurrentIndex(0)
            self.input_mode.removeItem(self.input_mode.count()-1)
            self.mode_key=None

    def card_modes(self):
        source=self.device.currentData()
        if self.worker or not source:
            return
        try:
            mode=select_mode(self,source)
        except (RuntimeError,OSError,AttributeError) as exc:
            QMessageBox.information(self,"DirectShow",local(
                "Close Streamlabs or OBS and retry, or use Auto. ",
                "Закройте Streamlabs или OBS и повторите либо выберите «Авто». ")+str(exc))
            return
        if mode:
            if self.mode_key:
                self.input_mode.removeItem(self.input_mode.count()-1)
            w,h,code,interval=mode
            self.mode_key=source.key
            self.input_mode.addItem(f"{w}×{h} · {10_000_000/interval:.2f} · {directshow.format_name(code)}",mode)
            self.input_mode.setCurrentIndex(self.input_mode.count()-1)
            self.input_mode.setToolTip(self.input_mode.currentText())

    def manual_source(self):
        name,ok=QInputDialog.getText(self,"DirectShow",local(
            "Exact device name from Streamlabs or OBS","Точное имя устройства из Streamlabs или OBS"))
        if ok and name.strip():
            name=name.strip()
            self.manual=usb_capture.Input(name,"manual:"+name,[(cv2.CAP_DSHOW,None)])
            self.refresh_devices()
            self.device.setCurrentIndex(self.device.findText(name))
            self.home.sync()

    def open_video(self):
        path,_=QFileDialog.getOpenFileName(self,local("Video","Видео"),"","Video (*.mp4 *.mkv *.avi *.mov *.webm)")
        if path and Path(path).is_file():
            self.start_worker(None,video_path=path)

    def video_finished(self):
        if self.worker and self.sender()==self.worker and self.worker.video_path:
            ok=self.last_image is not None
            self.disconnect_capture()
            self.source_info.setText(local("Playback finished","Видео завершено") if ok else
                                     local("Cannot decode file","Не удалось открыть видео"))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"tabs") and hasattr(self,"osd"):
            if self.last_image is not None:
                self.preview.setPixmap(QPixmap.fromImage(self.last_image).scaled(
                    self.preview.size(),Qt.KeepAspectRatio,Qt.FastTransformation))
            self.edition.setVisible(self.width()>=1200)
            self.graph_card.setVisible(self.width()>=1100)
            self.tabs.setFixedWidth(max(350,min(382,self.width()//3-15)))
            compact=self.width()<1150
            self.latency.setText(local("Fast","Быстро") if compact else local("Low latency","Малая задержка"))
            self.refresh_overlay()

    def setup_updates(self, root, profiles):
        self.update_bar = self.panel()
        bar = QHBoxLayout(self.update_bar)
        self.update_label = QLabel()
        bar.addWidget(self.update_label,1)
        for title,callback in [(local("Open release","Открыть релиз"),self.open_update),
                               (local("Later","Позже"),self.update_bar.hide),
                               (local("Skip this build","Пропустить сборку"),self.skip_update)]:
            button = QPushButton(title)
            button.clicked.connect(callback)
            bar.addWidget(button)
        root.insertWidget(1,self.update_bar)
        self.update_bar.hide()
        self.check_button = QPushButton(local("Check for updates","Проверить обновления"))
        self.check_button.clicked.connect(lambda: self.check_updates(manual=True))
        profiles.addWidget(self.check_button)
        self.update_status = QLabel()
        self.update_status.setWordWrap(True)
        self.update_status.setObjectName("muted")
        profiles.addWidget(self.update_status)
        self.network = QNetworkAccessManager(self)
        self.update_timer = QTimer(self)
        self.update_timer.setInterval(15 * 60 * 1000)
        self.update_timer.timeout.connect(self.check_updates)

    def start_updates(self):
        self.update_timer.start()
        QTimer.singleShot(3000,self.check_updates)

    def check_updates(self, manual=False):
        if not self.check_button.isEnabled():
            return
        self.check_button.setEnabled(False)
        if manual:
            self.update_status.setText(local("Checking…","Идёт проверка…"))
        request = QNetworkRequest(QUrl(RELEASES_API))
        request.setRawHeader(b"User-Agent",b"GtaUmerla-UpdateCheck")
        request.setTransferTimeout(12000)
        reply = self.network.get(request)
        reply.finished.connect(lambda: self.finish_update_check(reply,manual))

    def finish_update_check(self, reply, manual):
        self.check_button.setEnabled(True)
        reply.deleteLater()
        try:
            if reply.error() != QNetworkReply.NoError:
                raise ValueError("Network unavailable")
            update = available_update(json.loads(bytes(reply.readAll())))
        except (ValueError, ImportError):
            self.update_status.setText(local("Could not check GitHub. Try again later.",
                                             "Не удалось проверить GitHub. Попробуйте позже."))
            return
        if not update:
            self.update_bar.hide()
            self.update_status.setText(local("No newer builds available.","Установлена актуальная сборка."))
            return
        self.update_tag, revision = update
        self.update_key = f"{self.update_tag}#{revision}"
        message = local("Update available","Доступно обновление") + " · " + self.update_key
        self.update_status.setText(message)
        self.update_label.setText(message)
        if manual or read_json(SETTINGS_FILE,{}).get("skipped_update") != self.update_key:
            self.update_bar.show()

    def skip_update(self):
        settings = read_json(SETTINGS_FILE,{})
        settings["skipped_update"] = self.update_key
        try:
            write_json(SETTINGS_FILE,settings)
        except OSError:
            self.update_status.setText(local("Cannot save preference.","Не удалось сохранить выбор."))
        self.update_bar.hide()

    def open_update(self):
        QDesktopServices.openUrl(QUrl(f"{RELEASES_URL}/tag/{self.update_tag}"))

    def gpu_text(self):
        if not self.gpu:
            return local("NVIDIA unavailable · CPU active","NVIDIA не определена · обработка на CPU")
        driver=self.gpu.get("driver") or f"CUDA API {self.gpu.get('api',0)/1000:g}"
        memory=f" · {self.gpu['vram_mb']/1024:.1f} GB" if self.gpu.get('vram_mb') else ""
        return f"{self.gpu['name']}{memory} · {driver} · {self.gpu.get('source','')}"

    def mark_shader_custom(self,*_):
        if getattr(self,"_applying_shader",False) or not hasattr(self,"shader"): return
        custom="Custom / Пользовательский"
        for button in self.preset_buttons.values():
            button.setChecked(False)
        if self.shader.currentText()!=custom:
            self.shader.blockSignals(True); self.shader.setCurrentText(custom); self.shader.blockSignals(False)
    def apply_shader(self,name):
        if name not in SHADER_PRESETS:
            self.mark_shader_custom()
            return
        self.profile.setCurrentIndex(-1)
        self.shader.blockSignals(True)
        self.shader.setCurrentText(name)
        self.shader.blockSignals(False)
        for preset, button in self.preset_buttons.items():
            button.setChecked(preset == name)
        self._applying_shader=True
        data=SHADER_PRESETS[name]
        self.lut.setCurrentText(data.get("lut","Natural"))
        for key,value in data.items():
            if key in self.rows: self.rows[key].slider.setValue(int(value))
        self._applying_shader=False
        self.push()
    def rescan_gpu(self):
        self.gpus=detect_nvidia()
        self.gpu=self.gpus[0] if self.gpus else {}
        self.gpu_label.setText(self.gpu_text())
        self.refresh_rtx()
        if CUDA_ERROR:
            self.cuda_status_label.setText(CUDA_ERROR)

    def setup_cuda(self):
        if self.worker:
            QMessageBox.information(self,"CUDA",local("Disconnect capture before CUDA setup.",
                "Перед установкой CUDA отключите захват."))
            return
        ready=ensure_cuda_setup(self,force=True)
        self.gpus=detect_nvidia(); self.gpu=self.gpus[0] if self.gpus else {}
        self.gpu_label.setText(self.gpu_text())
        self.cuda_idle = "CUDA READY" if ready or load_cuda_runtime() else "CPU"
        self.cuda_status_label.setText("CUDA READY / CUDA ГОТОВА" if ready or load_cuda_runtime() else "CPU FALLBACK / РЕЗЕРВНЫЙ CPU · CUDA НЕ АКТИВНА")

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
    def choose_look(self,name):
        self.look.setCurrentIndex(0 if self.look.currentData()==name else self.look.findData(name))

    def change_look(self):
        name=self.look.currentData()
        for key,button in self.quick_looks.items():
            button.setChecked(key==name)
        if name!="Neutral" and self.mode=="Original":
            self.mode_group.buttons()[1].click()
        self.change_renderer()

    def change_renderer(self):
        enabled=self.renderer.currentData()!="classic"
        self.look.setEnabled(enabled)
        self.mix.setEnabled(enabled and self.look.currentIndex()>0)
        for button in self.quick_looks.values():
            button.setEnabled(enabled)
        self.render_state.setText(local("Original · effects off","Оригинал · эффекты выключены")
            if self.mode=="Original" else local("Waiting for frames","Ожидание кадров"))
        self.render_state.setToolTip("")
        self.render_state.setStyleSheet("")
        self.push()

    def change_scale(self):
        enabled=self.nis.isChecked()
        self.sharpness.setEnabled(enabled and self.nis.isEnabled())
        if enabled and self.mode=="Original":
            self.mode_group.buttons()[1].click()
        self.output_info.setText(local("Waiting for frames","Ожидание кадров") if enabled else "1:1")
        self.push()

    def settings_dialog(self):
        dialog=QDialog(self)
        dialog.setWindowTitle(local("Video settings","Настройки видео"))
        dialog.setMinimumWidth(445)
        box=QVBoxLayout(dialog)
        box.setContentsMargins(22,20,22,20)
        box.setSpacing(13)
        title=QLabel(local("Video capture","Захват видео"))
        title.setObjectName("brand")
        box.addWidget(title)
        def chooser(name,source):
            row=QHBoxLayout()
            box.addLayout(row)
            row.addWidget(QLabel(name),1)
            field=QComboBox()
            field.addItems([source.itemText(i) for i in range(source.count())])
            field.setCurrentIndex(source.currentIndex())
            field.setEnabled(source.isEnabled())
            field.setFixedWidth(226)
            row.addWidget(field)
            return field
        inputs=[self.device,self.input_mode,self.codec,self.frame_target,self.scale_mode]
        fields=[chooser(name,control) for name,control in zip(
            [local("Source","Источник"),local("Resolution / FPS","Разрешение / FPS"),
             local("Capture method","Метод захвата"),local("Frame budget","Цель обработки"),
             local("Scaling mode","Масштабирование")],inputs)]
        switches=[]
        for control in (self.nis,self.auto_optimize,self.osd,self.latency):
            switch=Switch(control.text())
            switch.setChecked(control.isChecked())
            switch.setEnabled(control.isEnabled())
            box.addWidget(switch)
            switches.append((switch,control))
        buttons=QHBoxLayout()
        box.addLayout(buttons)
        buttons.addStretch()
        cancel=QPushButton(local("Cancel","Отмена"))
        cancel.clicked.connect(dialog.reject)
        buttons.addWidget(cancel)
        start=self.connect_button.isEnabled()
        save=QPushButton(local("Start capture","Начать захват") if start else local("Apply","Применить"))
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(dialog.accept)
        buttons.addWidget(save)
        if dialog.exec():
            for switch,control in switches:
                if control.isChecked()!=switch.isChecked(): control.click()
            for field,source in zip(fields,inputs):
                if field.isEnabled(): source.setCurrentIndex(field.currentIndex())
            self.sync_codec()
            if start: self.connect_capture()
        dialog.deleteLater()

    def options(self):
        d={k:r.get() for k,r in self.rows.items()}; d["lut"]=self.lut.currentText()
        d["scale"]=self.scale_mode.currentIndex()+1 if self.nis.isChecked() else 0
        d.update(sharpness=self.sharpness.get(),look=self.look.currentData(),
                 mix=self.mix.get(),renderer=self.renderer.currentData(),split=self.split.get())
        if self.clean and self.clean.isVisible() and self.ls_scale.currentIndex()>0:
            d["scale"]=0
        return d
    def push(self):
        if self.worker and self.worker.isRunning():
            self.worker.configure(dict(self.options(),target=self.frame_target.currentData()),self.mode,self.low_latency,self.auto_optimize.isChecked())
    def save_language_choice(self,enabled):
        if enabled:
            self.hud_enabled.setChecked(True)
        settings=read_json(SETTINGS_FILE,{})
        settings["translate"]=enabled
        try:
            write_json(SETTINGS_FILE,settings)
        except OSError:
            self.hud_status.setText(local("Cannot save preference","Не удалось сохранить выбор"))

    def configure_hud(self):
        if self.hud_worker:
            self.hud_worker.area=self.scan_area.currentData()
            self.hud_worker.language=self.ocr_lang.currentData()
            self.hud_worker.translate=self.translate.isChecked()

    def start_model_download(self):
        self.download_button.setEnabled(False)
        self.download=ModelDownload(APP_DIR)
        self.download.progress.connect(lambda n:self.download_button.setText(f"EN → RU    {n}%"))
        self.download.error.connect(self.model_error)
        self.download.finished.connect(self.model_ready)
        self.download.start()

    def model_error(self,message):
        self.hud_status.setText(message)
        self.download_button.setText(local("Retry download","Повторить загрузку"))
        self.download_button.setEnabled(True)

    def model_ready(self):
        ready=(APP_DIR/MODEL/"model/model.bin").is_file()
        self.download_button.setVisible(not ready)
        self.translate.setEnabled(ready)
        if ready:
            self.translate.setChecked(True)

    def refresh_overlay(self):
        enabled=self.osd.isChecked()
        self.overlay.render_metrics(self.last_metrics,enabled)
        if self.fullscreen:
            self.fullscreen.overlay.render_metrics(self.last_metrics,enabled)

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
        if self.hud_worker is None or self.sender() != self.hud_worker:
            return
        if hasattr(self,"hud_text_label"):
            self.hud_text_label.setText(text[:500])
        self.hud_overlay.setText(text[:500])
        self.hud_overlay.setFixedWidth(min(self.preview.width()-24,440))
        self.hud_overlay.adjustSize()
        self.hud_overlay.move(12,max(12,self.preview.height()-self.hud_overlay.height()-14))
        self.hud_overlay.setVisible(bool(text) and self.hud_enabled.isChecked() and self.signal_timeout.isActive())
        self.hud_overlay.raise_()
        if self.fullscreen and self.fullscreen.isVisible():
            self.fullscreen.hud_overlay.setVisible(not self.hud_overlay.isHidden())
            self.fullscreen.set_hud_text(text)
    def update_hud_status(self,text):
        if self.hud_worker and self.sender() == self.hud_worker:
            self.hud_status.setText(text)

    def toggle_hud(self,enabled):
        if not hasattr(self,"hud_status"):
            return
        if enabled:
            self.hud_overlay.clear()
            if self.worker and self.worker.scene is None and self.worker.isRunning() and (self.hud_worker is None or not self.hud_worker.isRunning()):
                self.hud_worker=SmartHUDWorker(self.tesseract_path,self.ocr_lang.currentData())
                self.configure_hud(); self.hud_worker.text.connect(self.update_hud_text)
                self.hud_worker.status.connect(self.update_hud_status)
                self.hud_worker.start()
                self.worker.hud_worker=self.hud_worker
        else:
            if self.worker:
                self.worker.hud_worker=None
            if self.hud_worker:
                self.hud_worker.stop()
                self.hud_worker=None
            self.hud_overlay.clear()
            self.hud_overlay.hide()
            self.hud_text_label.setText("—")
            if self.fullscreen:
                self.fullscreen.hud_overlay.hide()
    def set_mode(self,m):
        self.mode=m
        self.split.setVisible(m=="A/B")
        self.change_renderer()
        self.ai_state.setText(local("Paused","На паузе") if m=="Original" else local("Effects enabled","Обработка включена"))
    def translate_enabled_at_start(self):
        return (APP_DIR/MODEL/"model/model.bin").is_file() and read_json(SETTINGS_FILE,{}).get("translate",False)

    def refresh_devices(self):
        previous=self.device.currentData()
        self.device.blockSignals(True)
        self.device.clear()
        self.device.setPlaceholderText(local("No video inputs","Нет источников"))
        try:
            sources=usb_capture.discover()
        except Exception as exc:
            self.source_info.setText(local("Device scan failed","Ошибка поиска устройств")+" · "+str(exc)[:120])
            sources=[]
        if self.manual and not any(d.name==self.manual.name for d in sources):
            sources.append(self.manual)
        for i,source in enumerate(sources):
            title=source.name
            if sum(d.name==title for d in sources)>1:
                title+=" · "+("DS" if source.routes[0][0]==cv2.CAP_DSHOW else "MF")+" "+str((source.routes[0][1] if source.routes[0][1] is not None else source.ordinal)+1)
            self.device.addItem(title,source)
            if previous and previous.key==source.key:
                self.device.setCurrentIndex(i)
        if sources and self.device.currentIndex()<0:
            self.device.setCurrentIndex(0)
        self.device.blockSignals(False)
        self.reset_card_mode()
        self.connect_button.setEnabled(bool(sources))
        if hasattr(self,"home"):
            self.home.sync()
        self.source_info.setText(local("Select the USB capture card. Start with Auto.",
            "USB · 1920 × 1080 · 60 → 30 FPS") if sources else
            local("Connect a USB capture card and click Refresh.",
                  "Подключите карту к USB 3.0 и нажмите «Обновить»."))

    def toggle_demo(self,enabled):
        if not enabled:
            self.disconnect_capture()
            return
        image=QImage(960,540,QImage.Format_RGB32)
        painter=QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        paint_coast(painter,960,540)
        painter.end()
        scene=cv2.cvtColor(np.frombuffer(image.bits(),np.uint8).reshape(540,960,4),cv2.COLOR_BGRA2BGR)
        if self.mode=="Original":
            self.mode_group.buttons()[1].click()
        self.start_worker(None,scene)
        self.source_info.setText(local("Test image  ·  960 × 540","Тестовый кадр  ·  960 × 540"))

    def connect_capture(self):
        selected=self.device.currentData()
        if selected is None:
            return
        self.refresh_devices()
        selected_now=self.device.currentData()
        if not selected_now or selected_now.key!=selected.key:
            self.source_info.setText(local("Input changed. Select the device again.",
                                           "Устройство изменилось. Выберите источник заново."))
            return
        self.start_worker(selected_now)

    def start_worker(self,selected_now,scene=None,video_path=None):
        self.show_studio()
        self.disconnect_capture()
        self.file_button.setEnabled(False)
        self.home_button.setEnabled(False)
        self.demo_button.setChecked(scene is not None)
        self.demo_button.setEnabled(scene is not None)
        self.hud_enabled.setEnabled(scene is None)
        self.hud_worker=None
        if scene is None and self.hud_enabled.isChecked():
            self.hud_worker=SmartHUDWorker(self.tesseract_path,self.ocr_lang.currentData())
            self.configure_hud(); self.hud_worker.text.connect(self.update_hud_text)
            self.hud_worker.status.connect(self.update_hud_status)
            self.hud_worker.start()
        self.worker=CaptureWorker(selected_now,self.low_latency,self.auto_optimize.isChecked(),self.hud_worker)
        self.worker.configure(dict(self.options(),target=self.frame_target.currentData()),self.mode,self.low_latency,self.auto_optimize.isChecked())
        self.worker.scene=scene
        self.worker.video_path=video_path
        self.worker.finished.connect(self.video_finished)
        self.worker.input_mode=self.input_mode.currentData()
        self.worker.codec=self.codec.currentData()
        self.worker.frame.connect(self.show_frame)
        self.worker.status.connect(self.set_status)
        self.worker.metrics.connect(self.update_metrics)
        self.worker.start()
        self.status.setText(local("Opening","Запуск"))
        self.device.setEnabled(False)
        self.rescan.setEnabled(False)
        self.input_mode.setEnabled(False)
        self.codec.setEnabled(False)
        self.connect_button.setEnabled(False)
        self.stop_button.setEnabled(True)
    def disconnect_capture(self):
        self.demo_button.setEnabled(True)
        self.demo_button.setChecked(False)
        self.hud_enabled.setEnabled(True)
        if self.worker:
            self.worker.stop()
            self.worker=None
        if self.hud_worker:
            self.hud_worker.stop()
            self.hud_worker=None
        self.device.setEnabled(True)
        self.rescan.setEnabled(True)
        self.input_mode.setEnabled(True)
        self.file_button.setEnabled(True)
        self.home_button.setEnabled(True)
        self.sync_codec()
        self.source_info.setText(local("Select a video input","Выберите источник видео"))
        self.connect_button.setEnabled(bool(self.device.count()))
        self.stop_button.setEnabled(False)
        self.reset_monitor()
        self.hud_status.setText("Tesseract OCR" if self.tesseract_path else local("OCR unavailable","OCR не найден"))

    def reset_monitor(self):
        self.signal_timeout.stop()
        self.status.setText(local("No frames","Нет кадров") if self.worker else "●  OFFLINE")
        self.status.setStyleSheet("color:#c2b6d8")
        self.snap.setEnabled(False)
        self.last_image=None
        self.stop_rtx()
        if self.clean:
            self.clean.close()
            self.clean.clear()
        self.ls_window.setEnabled(False)
        self.clean_button.setEnabled(False)
        self.render_state.setText(local("No frames","Нет кадров"))
        self.render_state.setToolTip("")
        self.render_state.setStyleSheet("")
        self.preview.setText(self.standby)
        self.hud_overlay.clear()
        self.hud_overlay.hide()
        self.hud_text_label.setText("—")
        self.output_info.setText(local("No frames","Нет кадров"))
        self.last_metrics = {}
        self.strip_graph.set_data([],16.67)
        self.chart.set_data([],16.67)
        self.ai_state.setText(local("Paused","На паузе") if self.mode=="Original" else local("Ready","Готово"))
        self.refresh_overlay()
        for metric in self.metric_labels.values():
            metric.setText("—")
        self.cuda_status_label.setText(self.cuda_idle)
        if self.fullscreen:
            self.fullscreen.label.setText(self.standby)
            self.fullscreen.hud_overlay.hide()

    def set_status(self,s,ok):
        if self.worker is None or self.sender() != self.worker:
            return
        if ok:
            if "×" not in s or "→" in s:
                if self.signal_timeout.isActive():
                    self.reset_monitor()
                self.status.setText(local("Trying","Поиск"))
            if s=="black":
                self.source_info.setText(local("Black video. Check HDMI IN, the console and capture format.",
                    "Чёрный кадр. Проверьте HDMI IN, сигнал консоли и формат захвата."))
            else:
                self.source_info.setText(s)
            return
        self.disconnect_capture()
        if s=="no-video":
            self.source_info.setText(local(
                "No video. Close OBS and Camera, try Driver default and check HDMI IN.",
                "Нет сигнала. Закройте OBS и «Камеру». Выберите «Как у карты» и проверьте HDMI IN."))
        else:
            self.source_info.setText(local("Capture error","Ошибка захвата")+" · "+s)

    def show_frame(self,q):
        if self.worker is None or self.sender() != self.worker:
            return
        if not self.signal_timeout.isActive():
            self.status.setStyleSheet("color:#75eed3;font-weight:700")
        if self.worker.scene is None:
            self.signal_timeout.start(2500)
            self.status.setText("▶  FILE" if self.worker.video_path else "●  LIVE")
        else:
            self.status.setText("◈  DEMO")
        self.clean_button.setEnabled(True)
        self.ls_window.setEnabled(True)
        self.worker.frame_pending.clear()
        first=self.last_image is None
        self.last_image=q
        if first:
            self.refresh_rtx()
        if self.presenter:
            self.presenter.submit(q)
        if not self.snap.isEnabled():self.snap.setEnabled(True)
        pix=QPixmap.fromImage(q)
        if self.clean and self.clean.isVisible():
            self.clean.show_image(QPixmap(pix))
        if not self.isMinimized():
            self.preview.setPixmap(pix.scaled(self.preview.size(),Qt.KeepAspectRatio,Qt.FastTransformation))
        if self.fullscreen and self.fullscreen.isVisible():
            self.fullscreen.show_frame(pix)

    def save_frame(self):
        image=self.last_image
        if image is None:
            return
        name=datetime.now().strftime("GtaUmerla-%Y%m%d-%H%M%S.png")
        path,_=QFileDialog.getSaveFileName(self,local("Screenshot","Снимок"),name,"PNG (*.png)")
        if path and not image.save(path,"PNG"):
            QMessageBox.warning(self,"PNG",local("Could not save file","Не удалось сохранить файл"))

    def update_metrics(self,m):
        if self.worker is None or self.sender() != self.worker:
            return
        self.last_metrics=m
        error=m.get("renderer_error","")
        status=m.get("backend","")
        if status=="Original":
            status=local("Original · effects off","Оригинал · эффекты выключены")
        elif error:
            status=local("WebGPU unavailable · ","WebGPU недоступен · ")+status
        self.render_state.setText(status)
        self.render_state.setToolTip(error or m.get("adapter",""))
        self.render_state.setStyleSheet("color:#ffb999" if error else "color:#75e7d5" if status.startswith("WebGPU") else "")
        if "scale_info" in m:
            paused=self.clean and self.clean.isVisible() and self.ls_scale.currentIndex()>0
            self.output_info.setText(m["scale_info"]+("  ·  LS" if paused else ""))
        self.refresh_overlay()
        if "samples" in m:
            self.chart.set_data(m["samples"],m["budget"])
            self.strip_graph.set_data(m["samples"],m["budget"])
            self.ai_state.setText(local("Paused","На паузе") if m["backend"]=="Original" else f"Neural  {m['neural']}%   ·   "+m["quality"].split(" / ")[0])
        for k,v in m.items():
            if k in self.metric_labels:self.metric_labels[k].setText(str(v))
        if "cuda" in m:
            self.cuda_status_label.setText("CUDA · " + str(m["cuda"]))
    def apply_profile(self,name):
        data=PROFILES.get(name,self.custom.get(name))
        if not data:return
        self.lut.setCurrentText(data.get("lut","Natural"))
        self.look.setCurrentIndex(max(0,self.look.findData(data.get("look","Neutral"))))
        self.mix.slider.setValue(int(data.get("mix",70)))
        for k,r in self.rows.items():
            if k in data:r.slider.setValue(int(data[k]))
        self.push()
    def profile_data(self):
        return {"lut":self.lut.currentText(),"look":self.look.currentData(),"mix":self.mix.get(),
                **{k:r.get() for k,r in self.rows.items()}}
    def save_preset(self):
        name,ok=QInputDialog.getText(self,"Save preset / Сохранить пресет","Preset name / Название пресета:")
        if ok and name.strip():
            self.custom[name.strip()]=self.profile_data(); write_json(PRESETS_FILE,self.custom)
            if self.profile.findText(name.strip())<0:self.profile.addItem(name.strip())
            self.profile.setCurrentText(name.strip())
    def export_preset(self):
        path,_=QFileDialog.getSaveFileName(self,"Export community preset / Экспорт пресета сообщества","GtaUmerla.gtupreset","GtaUmerla preset (*.gtupreset)")
        if path: write_json(Path(path),{"schema":"gtau-preset-v1","beta":True,"name":self.profile.currentText() or self.shader.currentText(),"data":self.profile_data()})
    def import_preset(self):
        path,_=QFileDialog.getOpenFileName(self,"Import preset / Импорт пресета","","GtaUmerla preset (*.gtupreset *.json)")
        if not path:return
        try:
            obj=read_json(Path(path),{}); data=obj["data"]
            if obj.get("schema")!="gtau-preset-v1" or data.get("lut") not in ["Natural","Vice City","Cinematic","Night Drive"]: raise ValueError("Unsupported preset format / Неподдерживаемый формат пресета")
            if data.get("look","Neutral") not in LOOKS or not 0<=int(data.get("mix",70))<=100:
                raise ValueError("Invalid WebGPU effect")
            for k,v in data.items():
                if k in self.rows and not -100<=int(v)<=200: raise ValueError("Invalid slider value")
            name=str(obj.get("name","Imported preset"))[:48]; self.custom[name]=data; write_json(PRESETS_FILE,self.custom)
            if self.profile.findText(name)<0:self.profile.addItem(name)
            self.profile.setCurrentText(name); self.apply_profile(name)
        except Exception as e: QMessageBox.warning(self,"Invalid preset / Ошибка пресета",str(e))
    def toggle_latency(self):
        self.low_latency=self.latency.isChecked()
        for key in ("grain","fog"):
            self.rows[key].setEnabled(not self.low_latency)
        self.push()
    def open_fullscreen(self):
        if not self.fullscreen:
            self.fullscreen=Fullscreen(self)
        self.fullscreen.showFullScreen()
        if self.last_image is not None:
            self.fullscreen.show_frame(QPixmap.fromImage(self.last_image))
        self.fullscreen.hud_overlay.setVisible(not self.hud_overlay.isHidden())
        self.fullscreen.set_hud_text(self.hud_overlay.text())
        self.refresh_overlay()
    def refresh_rtx(self):
        active=self.presenter is not None
        self.unlock.setEnabled(not active)
        for b in self.multipliers.buttons():
            b.setEnabled(not active)
        self.rtx_device.setText(rtx_output.rtx_name(self.gpus) or "Windows x64  /  GeForce RTX 20–50")
        self.rtx_button.setText(local("Close RTX output","Закрыть вывод RTX") if active else
                                local("Open RTX output","Открыть вывод RTX"))
        if active:
            return
        reason=rtx_output.unavailable(self.rtx_folder,self.gpus,self.unlock.isChecked(),local)
        if not reason and (self.last_image is None or not self.worker or self.worker.scene is not None):
            reason=local("Start capture or open a video file","Начните захват или откройте видео")
        self.rtx_button.setEnabled(not reason)
        self.rtx_status.setText(reason or self.rtx_error or local("Ready to check support","Можно проверить поддержку"))

    def toggle_rtx(self):
        if self.presenter:
            self.stop_rtx()
            return
        self.refresh_rtx()
        if not self.rtx_button.isEnabled():
            return
        if self.clean:
            self.clean.close()
        self.rtx_error=""
        self.presenter=rtx_output.Presenter(self.rtx_folder,self.last_image,self.multipliers.checkedId(),
                                           self.unlock.isChecked(),local)
        self.presenter.report.connect(self.rtx_report)
        self.presenter.finished.connect(self.rtx_finished)
        self.rtx_status.setText(local("Checking Streamline…","Проверка Streamline…"))
        self.refresh_rtx()
        self.presenter.start()

    def rtx_report(self,text):
        if self.presenter and self.sender() is self.presenter:
            self.rtx_status.setText(text)

    def rtx_finished(self):
        if self.presenter and self.sender() is self.presenter:
            self.rtx_error=self.presenter.error
            self.presenter=None
            self.refresh_rtx()

    def stop_rtx(self):
        if self.presenter:
            current,self.presenter=self.presenter,None
            current.stop()
        self.refresh_rtx()

    def update_handoff(self):
        external=self.ls_scale.currentIndex()>0
        fg=self.ls_fg.currentText() if self.ls_fg.currentIndex() else local("FG off","Без FG")
        scale=self.ls_scale.currentText() if external else "1:1"
        self.ls_plan.setText(f"{fg}   /   {scale}")
        self.ls_note.setText(local(
            "External scaling selected. Studio NIS pauses while the clean window is open.",
            "Выбрано внешнее масштабирование. Пока чистое окно открыто, NIS студии приостановлен.")
            if external else local("For frame generation only, leave scaling off in LS.",
                                   "Для одной генерации кадров выключите масштабирование в LS."))
        paused=bool(self.clean and self.clean.isVisible() and external)
        self.nis.setEnabled(not paused)
        self.sharpness.setEnabled(self.nis.isChecked() and not paused)
        self.scale_mode.setEnabled(not paused)
        self.push()

    def open_clean(self):
        if self.last_image is None:
            return
        self.stop_rtx()
        if not self.clean:
            self.clean=CleanOutput()
            self.clean.closed.connect(self.update_handoff)
        self.clean.open_image(QPixmap.fromImage(self.last_image),self.screen())
        self.update_handoff()

    def pick_ls(self):
        path,_=QFileDialog.getOpenFileName(self,"Select Lossless Scaling / Выберите Lossless Scaling","","Applications (*.exe)")
        if path:
            self.ls_path=path
            settings=read_json(SETTINGS_FILE,{})
            settings["ls_path"]=path
            write_json(SETTINGS_FILE,settings)
    def launch_ls(self):
        if not self.ls_path or not Path(self.ls_path).is_file():
            self.pick_ls()
            if not self.ls_path or not Path(self.ls_path).is_file():
                return
        try:subprocess.Popen([self.ls_path],cwd=str(Path(self.ls_path).parent),close_fds=True)
        except Exception as e:QMessageBox.warning(self,"Launch failed / Не удалось запустить",str(e))
    def save_ls(self):
        write_json(LS_PROFILE_FILE,{"beta":True,"frame_generation":self.ls_fg.currentText(),"scaling":self.ls_scale.currentText(),
            "note":"Saved handoff profile only / Сохранён только профиль-подсказка. This beta does not control undocumented Lossless Scaling settings / Эта бета не управляет скрытыми настройками Lossless Scaling."})
        QMessageBox.information(self,"Lossless Scaling",local(
            "Saved in Miami Studio. Apply these settings in Lossless Scaling.",
            "Профиль сохранён в студии. Примените параметры в Lossless Scaling."))
    def export_benchmark(self):
        path,_=QFileDialog.getSaveFileName(self,"Export local anonymous benchmark / Экспорт локального обезличенного теста","GtaUmerla_Benchmark.json","JSON (*.json)")
        if not path:return
        payload={"schema":"gtau-benchmark-v1","beta":True,"utc":datetime.now(timezone.utc).isoformat(),
            "gpu_model":self.gpu.get("name","Unknown"),"vram_mb":self.gpu.get("vram_mb"),"driver":self.gpu.get("driver","Unknown"),
            "profile":self.profile.currentText(),"metrics":self.last_metrics,
            "privacy":{"automatic_upload":False,"contains_username":False,"contains_serial":False}}
        write_json(Path(path),payload); QMessageBox.information(self,"Benchmark","Saved locally / Сохранено локально. Nothing was uploaded / Ничего не отправлено в сеть. Передавайте файл поддержке только по своему желанию.")
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_F8:self.osd.toggle()
        elif e.key()==Qt.Key_F11:self.open_fullscreen()
        elif e.key()==Qt.Key_F10:self.open_clean()
        else:super().keyPressEvent(e)
    def closeEvent(self,e):
        if self.download and self.download.isRunning():
            self.download.requestInterruption()
            self.download.wait()
        self.disconnect_capture()
        if self.fullscreen:self.fullscreen.close()
        e.accept()

def run_self_test():
    """Exercise the packaged GUI and bundled OCR without starting capture or CUDA downloads."""
    stage="QApplication"
    try:
        app=QApplication(["GtaUmerla","--self-test"])
        app.setStyle("Fusion")
        stage="Bundled WebGPU runtime"
        import wgpu.backends.wgpu_native
        stage="MainWindow construction"
        window=MainWindow()
        stage="Neural engine and offline translation runtime"
        import ctranslate2, sentencepiece, pynvml
        if sys.platform=="win32":
            stage="Bundled RTX components"
            for name in (*rtx_output.RUNTIME,rtx_output.UNLOCKER):
                if not (window.rtx_folder/name).is_file():
                    raise RuntimeError("Missing RTX component " + name)
            stage="Native capture and scaling"
            from cv2_enumerate_cameras.windows_backend import cameras_generator
            import directshow
            import PIL._imaging
            directshow.load()
            from scaling import test_shader
            test_shader()
            import av
            assert "dshow" in av.formats_available
        assert ctranslate2.Translator and sentencepiece.SentencePieceProcessor
        detail_table()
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
        ocr=InstalledOCR(exe)
        output=ocr.run(["--tessdata-dir","./tessdata","--list-langs"])
        available={line.strip() for line in output.splitlines()}
        if not {"eng","rus"}.issubset(available):
            raise RuntimeError("Missing OCR language. "+output[-500:])
        stage="Installed OCR pipeline"
        sample=np.full((140,640),255,np.uint8)
        cv2.putText(sample,"MIAMI TEST",(45,90),cv2.FONT_HERSHEY_SIMPLEX,2,0,4)
        words=ocr.image_to_data(sample,"eng+rus","",15,"dict")["text"]
        if not any(word.strip() for word in words):
            raise RuntimeError("OCR returned no text")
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
    configure_compositor(os.environ)
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    win=MainWindow()
    win.show()
    win.start_updates()
    sys.exit(app.exec())
if __name__=="__main__":
    if "--self-test" in sys.argv:
        try:
            sys.exit(run_self_test())
        except Exception:
            sys.exit(1)
    main()
