"""Portable ReShade files. Preserve user presets, even if the runtime saves on exit."""

import shutil
from pathlib import Path


def presets(folder):
    return sorted(
        Path(folder, "Presets").glob("*.ini"), key=lambda f: f.stem.casefold()
    )


def configure(folder, preset):
    if not preset:
        return
    root = Path(folder)
    source = root / "Presets" / (preset + ".ini")
    if source not in presets(root):
        raise ValueError("Пресет не найден")
    shutil.copyfile(source, root / "Active.ini")
    (root / "ReShade.ini").write_text(
        "[GENERAL]\nEffectSearchPaths=.\\Shaders\\**\nTextureSearchPaths=.\\Textures\\**\n"
        "PresetPath=.\\Active.ini\nPresetTransitionDuration=0\n"
        "[OVERLAY]\nTutorialProgress=4\nShowPresetName=0\nShowFPS=0\n",
        encoding="utf-8",
    )
