# GtaUmerla 0.1.0 BETA — NVIDIA Public Beta

**RU:** Коммерческий beta-проект для захвата HDMI-видео с PS5, экранной постобработки и мониторинга NVIDIA GPU.
**EN:** A commercial beta project for PS5 HDMI capture, screen-space post-processing and NVIDIA GPU monitoring.

> **PUBLIC BETA / ПУБЛИЧНАЯ БЕТА.** NVIDIA only in this beta; AMD is not supported yet. Send GPU compatibility requests, bug reports and suggestions to [Telegram support](https://t.me/Sokratsq).

- [Русская документация](README_RU.md) · [English documentation](README_EN.md)
- [Графический roadmap](docs/GRAPHICS_ROADMAP.md)

## End-user build / Готовый EXE
Download `GtaUmerla.exe` from GitHub Releases. Python is not required. The capture-card driver and Lossless Scaling are separate prerequisites. The Windows EXE is produced by GitHub Actions; it is not included in this source ZIP.

## Features
- NVIDIA GPU discovery via NVML / `nvidia-smi`, adapter selection and VRAM-tier quality recommendations.
- Vice City, Natural, Cinematic, Night Drive and Performance profiles.
- Bloom, headlight glow, lamp halos, shadow lift, local contrast, sharpening, fog, wet-road glow approximation, grain, vignette, chromatic aberration, denoise and experimental temporal stability.
- Original / Processed / A-B preview, borderless fullscreen preview, low-latency processing toggle.
- Import/export community presets and opt-in local benchmark JSON export. No automatic benchmark upload.
- Lossless Scaling launcher and saved handoff profile.

## Important beta limitations
The current OpenCV effects pipeline is CPU-based; NVIDIA detection and adaptive presets do not mean every effect is CUDA-accelerated. GPU-specific performance must be benchmarked on real hardware. The fullscreen view is a fullscreen capture preview, not HDMI passthrough. A capture card with HDMI passthrough is the preferred way to play on a TV with minimal added latency. The low-latency toggle reduces GtaUmerla-side work; it cannot remove capture-card, display, controller or LSFG latency.

Lossless Scaling currently has no verified supported external settings API integrated in this build. GtaUmerla saves the desired LS profile and can launch Lossless Scaling, but does not silently change its internal settings or activate LSFG by itself. Lossless Scaling supports windowed/borderless game windows and offers its own game profiles; see the [official Steam page](https://store.steampowered.com/app/993090/Lossless_Scaling/).

The FPS metric is GtaUmerla's capture/processing loop rate, not PS5 internal game FPS or LSFG-generated output FPS. Screen-space effects cannot create true game geometry, depth-aware shadows or physically correct reflections.

## Build from source
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## Windows build
GitHub Actions builds a standalone one-file EXE on pushes. Push a tag such as `v0.1.0-beta` to create a GitHub Release with the EXE attached.

## Support
[Telegram: Sokratsq](https://t.me/Sokratsq) — send GPU compatibility feedback, bug reports and suggestions.

License: MIT.
