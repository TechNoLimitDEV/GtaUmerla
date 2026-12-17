# GtaUmerla 0.8.1

[Русский](README.md) · [Changelog](CHANGELOG.md)

**[GtaUmerla 0.8.1 for Windows x64](https://github.com/TechNoLimitDEV/GtaUmerla/releases/tag/v0.8.1)** · [Launcher](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Launcher.exe) · [Portable ZIP](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Portable.zip) · [Setup](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla.exe)

Version 0.8.1 unifies the GtaUmerla name across all windows and retains the 0.8.0 capture fixes, collapsible controls and experimental RTX output. If the preview is blank, close other capture apps, select **Driver default** and reconnect. Active capture now stays connected through fades to black.

GtaUmerla requests Qt window composition via D3D12 on Windows. Use Demo → Quality → Neon Rain → Compare A/B without a capture card. The WebGPU path runs a single WGSL pass with 18 optional looks, then reads pixels back for optional NIS, screenshots and the Qt preview. Auto prefers hardware D3D12. If WebGPU fails, the classic CUDA/CPU pipeline keeps the base correction and skips the extra look. Set `GTAUMERLA_RASTER=1` before starting to disable the requested Qt compositor.

**Frames → DLSS Frame Generation** opens a separate D3D12 presenter for moving video. Enable HAGS, select 2×–4× and open RTX output. Reflex is automatic. The optional community MFG-Unlocker 1.7.3 targets RTX 20/30 and higher multipliers on RTX 40. Try RTX 50 without it first. Streamline checks support at runtime. Use Follow game in the Backspace menu. Esc closes the presenter. Optical flow and flat depth approximate missing engine data. Expect potential HUD artifacts and added latency. Hardware compatibility and quality have not been validated on RTX. Run `python tools/build_rtx.py` from an x64 MSVC prompt to build this optional component from source.

Use Frames → Lossless Scaling → F10 for a borderless output without studio controls. Configure and activate LSFG inside Lossless Scaling. Choosing external scaling pauses the studio upscaler until you close the output with Esc.

Select **Quality → NVIDIA Image Scaling** for D3D11 spatial upscaling with adjustable sharpness. Performance, Balanced and Quality scale each dimension by 1.25×, 1.5× and 2×. The output label identifies CPU fallback. Original bypasses scaling. HDMI capture does not provide game motion vectors or depth for DLSS.

**GtaUmerla 0.8.1** processes a PS5 HDMI capture feed on Windows 11 x64. Use the launcher to install or repair a portable copy. The standalone installer adds a Start menu shortcut. Keep the installed executable alongside its _internal directory. Auto starts with a native DirectShow capture graph and falls back to FFmpeg and OpenCV. Manual DirectShow formats include MJPEG, YUY2 and NV12. Connect the card, click **Refresh**, select the capture card by name and click **Connect**. Auto tries 1080p60/30 and accepts negotiated HD video. If the screen stays blank, choose **Driver default** to leave size, codec and frame rate untouched, including SD modes. Close OBS first. Start in Original and select Enhanced for effects. Use HDMI passthrough to a TV for the lowest input latency.

- **Quality / Color** offers seven presets and a CPU neural filter for detail and noise. Set strength to zero to bypass it. The network is trained on procedural edges and noise. Its weights and [training script](tools/train_detail.py) are included in this repository.
- **HUD** uses bundled English and Russian OCR. For offline English-to-Russian subtitles choose English and download the optional Argos model once (196 MB, SHA-256 checked). Frames and recognized text stay on your PC. Text recognition and translations may be inaccurate.
- **GPU** shows processing time for up to 120 frames. **F8** toggles telemetry. **F11** toggles fullscreen and **Esc** exits it. Adaptive quality can suspend the neural filter under sustained load. FPS describes app throughput, independent of console or LSFG frame rates.
- **Profiles** manages presets and release checks. **Frames** manages the external output. GitHub checks run at startup and every 15 minutes. Updates require manual installation.
- Processing is capped at 1080p60. Disconnect capture before using GPU → Rescan GPU → Set up CUDA. Detection tolerates missing sensors and falls back from NVML to the CUDA driver and NVIDIA SMI. Optional CUDA setup downloads several GB of components and tests GPU computation. CPU processing works without CUDA. The app does not modify the game or console. LSFG runs in Lossless Scaling.

[Report an issue](https://github.com/TechNoLimitDEV/GtaUmerla/issues) with your Windows version, capture card, GPU, driver and reproduction steps. Omit personal information.

### Capture libraries

The Windows build includes [PyAV](https://github.com/PyAV-Org/PyAV) and its [FFmpeg libraries](https://github.com/PyAV-Org/pyav-ffmpeg). See the respective projects for source and licensing.
