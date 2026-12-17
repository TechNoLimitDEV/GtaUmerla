# Miami Capture host · GPL-2.0-or-later

The independent helper uses the OBS 32.0.4 public C API and the win-dshow module.
Source, build script and GNU GPL v2 accompany the helper. Build from the project
root with Python 3.11 x64 and PyInstaller 6 using engine/build.cmd.
[OBS source](https://github.com/obsproject/obs-studio/tree/32.0.4)
and [official binaries](https://github.com/obsproject/obs-studio/releases/tag/32.0.4).

The host downloads the official x64 archive, verifies SHA-256 and extracts only
runtime libraries and data at first use. It never starts OBS Studio.
stdin accepts UTF-8 JSON lines. stdout carries LE uint32 JSON lengths followed by
UTF-8 JSON, or a zero length followed by input width and height as LE uint32 and
1920 × 1080 BGRA bytes. Closing stdin releases capture.
