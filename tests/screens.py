"""Capture the actual Qt widgets and check signal loss/recovery without hardware."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import QApplication, Workspace, STYLE, DEMO

app = QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
window = Workspace(False)
window.source.addItem(DEMO.name, DEMO)
window.connect.setEnabled(True)
window.show()
app.processEvents()
assert window.grab().save("workspace.png")
window.start(DEMO)
try:
    deadline = time.monotonic() + 8
    while window.current is None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert window.current is not None
    window.timer.stop()
    window.feed.stop.set()
    window.feed.join(2)
    assert not window.feed.is_alive()
    window.fx.setCurrentIndex(window.fx.findData("Noir"))
    app.processEvents()
    assert window.grab().save("preview.png")
    frame = window.current
    window.feed.latest = (*frame[:4], time.monotonic() - 3)
    window.tick()
    assert window.current is None and not window.launch.isEnabled()
    assert "НЕТ СИГНАЛА" in window.badge.text()
    window.feed.latest = (*frame[:4], time.monotonic())
    window.tick()
    assert window.launch.isEnabled() and "ТЕСТ" in window.badge.text()
finally:
    window.close()
