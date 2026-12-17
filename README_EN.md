# GtaUmerla 0.3.0 BETA

**A console visual enhancement studio for PS5 and other consoles through HDMI capture.**

[Download latest EXE](https://github.com/TechNoLimitDEV/GtaUmerla/releases) · [All releases](https://github.com/TechNoLimitDEV/GtaUmerla/releases) · [Русская документация](README_RU.md)

> **PUBLIC BETA.** Shader presets work on NVIDIA, AMD and Intel through the safe CPU backend. Optional CUDA acceleration is NVIDIA-only. Bug reports, suggestions and GPU compatibility requests: [support Telegram](https://t.me/Sokratsq).

## Installation

1. Download \`GtaUmerla.exe\` from [GitHub Releases](https://github.com/TechNoLimitDEV/GtaUmerla/releases).
2. Run it on Windows 11. Python is not required.
3. Connect PS5 to capture-card HDMI IN and HDMI OUT/Passthrough to your TV.
4. Select the capture device and click **Connect / Подключить**.

Install capture-card drivers separately. Smart HUD requires Tesseract OCR. Lossless Scaling is a separate application.

## 0.3.0 BETA features

- ****NVIDIA Performance Engine:** optional CUDA 12 backend; compatible components are installed into the current user's app folder on first EXE launch.
- **Adaptive Quality:** reduces effect load when frame processing exceeds its time budget and restores quality when headroom returns.
- **Smart HUD:** reads visible on-screen text, highlights lines that resemble game objectives and overlays them on the preview.
- Lightweight Clean HDR Lite, Cinematic Lite, Neon Night Lite, Vice City Lite, Soft Bloom Lite, Sharp Clarity and Performance shader presets.
- Bloom, Glow, Shadow Lift, Sharpening, Fog, Film Grain and Vignette.
- Original / Processed / A-B, fullscreen preview and Low Input Lag.
- Save, import and export presets.
- GPU, temperature, VRAM, average and P95 frame-time monitoring.

## CUDA and performance

The standard EXE runs without a separate CUDA installation and uses CPU fallback if a CUDA backend is unavailable in that build. To run CUDA from source:
\`\`\`powershell
pip install -r requirements-gpu.txt
python main.py
\`\`\`
A compatible NVIDIA GPU and CUDA 12.x runtime are required. Check **Backend** and **CUDA use**. Detecting an NVIDIA GPU does not mean CUDA is active.

Bloom is computed on a downsampled image (maximum working dimension 640 px). CUDA automatically disables itself when free VRAM falls below a safety threshold and the app falls back to CPU. This reduces memory pressure but cannot promise identical FPS on every PC.

Adaptive quality controls GtaUmerla's processing load; it does not change PS5 graphics settings. App FPS is the capture/processing rate, not PS5 internal game FPS or LSFG output FPS.

## Smart HUD / OCR

HUD analyzes visible capture pixels only. It does not read game memory or upload images.

1. Install [Tesseract OCR for Windows](https://github.com/UB-Mannheim/tesseract/wiki).
2. Install English and/or Russian language data.
3. Select \`tesseract.exe\` and the desired language in the app.

OCR can be inaccurate: HUD hints are possible objectives, not guaranteed game instructions. The feature can be disabled.

## Lossless Scaling and latency

This beta can launch Lossless Scaling and save a desired profile. Automatic external control of LS/LSFG settings is not implemented yet.

Fullscreen displays a preview of the captured HDMI feed, not HDMI passthrough. For lowest latency, connect capture-card HDMI OUT directly to your TV. Low Input Lag disables some expensive effects but cannot remove capture-card, display or controller latency.

Screen-space effects cannot create true game geometry, depth-aware shadows or physically correct reflections.

## Support

Bug reports, suggestions and GPU compatibility requests: [Telegram Sokratsq](https://t.me/Sokratsq).

Hardware statistics are submitted voluntarily through GitHub Issues. No background telemetry is used.

**License:** MIT.
