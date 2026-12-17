"""Shared controls for the start screen and video workspace."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QFrame, QWidget

PATHS = {
    'logo': 'M19 6a9 9 0 1 0 1.5 9V12H12M16 16h-4',
    'video': 'M3 5h13v14H3z M16 10l5-3v10l-5-3',
    'folder': 'M3 6V4h7l3 3h8v12H3z M3 10h18',
    'play': 'M6 4l13 8-13 8z',
    'refresh': 'M20 11a8 8 0 1 0-2 6M20 4v7h-7',
    'settings': 'M3 7h5m4 0h9M3 17h10m4 0h4M8 5h4v4H8zM13 15h4v4h-4z',
    'snap': 'M3 7h5l2-3h4l2 3h5v13H3z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
    'expand': 'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',
    'stop': 'M5 5h14v14H5z',
    'layers': 'M2 8l10-5 10 5-10 5z M2 12l10 5 10-5M2 16l10 5 10-5',
    'down': 'M6 9l6 6 6-6',
    'right': 'M9 6l6 6-6 6',
    'spark': 'M10 3l2 7 7 2-7 2-2 7-2-7-6-2 6-2zM19 2v6m-3-3h6',
    'pulse': 'M2 12h5l3-8 4 16 3-8h5',
}


def icon(name, color="#e6e6eb"):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="48" height="48">'
           f'<path d="{PATHS[name]}" stroke="{color}" fill="none" stroke-width="1.8" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    pixmap = QPixmap()
    pixmap.loadFromData(svg.encode(), "SVG")
    return QIcon(pixmap)


def tool(button, name):
    label = button.text()
    button.setToolTip(label)
    button.setAccessibleName(label)
    button.setText("")
    button.setIcon(icon(name))
    button.setFixedSize(34, 32)


def section(parent, title, glyph="layers"):
    frame = QFrame()
    frame.setObjectName("panel")
    parent.addWidget(frame)
    box = QVBoxLayout(frame)
    box.setContentsMargins(10, 6, 10, 8)
    box.setSpacing(2)
    header = QPushButton(title)
    header.setObjectName("fold")
    header.setCheckable(True)
    header.setCursor(Qt.PointingHandCursor)
    header.setIcon(icon(glyph, "#ff9b62"))
    header.setIconSize(QSize(18, 18))
    arrow = QPushButton(header)
    arrow.setObjectName("chevron")
    arrow.setAttribute(Qt.WA_TransparentForMouseEvents)
    arrow.setFocusPolicy(Qt.NoFocus)
    line = QVBoxLayout(header)
    line.setContentsMargins(0, 0, 0, 0)
    line.addWidget(arrow, 0, Qt.AlignRight)
    box.addWidget(header)
    content = QWidget()
    body = QVBoxLayout(content)
    body.setContentsMargins(3, 4, 3, 5)
    body.setSpacing(8)
    box.addWidget(content)
    header.toggled.connect(content.setVisible)
    header.toggled.connect(lambda opened: arrow.setIcon(icon("down" if opened else "right", "#9799a6")))
    header.setChecked(True)
    return body


STUDIO_STYLE = """
QMainWindow,QDialog,QWidget#studio {background:#0d0e11}
QWidget {color:#efeff2;font-family:"Segoe UI","DejaVu Sans";font-size:12px}
QScrollArea, QScrollArea > QWidget > QWidget, QTabWidget, QStackedWidget, QLabel {background:transparent}
QLabel#edition {color:#94969f;font-size:11px;letter-spacing:1px;font-weight:600}
QLabel#signal {color:#b5b6bf;background:#212228;border-radius:6px;padding:6px;font-weight:600}
QToolTip {background:#272830;color:white;border:1px solid #484953}
QFrame#panel {background:#18191e;border:1px solid #26272e;border-radius:12px}
QLabel#muted {color:#acafbb}
QLabel#section {font-weight:600;font-size:13px;color:#ededf2}
QLabel#metricValue {font-weight:600;font-size:16px;color:#ecedf3}
QLabel#number {background:#2b2c33;border-radius:5px;padding:3px;color:#ffaf83;font-weight:600}
QPushButton, QComboBox, QSpinBox, QLineEdit {background:#24252c;border:1px solid #303138;border-radius:7px;padding:6px 8px;min-height:16px}
QPushButton[preset="true"] {text-align:left;padding:6px;font-weight:600}
QComboBox QAbstractItemView {background:#202127;selection-background-color:#49414a;outline:0}
QPushButton:hover, QComboBox:hover, QSpinBox:hover {background:#33343c;border-color:#51525e}
QPushButton:checked {color:#ffb282;background:#392a24;border-color:#67402c}
QPushButton#primary {background:#ff9759;border-color:#ff9759;color:#1f120a;font-weight:700}
QPushButton#primary:hover {background:#ffb589}
QPushButton:focus, QComboBox:focus, QSpinBox:focus {border-color:#ffac7c}
QPushButton:pressed, QPushButton#primary:pressed {background:#593921;color:white}
QPushButton#primary:disabled, QPushButton:disabled,QComboBox:disabled {color:#81828b;background:#191a20;border-color:#26272e}
QPushButton#fold,QPushButton#chevron {text-align:left;background:transparent;color:#f5f5fa;border:none;font-size:13px;font-weight:600;padding:5px 3px}
QPushButton#fold:hover,QPushButton#fold:focus {background:#24252c}
QPushButton#segment {background:#202126;border:0;color:#aaadb9;padding:6px}
QPushButton#segment:hover,QPushButton#segment:focus {background:#303138;color:white}
QPushButton#segment:checked {color:#fff;background:#393b43;font-weight:600}
QTabWidget::pane, QScrollArea {border:0}
QTabBar::tab {color:#abadb9;padding:8px 5px;margin:0 1px;font-weight:600;border-radius:7px}
QTabBar::tab:hover {color:white;background:#212228}
QTabBar::tab:selected {color:#fff;background:#31323b}
QCheckBox {spacing:8px}
QSlider::groove:horizontal {height:4px;background:#393b44;border-radius:2px}
QSlider::sub-page:horizontal {background:#ff9759;border-radius:2px}
QSlider::handle:horizontal {background:#fff;width:12px;margin:-4px 0;border-radius:6px}
QSlider::handle:horizontal:focus {background:#ffc199}
QSlider::sub-page:horizontal:disabled,QSlider::handle:horizontal:disabled {background:#53545d}
QScrollBar:vertical {background:transparent;width:6px}
QScrollBar::handle:vertical {background:#434550;border-radius:3px;min-height:30px}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0}
"""
