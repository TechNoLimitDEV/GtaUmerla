# GtaUmerla 0.4.0 BETA

**Neon visual-enhancement companion for Windows / PS5 HDMI capture.**

[Download the official EXE — GitHub Releases](https://github.com/TechNoLimitDEV/GtaUmerla/releases)

**Important:** download the ready-to-run GtaUmerla.exe only from the Assets section of GitHub Releases. Do not use source ZIPs or Actions artifacts.

## What's new in 0.4.0
- Redesigned Neon Miami interface with live preview, sidebar, Shader Lab, Smart HUD and GPU monitoring.
- Seven lightweight shader presets: Clean HDR Lite, Cinematic Lite, Neon Night Lite, Vice City Lite, Soft Bloom Lite, Sharp Clarity and Performance.
- Tesseract OCR 5.5.3 and English/Russian fast models are bundled in the EXE. No separate Smart HUD installation is needed.
- On compatible NVIDIA GPUs, first launch offers automatic CUDA 12 runtime setup in the current user's app folder. No system-wide CUDA Toolkit or administrator rights are required.
- Safe CPU fallback is used if CUDA is unavailable or free VRAM is low. Lightweight shaders remain available on NVIDIA, AMD and Intel through CPU processing.
- Custom app icon, bilingual UI labels, fullscreen preview, low-latency capture option and frame-time metrics.

## Install
1. Open [GitHub Releases](https://github.com/TechNoLimitDEV/GtaUmerla/releases).
2. Download GtaUmerla.exe from the Assets section of the latest beta release.
3. Run the EXE on Windows 11.
4. NVIDIA users can accept the optional automatic CUDA 12 runtime download on first launch. Internet access is required. If skipped, the app continues with CPU fallback.

## Limitations
- The app processes the HDMI capture feed. It does not inject into GTA VI, modify game files or change PS5 graphics settings.
- Screen-space effects cannot create real game geometry, dynamic lights or depth-aware shadows.
- Lossless Scaling performs LSFG. GtaUmerla saves preferences and launches LS but does not replace its frame-generation engine.
- Fullscreen is a preview of the captured feed. For minimum input lag, connect capture-card HDMI passthrough directly to the TV.
- On 4 GB GPUs, start with Performance or Clean HDR Lite.

## Support
[Telegram support: Sokratsq](https://t.me/Sokratsq) · [Report a bug on GitHub](https://github.com/TechNoLimitDEV/GtaUmerla/issues)

Include your GPU model, VRAM, driver version and a short problem description. Do not send private account information.
