"""Private per-run config for the portable ReShade effect runtime."""

import os
import shutil
import tempfile
from pathlib import Path


CONFIG_ENV = "GTAPROECTOR_EFFECT_CONFIG"


def presets(folder):
    """List local presets in UI order; never follow a link outside Presets."""
    directory = Path(folder, "Presets")
    if directory.is_symlink():
        return []
    return sorted(
        (path for path in directory.glob("*.ini") if path.is_file() and not path.is_symlink()),
        key=lambda path: (path.stem.casefold(), path.stem),
    )


def _path_list_entry(path):
    # ReShade's list-valued INI fields encode literal commas as a doubled comma.
    return str(path).replace(",", ",,")


def configure(folder, preset):
    """Return a TemporaryDirectory owning the config; clean it after the host exits."""
    if not preset:
        return None
    root = Path(folder).resolve()
    source = next((path for path in presets(root) if path.stem == preset), None)
    if source is None:
        raise ValueError("Пресет не найден")
    run = tempfile.TemporaryDirectory(prefix="gtaproektor-fx-")
    try:
        private = Path(run.name)
        active = private / "Active.ini"
        shutil.copyfile(source, active)
        (private / "ReShade.ini").write_text(
            "[GENERAL]\n"
            f"EffectSearchPaths={_path_list_entry(root / 'Shaders' / '**')}\n"
            f"TextureSearchPaths={_path_list_entry(root / 'Textures' / '**')}\n"
            f"PresetPath={_path_list_entry(active)}\nStartupPresetPath={_path_list_entry(active)}\n"
            "PresetTransitionDuration=0\n"
            "[OVERLAY]\nTutorialProgress=4\nShowPresetName=0\nShowFPS=0\n",
            encoding="utf-8",
        )
        return run
    except BaseException:
        run.cleanup()
        raise


def host_environment(session):
    """Pass the selected session to Projector.exe without touching the parent environment."""
    env = os.environ.copy()
    env.pop(CONFIG_ENV, None)
    env.pop("RESHADE_BASE_PATH_OVERRIDE", None)
    if session is not None:
        env[CONFIG_ENV] = str(Path(session.name, "ReShade.ini"))
        env["RESHADE_BASE_PATH_OVERRIDE"] = session.name
    return env
