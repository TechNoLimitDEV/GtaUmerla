# GtaUmerla 0.1.0 BETA

GtaUmerla is an experimental Windows companion for PS5 HDMI capture and screen-space image post-processing. This beta supports NVIDIA GPUs only; AMD is not supported yet.

## Get the Windows EXE
Open **Actions → Build Windows EXE → latest successful run → Artifacts → GtaUmerla-Windows-x64**. Tagged builds are also attached to GitHub Releases. End users do not need Python. Capture-card drivers and Lossless Scaling are separate prerequisites.

## Features
- HDMI capture requesting 1920×1080 at 60 FPS.
- Vice City, Natural, Cinematic, Night Drive and Performance presets.
- Bloom, glow, shadow lift, sharpening, fog, film grain and vignette.
- Original / Processed / A-B comparison.
- Fullscreen capture preview (F11 / Escape).
- NVIDIA detection through nvidia-smi, VRAM-tier recommendations and telemetry.
- Low Input Lag mode, local preset save/import/export and opt-in local benchmark export.
- Lossless Scaling launcher and saved handoff profile.

## Beta limitations
OpenCV processing is currently CPU-based; NVIDIA detection does not imply CUDA acceleration. Performance depends on GPU, driver, capture card and input mode. The app FPS is its capture/processing loop rate, not PS5 game FPS or LSFG output FPS.

Fullscreen is a fullscreen preview of the captured HDMI feed, not HDMI passthrough. For lowest added latency, connect the capture card HDMI OUT/pass-through to your TV/monitor and use GtaUmerla as a side preview. Low Input Lag reduces optional effects but cannot remove capture-card, display, controller or LSFG latency.

Lossless Scaling integration currently launches the app and saves a desired profile locally. GtaUmerla does not change undocumented LS settings or activate LSFG automatically; apply settings inside Lossless Scaling.

Screen-space effects cannot create true game geometry, depth-aware shadows or physically correct reflections.

## Support
Bug reports, GPU compatibility requests and suggestions: [Telegram Sokratsq](https://t.me/Sokratsq).

License: MIT.
