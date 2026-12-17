# GtaUmerla 0.1.0 BETA

**RU:** NVIDIA-only beta companion для PS5 HDMI capture: экранные эффекты, цветокоррекция, профили, fullscreen preview и мониторинг ПК.  
**EN:** NVIDIA-focused beta companion for PS5 HDMI capture with screen-space effects, color grading, profiles, fullscreen preview and PC monitoring.

> **PUBLIC BETA / ПУБЛИЧНАЯ БЕТА.** NVIDIA only. AMD is not supported yet. GPU compatibility requests, bug reports and suggestions: [Telegram Sokratsq](https://t.me/Sokratsq).

## Download / Скачать
Open **Actions → Build Windows EXE → latest successful run → Artifacts → GtaUmerla-Windows-x64**. For tagged releases, download `GtaUmerla.exe` from **Releases**. Python is not required for the EXE. Capture-card drivers and Lossless Scaling are separate prerequisites.

## Features
- HDMI capture preview (requests 1920×1080 @ 60 FPS).
- Vice City, Natural, Cinematic, Night Drive and Performance presets.
- Bloom, glow, shadow lift, sharpening, fog, film grain and vignette.
- Original / Processed / A-B comparison.
- Fullscreen capture preview (F11 / Escape).
- NVIDIA detection via `nvidia-smi`, VRAM-tier recommendations and telemetry.
- Low Input Lag mode, local preset save/import/export and opt-in local benchmark export.
- Lossless Scaling launcher and saved handoff profile.

## Important limitations
This beta uses CPU-based OpenCV image processing; NVIDIA detection does not mean CUDA acceleration. It is designed to run with NVIDIA adapters visible to the installed driver, but performance varies by GPU, capture card and input mode. The app's FPS is its capture/processing rate, not PS5 game FPS or LSFG output FPS.

The fullscreen window is a fullscreen preview of the captured HDMI feed, not direct HDMI passthrough. For playing with the lowest added latency, connect the capture card's HDMI OUT/pass-through to your TV/monitor and use GtaUmerla as a side preview. The Low Input Lag switch reduces optional effects; it cannot eliminate capture-card, display, controller or LSFG latency.

Lossless Scaling integration in this beta is limited to launching the app and saving a desired profile locally. GtaUmerla does not control undocumented LS settings or activate LSFG automatically. Apply LSFG settings inside Lossless Scaling.

Screen-space effects cannot add true in-game geometry, depth-aware shadows or physically correct reflections.

## Build from source
Windows 11, Python 3.11 x64:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## Community hardware statistics
Users can voluntarily submit a benchmark through **Issues → Community benchmark**. This lets the project collect results across different NVIDIA models, VRAM sizes, drivers and capture cards instead of relying on the maintainer's PC alone. Do not submit serial numbers, account names or other personal data. Submissions are reviewed manually; there is no background telemetry.

## Support
[Telegram: Sokratsq](https://t.me/Sokratsq). Send GPU model, driver version, capture-card model and a short description when reporting issues.

License: MIT.
