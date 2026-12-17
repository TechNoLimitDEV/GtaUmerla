# GtaUmerla 0.2.0 BETA

**RU:** NVIDIA-only beta companion for PS5 HDMI capture: screen-space effects, adaptive Performance Engine, optional CUDA backend, OCR Smart HUD and monitoring.  
**EN:** NVIDIA-focused beta companion for PS5 HDMI capture with screen-space effects, adaptive performance, optional CUDA backend, OCR Smart HUD and telemetry.

> **PUBLIC BETA / ПУБЛИЧНАЯ БЕТА.** NVIDIA only; AMD is not supported yet. Bug reports, GPU compatibility requests and suggestions: [Telegram Sokratsq](https://t.me/Sokratsq).

## Download / Скачать
Open **Actions → Build Windows EXE → latest successful run → Artifacts → GtaUmerla-Windows-x64**. Python is not required for the Windows EXE. Capture-card drivers, Tesseract OCR (for mission-text reading) and Lossless Scaling are separate prerequisites.

## What's new in 0.2.0 BETA
- **NVIDIA Performance Engine:** optional full-frame CuPy CUDA backend, optional OpenCV CUDA Gaussian operations, live GPU/VRAM/temperature telemetry, average and P95 frame processing time.
- **Adaptive quality:** automatically reduces expensive effects when GtaUmerla processing exceeds the capture frame budget and restores quality when there is headroom.
- **Smart HUD:** OCR of visible on-screen text, highlights lines that may contain mission/objective instructions, and overlays the result on the preview/fullscreen view.
- CPU fallback remains available if CUDA is not installed or supported.

## Features
- HDMI capture requesting 1920×1080 @ 60 FPS.
- Vice City, Natural, Cinematic, Night Drive and Performance presets.
- Bloom, glow, shadow lift, sharpening, fog, film grain and vignette.
- Original / Processed / A-B comparison and fullscreen preview.
- NVIDIA detection through nvidia-smi, VRAM-tier recommendations and telemetry.
- Low Input Lag mode, local preset save/import/export and opt-in local benchmark export.
- Lossless Scaling launcher and saved handoff profile.

## CUDA acceleration
The standard Windows EXE works without a separate CUDA installation and uses CPU fallback unless a CUDA backend is included/available in that build. For a source install on a compatible NVIDIA system with a CUDA 12.x driver, install:
```powershell
pip install -r requirements-gpu.txt
python main.py
```
The engine uses CuPy for full-frame CUDA processing when it initializes; otherwise it tries OpenCV CUDA operations and safely falls back to CPU. Check **Backend** and **CUDA use**. NVIDIA detection alone does not mean CUDA is active.

## Smart HUD / OCR
Smart HUD reads only visible capture pixels; it does not read game memory or upload screenshots. Install Tesseract OCR separately (see [UB Mannheim Tesseract](https://github.com/UB-Mannheim/tesseract/wiki)), then select `tesseract.exe` in the HUD panel. Install matching English and/or Russian language data. OCR may misread text; hints are labelled **possible objectives**, not guaranteed game instructions. OCR runs on a separate thread and can be disabled.

## Limitations
The app FPS is its capture/processing loop rate, not PS5 internal game FPS or LSFG output FPS. Adaptive quality controls GtaUmerla processing load; it does not change PS5 graphics settings. Fullscreen is a preview, not HDMI passthrough. For lowest added play latency, connect capture-card HDMI OUT/pass-through to the TV/monitor.

Lossless Scaling integration currently launches the app and saves a desired profile locally. Apply LSFG settings inside Lossless Scaling.

Screen-space effects cannot create true game geometry, depth-aware shadows or physically correct reflections.

## Build from source
Windows 11, Python 3.11 x64:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## Community hardware statistics
Users can voluntarily submit benchmarks through **Issues → Community benchmark**. There is no background telemetry or automatic upload.

## Support
[Telegram: Sokratsq](https://t.me/Sokratsq). Include GPU model, VRAM, driver, capture-card model and a short description when reporting issues.

License: MIT.
