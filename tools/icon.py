from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication
from visual import logo

app = QApplication([])
if not logo().pixmap(96, 96).save("build-icon.png"):
    raise RuntimeError("Icon export failed")
