"""Run the real Veyra controls with a deterministic bridge and no Steam or GPU."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QML_DISABLE_DISK_CACHE", "1")
from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PySide6.QtQuick import QQuickWindow

app = QGuiApplication([])
engine = QQmlApplicationEngine()
qml = Path(__file__).resolve().parents[1] / "qml"
engine.addImportPath(str(qml))
engine.loadData(b"""
import QtQuick
import QtQuick.Layouts
import Veyra 1.0
Window {
    width: 360; height: 390; visible: true; color: "#111114"
    property string page: "pro"
    function goPage(p) { page = p }
    property QtObject veyra: QtObject {
        objectName: "bridge"
        property string uiLanguage: "ru"
        property bool fgEnabled: true
        property bool fgActive: true
        property bool hasSource: false
        property bool applying: false
        property int selected: 0
        property int status: 0
        property bool steam: false
        function fxPreset() { return selected }
        function fxState() { return status }
        function setFxPreset(index) { selected = index }
        function fxPresets() { return ["Off", "Amber", "Noir"] }
        function launchLosslessScaling() { return steam }
    }
    ColumnLayout {
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
        FxOutput {}
    }
}
""", QUrl.fromLocalFile(str(qml.parent / "fx" / "Smoke.qml")))
assert engine.rootObjects(), "Failed to load FxOutput"
win = engine.rootObjects()[0]
assert isinstance(win, QQuickWindow)
def find(name):
    obj = win.findChild(QObject, name)
    assert obj is not None, name
    return obj
bridge, panel, preset, steam, cinema = map(find, ("bridge", "fx-output", "fx-reshade", "fx-steam", "fx-cinema"))
QTest.qWait(100)
assert not cinema.property("enabled")
assert preset.property("enabled")
preset.picked.emit("2")
assert bridge.property("selected") == 2 and preset.property("value") == "Noir"
bridge.setProperty("status", 2)
QTest.qWait(310)
assert panel.property("effectState") == 2
steam.clicked.emit()
assert panel.property("steamError")
bridge.setProperty("steam", True)
steam.clicked.emit()
assert not panel.property("steamError")
bridge.setProperty("hasSource", True)
assert cinema.property("enabled")
cinema.clicked.emit()
assert not bridge.property("fgEnabled") and not cinema.property("enabled")
assert win.property("page") == "pro"
bridge.setProperty("fgActive", False)
assert cinema.property("enabled")
cinema.clicked.emit()
assert win.property("page") == "min"
for language in ("en", "ru"):
    bridge.setProperty("uiLanguage", language)
    for width in (320, 440):
        win.setWidth(width)
        QTest.qWait(80)
        assert 120 < panel.height() < win.height() - 15
        assert cinema.property("text") == ("Cinema mode" if language == "en" else "Кинорежим")
        if "--screens" in sys.argv:
            assert win.grabWindow().save(f"fx-{language}-{width}.png")
print("PASS: ReShade selection, live status, Steam error recovery, FG guard, cinema and layout")
win.close()
