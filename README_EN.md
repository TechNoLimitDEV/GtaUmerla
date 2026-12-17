# GtaUmerla 0.2.0 BETA

GtaUmerla is an experimental Windows companion for PS5 HDMI capture and screen-space image post-processing. This beta supports NVIDIA GPUs only; AMD is not supported yet.

## Get the EXE
Open **Actions → Build Windows EXE → latest successful run → Artifacts → GtaUmerla-Windows-x64**. End users do not need Python. Capture-card drivers, Tesseract OCR (for mission-text reading) and Lossless Scaling are separate prerequisites.

## What's new in 0.2.0 BETA
- **NVIDIA Performance Engine:** optional full-frame CUDA processing through CuPy, OpenCV CUDA Gaussian operations, GPU/VRAM/temperature telemetry, average and P95 frame time.
- **Adaptive quality:** automatically reduces expensive effects when processing exceeds the capture frame budget and restores quality when headroom returns.
- **Smart HUD:** OCR of visible screen text, highlights lines that may contain objectives, and overlays results on preview/fullscreen.
- CPU fallback remains available when CUDA is unavailable.

## Features
- HDMI capture requesting 1920×1080 at 60 FPS.
- Vice City, Natural, Cinematic, Night Drive and Performance presets.
- Bloom, glow, shadow lift, sharpening, fog, film grain and vignette.
- Original / Processed / A-B comparison and fullscreen preview.
- NVIDIA detection through nvidia-smi, VRAM-tier recommendations and telemetry.
- Low Input Lag mode, local preset save/import/export and opt-in local benchmark export.
- Lossless Scaling launcher and saved handoff profile.

## CUDA acceleration
The standard Windows EXE runs without a separate CUDA installation and uses CPU fallback unless a CUDA backend is included/available in that build. For a source install on a compatible NVIDIA system with a CUDA 12.x driver, install:
```powershell
pip install -r requirements-gpu.txt
python main.py
```
The engine tries CuPy for full-frame CUDA processing, then OpenCV CUDA operations, and safely falls back to CPU. Check **Backend** and **CUDA use**; detecting an NVIDIA GPU does not by itself mean CUDA is active.

## Smart HUD / OCR
Smart HUD analyzes only visible capture pixels; it does not read game memory or upload screenshots. Install Tesseract OCR separately (see [UB Mannheim Tesseract](https://github.com/UB-Mannheim/tesseract/wiki)), then select `tesseract.exe` in the HUD panel. Install matching English and/or Russian language data. OCR can misread text, so hints are labelled **possible objectives**, not guaranteed instructions. OCR runs on a separate thread and can be disabled.

## Limitations
The app FPS is its capture/processing loop rate, not PS5 internal game FPS or LSFG output FPS. Adaptive quality controls GtaUmerla processing load; it does not change PS5 graphics settings. Fullscreen is a preview, not HDMI passthrough. For lowest added latency, connect the capture-card HDMI OUT/pass-through to the TV/monitor.

Lossless Scaling integration currently launches the app and saves a desired profile locally. Apply LSFG settings inside Lossless Scaling.

Screen-space effects cannot create true game geometry, depth-aware shadows or physically correct reflections.

## Support
Bug reports, GPU compatibility requests and suggestions: [Telegram Sokratsq](https://t.me/Sokratsq).

License: MIT.
