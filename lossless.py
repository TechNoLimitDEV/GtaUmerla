"""Optional handoff to a separately purchased and installed Lossless Scaling."""

import os
import subprocess
import sys
from pathlib import Path

STEAM_URI = "steam://run/993090"
EXECUTABLE = "LosslessScaling.exe"


def suggest_executable():
    """Find a default Steam install; Steam itself handles other library locations."""
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        if base := os.environ.get(variable):
            path = Path(base, "Steam", "steamapps", "common", "Lossless Scaling", EXECUTABLE)
            if path.is_file():
                return path
    return None


def launch(executable=None):
    """Open Lossless Scaling only. Profiles and scaling remain controlled by its UI."""
    if sys.platform != "win32":
        raise OSError("Lossless Scaling доступен только в Windows")
    if executable:
        path = Path(executable).expanduser().resolve()
        if path.name.casefold() != EXECUTABLE.casefold() or not path.is_file():
            raise ValueError("Выберите установленный LosslessScaling.exe")
        return subprocess.Popen([str(path)], cwd=str(path.parent), close_fds=True)
    # Steam may prompt for installation/sign-in; nothing is purchased by this app.
    os.startfile(STEAM_URI)
    return None
