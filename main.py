"""Veyra x PROEKTOR Rework / Windows x64, Qt 6 front end."""

import sys
import threading
import time

import cv2
import numpy as np
from PySide6.QtCore import QSettings, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from capture import Input, discover, frames
from effects import presets
from output import RUNTIME, Presenter
from visual import MINT, WHITE, Stage, icon, logo
from windows_input import Window, projectors, window_frames

BRAND = "Veyra x PROEKTOR Rework"
VERSION = "0.2.0-dev"
DEMO = Input("Тест проектора", "test")
STYLE = """
QWidget { background: #0c0e15; color: #eef0fb; font-family: "Segoe UI"; font-size: 14px; }
QFrame#rail, QFrame#strip { border: 1px solid #252837; background:#151824; border-radius:18px; }
QLabel {background:transparent; border:none;}
QFrame#rule {background:#292c3c; max-height:1px;}
QPushButton, QComboBox {background:#202433; font-weight:600; border:1px solid #303548; border-radius:10px; padding: 0 12px;}
QComboBox {padding-right: 32px; font-weight:500; background:#10131e;}
QPushButton:hover, QComboBox:hover {background:#282e42; border-color:#4f5676;}
QComboBox::drop-down {width:28px; border:none;}
QComboBox::down-arrow {image:none;}
QAbstractItemView {background:#1b1e2c; padding:5px; border:1px solid #373b52; outline:none; selection-background-color:#393553;}
QAbstractItemView::item {min-height:32px; padding-left:5px;}
QPushButton#primary {background:#9bffce; color:#0a1d1b; border:none; font-size:15px; font-weight:700;}
QPushButton#primary:hover {background:#c1ffe0;}
QPushButton#primary:disabled {background:#263e3a; color:#96bdaf;}
QPushButton#input {background:#333050; color:#e4deff; border:1px solid #504873;}
QPushButton#input:hover {background:#4b4276;}
QPushButton#input:disabled {background:#282637; color:#8b899e; border-color:#39384c;}
QPushButton#small {padding:0px;}
QPushButton:focus, QComboBox:focus {border:1px solid #a692fa;}
QComboBox:disabled, QPushButton:disabled {color:#777f99;}
QCheckBox {background:transparent; color:#d7dbec; padding:2px; spacing:8px; border:1px solid transparent; border-radius:4px;}
QCheckBox:focus {border-color:#a692fa;}
QCheckBox::indicator {width:15px; height:15px; border:1px solid #8e93ab; border-radius:4px; background:#10131e;}
QCheckBox::indicator:hover {border-color:#c1ffe0;}
QCheckBox::indicator:checked {background:#9bffce; border-color:#9bffce;}
QScrollArea#controls {background:#0c0e15; border:none;}
QScrollBar:vertical {background:#151824; width:10px;}
QScrollBar::handle:vertical {background:#696180; border-radius:4px; min-height:22px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
QToolTip {color:#eff1fb; background:#232738; padding:6px; border:1px solid #525775;}
"""

# The palette chips also distinguish looks that differ mostly in texture.
LOOKS = {
    "Clear": ("Чёткие детали", "4768aa a5d8ff f9fcff"),
    "Vice": ("Розовый закат", "4d2985 ff5eaf ffc571"),
    "Dusk": ("Сумерки", "161933 635691 df8fa7"),
    "Amber": ("Тёплый свет", "7d3c26 f59646 ffd39a"),
    "Film": ("Киноплёнка", "454553 95786c e0c8a9"),
    "Noir": ("Чёрно-белый", "262936 7a7c86 eff0f1"),
    "Arctic": ("Холодный свет", "244278 559adc cbedff"),
    "Emerald": ("Изумруд", "19353b 358175 8fe698"),
    "Neon": ("Неон", "4a36bf ed59ff 48eaea"),
    "CRT": ("ЭЛТ-монитор", "f05876 64ca92 6099ed"),
    "Shadow": ("Светлые тени", "3d4463 919ebd f2efd6"),
    "Pastel": ("Пастель", "ac92d7 efb5cc f9dbaa"),
    "Desert": ("Песчаные тона", "814634 e2a059 fceab1"),
    "Pulse": ("Контраст", "1b295a 5461da ff8173"),
    "VHS": ("Видеокассета", "4f4769 b586ad a9cbbb"),
    "Glacier": ("Ледник", "497789 a2b7c8 e3fcff"),
}


def chip(palette):
    pix = QPixmap(60, 32)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    for i, c in enumerate(palette.split()):
        p.setBrush(QColor("#" + c))
        p.drawRoundedRect(i * 18, 1, 16, 30, 4, 4)
    p.end()
    return QIcon(pix)


def label(text, px=14, color=WHITE, bold=False, space=0):
    x = QLabel(text)
    x.setTextFormat(Qt.PlainText)
    x.setStyleSheet(
        f"font-size:{px}px;color:{color};font-weight:{700 if bold else 400};letter-spacing:{space}px;"
    )
    return x


def row(*items, gap=10):
    layout = QHBoxLayout()
    layout.setSpacing(gap)
    for item in items:
        if item is None:
            layout.addStretch()
        elif isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)
    return layout


def button(text, glyph, click, style="", height=42, color="#d7dbec"):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setFixedHeight(height)
    b.setObjectName(style)
    if glyph:
        b.setIcon(icon(glyph, color))
        b.setIconSize(QSize(20, 20))
    if style == "small":
        b.setFixedWidth(height)
    b.clicked.connect(click)
    return b


class Choice(QComboBox):
    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(43)
        self.setMaxVisibleItems(12)
        self.setIconSize(QSize(28, 15))
        self.arrow = icon("down")

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        self.arrow.paint(p, self.width() - 32, 10, 22, 22)
        p.end()


def heading(glyph, text, extra=None):
    pic = QLabel()
    pic.setPixmap(icon(glyph, "#b8a8ff").pixmap(19, 19))
    return row(pic, label(text, 16, WHITE, True), None, *([extra] if extra else []))


def divider():
    bar = QFrame()
    bar.setObjectName("rule")
    bar.setFixedHeight(1)
    return bar


def bars(stop):
    colors = np.uint8(
        [
            [220, 220, 220],
            [20, 215, 230],
            [220, 220, 20],
            [30, 190, 20],
            [220, 10, 211],
            [0, 20, 210],
            [210, 28, 5],
            [15, 15, 20],
        ]
    )
    chart = cv2.resize(colors[None, :, :], (1280, 720), interpolation=cv2.INTER_NEAREST)
    chart[490:] = [29, 22, 21]
    cv2.putText(
        chart,
        "GTAPROECTOR   /   TEST SIGNAL",
        (60, 630),
        cv2.FONT_HERSHEY_DUPLEX,
        1.8,
        (230, 230, 230),
        3,
    )
    start = time.monotonic()
    while not stop.is_set():
        frame = chart.copy()
        x = int((time.monotonic() - start) * 200) % 1280
        frame[400:520, x : x + 12] = 255
        yield frame, 30, "Тестовый сигнал", False
        stop.wait(1 / 30)


class Feed(threading.Thread):
    def __init__(self, source):
        super().__init__(daemon=True)
        self.source = source
        self.stop = threading.Event()
        self.status = "Открытие источника…"
        self.latest = None
        self.failure = ""

    def progress(self, s):
        self.status = s
        self.latest = None

    def run(self):
        try:
            if self.source == DEMO:
                stream = bars(self.stop)
            else:
                reader = window_frames if isinstance(self.source, Window) else frames
                stream = reader(self.source, self.stop, self.progress)
            for image, rate, name, dark in stream:
                self.latest = (image, rate, name, dark, time.monotonic())
        except Exception as exc:
            self.failure = str(exc)
        finally:
            if not self.stop.is_set() and not self.failure:
                self.failure = "Источник отключился"


class Workspace(QWidget):
    def __init__(self, scan=True, settings=None):
        super().__init__()
        self.settings = settings if settings is not None else QSettings("GtaUmerla", "PROEKTOR Rework")
        self.setWindowTitle(BRAND + "  /  " + VERSION)
        self.setWindowIcon(logo())
        self.resize(1200, 736)
        self.setMinimumSize(950, 640)
        self.feed = self.current = self.host = self.fallback = None
        self.scanning = None
        self.restart = False
        self.clean_output = False
        self.dark_since = None
        self.samples = 0
        self.sample_time = time.monotonic()
        self.rate = 30
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(18)
        mark = QLabel()
        mark.setPixmap(logo().pixmap(44, 44))
        title = label(BRAND, 19, WHITE, True)
        version = label("v" + VERSION, 12, "#8e93ab", True)
        self.badge = label("●   НЕТ СИГНАЛА", 11, "#abaec4", True, 1)
        helpbtn = button("  Как подключить", "help", self.help, "", 38)
        root.addLayout(row(mark, title, version, None, self.badge, helpbtn, gap=14))
        content = QHBoxLayout()
        content.setSpacing(20)
        root.addLayout(content, 1)
        left = QVBoxLayout()
        left.setSpacing(14)
        content.addLayout(left, 1)
        self.preview = Stage()
        left.addWidget(self.preview, 1)
        info = QFrame()
        info.setObjectName("strip")
        info.setFixedHeight(85)
        stats = QHBoxLayout(info)
        stats.setContentsMargins(22, 12, 22, 12)
        stats.setSpacing(18)
        self.backend, self.resolution, self.freq = [
            label("—", 15, WHITE, True) for _ in range(3)
        ]
        for idx, (key, field) in enumerate(
            zip(
                ["ВИДЕОВХОД", "РАЗРЕШЕНИЕ", "ЧАСТОТА ВХОДА"],
                [self.backend, self.resolution, self.freq],
            )
        ):
            if idx:
                rule = divider()
                rule.setStyleSheet("background:#313646;max-height:34px;")
                rule.setFixedSize(1, 34)
                stats.addWidget(rule)
            col = QVBoxLayout()
            col.setSpacing(5)
            col.addWidget(label(key, 10, "#969db6", True, 1))
            col.addWidget(field)
            stats.addLayout(col, 4 if not idx else 3)
        left.addWidget(info)
        controls = QScrollArea()
        controls.setObjectName("controls")
        controls.setFixedWidth(350)
        controls.setWidgetResizable(True)
        controls.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rail = QFrame()
        rail.setObjectName("rail")
        controls.setWidget(rail)
        content.addWidget(controls)
        self.controls = controls
        stack = QVBoxLayout(rail)
        stack.setContentsMargins(20, 14, 20, 14)
        stack.setSpacing(7)
        self.source = Choice()
        self.refresh = button("", "refresh", self.scan, "small", 33)
        self.refresh.setToolTip("Обновить видеовходы")
        stack.addLayout(heading("screen", "Источник", self.refresh))
        stack.addWidget(self.source)
        self.connect = button(
            "  Подключить", "play", self.toggle, "input", 42, "#dacfff"
        )
        stack.addWidget(self.connect)
        stack.addStretch()
        stack.addWidget(divider())
        stack.addStretch()
        self.fg = Choice()
        for text, mode in [
            ("Без генерации", "off"),
            ("Авто ×2  ·  адаптивный бюджет", "auto"),
            ("Смешивание ×2  ·  самый лёгкий", "blend"),
            ("Панорама ×2  ·  общий сдвиг", "pan"),
            ("Оптический поток ×2  ·  CPU", "flow"),
            ("DLSS FG ×2  ·  RTX 40 / 50", "dlss"),
            ("RTX 20 / 30 ×2  ·  Эксперимент", "compat"),
        ]:
            self.fg.addItem(text, mode)
        self.note = label("", 12, "#a2a9c2")
        self.note.setFixedHeight(34)
        self.note.setWordWrap(True)
        stack.addLayout(heading("bolt", "Генерация кадров"))
        self.fg.setAccessibleName("Метод генерации кадров")
        self.fg_cap = Choice()
        self.fg_cap.setFixedHeight(33)
        self.fg_cap.setAccessibleName("Предел FPS с промежуточными кадрами")
        for cap in (60, 90, 120):
            self.fg_cap.addItem(f"{cap} FPS", cap)
        stack.addWidget(self.fg)
        stack.addLayout(row(label("Предел CPU FG", 12, "#abb1c8"), self.fg_cap))
        stack.addWidget(self.note)
        stack.addStretch()
        stack.addWidget(divider())
        stack.addStretch()
        self.fx = Choice()
        self.folder = button("", "folder", self.open_folder, "small", 33)
        self.folder.setToolTip("Открыть папку с пресетами")
        self.counter = label("", 12, "#a2a9c2")
        stack.addLayout(heading("layers", "ReShade", self.folder))
        self.fx.setAccessibleName("Пресет ReShade")
        self.autoload_fx = QCheckBox("Загружать последний пресет")
        self.autoload_fx.setToolTip("При новом запуске выбранный пресет применится при открытии проектора.")
        self.autoload_fx.setChecked(self.settings.value("reshade/autoload", False, type=bool))
        stack.addWidget(self.fx)
        stack.addWidget(self.autoload_fx)
        stack.addWidget(self.counter)
        stack.addStretch()
        self.launch = button(
            "  Открыть проектор", "expand", self.project, "primary", 52, "#10261f"
        )
        stack.addWidget(self.launch)
        self.ls_button = button("  Lossless Scaling…", "expand", self.lossless_dialog, "", 36)
        self.ls_button.setToolTip("Отдельное окно без эффектов и внутренней генерации кадров")
        stack.addWidget(self.ls_button)
        self.launch.setEnabled(False)
        self.ls_button.setEnabled(False)
        self.connect.setEnabled(False)
        self.status = label(
            "Включите Virtual Webcam в Streamlabs или выберите карту.", 13, "#abb1c8"
        )
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.output_rates = label("", 12, "#abb1c8")
        self.output_rates.setToolTip("Кадры, принятые проектором: исходные + дополнительные. Не частота монитора.")
        footer = row(
            self.status,
            self.output_rates,
            label("F11   На весь экран     /     Esc   Закрыть", 12, "#9097b0"),
        )
        footer.setStretch(0, 1)
        root.addLayout(footer)
        self.reload()
        if self.autoload_fx.isChecked():
            saved = self.settings.value("reshade/preset", "", type=str)
            self.fx.setCurrentIndex(max(0, self.fx.findData(saved)))
        self.fg.currentIndexChanged.connect(self.configure)
        self.fg_cap.currentIndexChanged.connect(self.configure)
        self.fx.currentIndexChanged.connect(self.save_effect_choice)
        self.fx.currentIndexChanged.connect(self.configure)
        self.autoload_fx.toggled.connect(self.save_effect_choice)
        self.configure()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(8)
        if scan:
            self.scan()

    def reload(self):
        old = self.fx.currentData()
        self.fx.blockSignals(True)
        self.fx.clear()
        self.fx.addItem("Без эффектов", "")
        for path in presets(RUNTIME):
            desc, pal = LOOKS.get(path.stem, ("Свой пресет", "b6aec9 bcaaff 94facd"))
            self.fx.addItem(chip(pal), path.stem + "  ·  " + desc, path.stem)
        self.fx.setCurrentIndex(max(0, self.fx.findData(old)))
        self.fx.blockSignals(False)
        self.counter.setText(
            f"Пресеты в папке · {self.fx.count() - 1}     /     Только в проекторе"
        )

    def open_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(RUNTIME / "Presets")))
        self.status.setText(
            "Скопируйте .ini в Presets, файлы .fx в Shaders. Нажмите обновить."
        )

    def save_effect_choice(self, *_):
        self.settings.setValue("reshade/autoload", self.autoload_fx.isChecked())
        self.settings.setValue("reshade/preset", self.fx.currentData() or "")

    def configure(self, *_):
        mode = self.fg.currentData()
        self.fg_cap.setEnabled(mode not in ("off", "dlss", "compat"))
        self.note.setText(
            {
                "off": "Исходные кадры с минимальной задержкой.",
                "dlss": "NVIDIA Streamline и Reflex. Нужен HAGS.\nПри отказе включится интерполяция.",
                "compat": "Неофициальный MFG-Unlocker. При отказе включится интерполяция на CPU.",
                "auto": "Оценивает запас времени. При высокой нагрузке оставляет исходные кадры.",
                "blend": "Дешёвое смешивание. На быстром движении возможны двойные контуры.",
                "pan": "Компенсирует общий сдвиг камеры, не движение каждого объекта.",
                "flow": "Локальное движение на CPU. Требует больше ресурсов.",
            }[mode]
        )
        if self.host and self.current and not self.clean_output:
            self.restart = True
            self.host.cancel()

    def help(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Подключение")
        body = QVBoxLayout(dlg)
        body.setSpacing(16)
        body.setContentsMargins(24, 22, 24, 24)
        for title, desc in [
            (
                "01    Виртуальная камера Streamlabs",
                "В Streamlabs Desktop откройте Settings → Virtual Webcam. При первом запуске нажмите Install Virtual Webcam, затем Start Virtual Webcam. Оставьте сцену открытой. Обновите список здесь и выберите Streamlabs Desktop.",
            ),
            (
                "02    Захват окна",
                "Если камера не появилась, откройте оконный проектор нужной сцены в Streamlabs. Обновите список и выберите «Окно · …». Не сворачивайте это окно.",
            ),
            (
                "03    Прямой вход",
                "Закройте Streamlabs и другие приложения, использующие карту. Обновите список и подключите саму карту.",
            ),
            (
                "Проверка",
                "Если видео нет, включите тестовую таблицу. Она проверяет только вывод, без камеры. Цвет и генерация применяются в окне проектора.",
            ),
        ]:
            body.addWidget(label(title, 16, WHITE, True))
            desc_label = label(desc, 14, "#b2bad1")
            desc_label.setFixedWidth(470)
            desc_label.setWordWrap(True)
            body.addWidget(desc_label)
        body.addWidget(
            button("Показать тестовую таблицу", None, dlg.accept, "primary", 44)
        )
        if dlg.exec():
            self.disconnect()
            self.start(DEMO)

    def scan(self):
        if self.scanning is not None:
            return
        self.reload()
        self.refresh.setEnabled(False)
        self.connect.setEnabled(False)
        self.scanning = []
        self.scan_issues = []

        def run():
            found = []
            try:
                found = discover()
            except Exception as exc:
                self.scan_issues.append(str(exc))
            try:
                found.extend(projectors())
            except Exception as exc:
                self.scan_issues.append(str(exc))
            if not any(
                isinstance(x, Input) and "streamlabs" in x.name.lower() for x in found
            ):
                found.append(
                    Input("Streamlabs Desktop", "manual", [(cv2.CAP_DSHOW, None)])
                )
            self.scanning = found

        threading.Thread(target=run, daemon=True).start()

    def start(self, source):
        self.source.setEnabled(False)
        self.refresh.setEnabled(False)
        self.connect.setEnabled(True)
        self.connect.setText("  Отключить")
        self.connect.setIcon(icon("stop"))
        self.preview.message = "Ищем видеосигнал…"
        self.preview.hint = source.name
        self.preview.update()
        self.feed = Feed(source)
        self.sample_time = time.monotonic()
        self.samples = 0
        self.feed.start()

    def toggle(self):
        if self.feed:
            self.disconnect()
        elif self.source.currentData():
            self.start(self.source.currentData())

    def disconnect(self, why=""):
        self.restart = False
        if self.host:
            self.host.cancel()
        if self.fallback:
            self.fallback.close()
        if self.feed:
            self.feed.stop.set()
        self.feed = self.current = self.dark_since = None
        self.preview.display(None)
        self.preview.message = "Сигнал не получен" if why else "Ожидание сигнала"
        self.preview.hint = (
            "Проверьте сцену Streamlabs или попробуйте захват окна."
            if why
            else "Выберите источник видео и нажмите «Подключить»."
        )
        self.source.setEnabled(True)
        self.connect.setText("  Подключить")
        self.connect.setIcon(icon("play"))
        self.connect.setEnabled(self.source.count() > 0)
        self.refresh.setEnabled(True)
        self.launch.setEnabled(False)
        self.ls_button.setEnabled(False)
        self.output_rates.clear()
        self.badge.setText("●   НЕТ СИГНАЛА")
        self.badge.setStyleSheet("color:#a7afc9;font-weight:700;font-size:11px;")
        for field in (self.backend, self.resolution, self.freq):
            field.setText("—")
        self.status.setText(
            ("Источник недоступен  /  " + why) if why else "Вход отключён"
        )
        self.status.setToolTip(why)

    def project(self):
        if self.host:
            self.restart = False
            self.host.cancel()
        elif self.fallback:
            self.fallback.close()
        else:
            self.open_project()

    def open_project(self, clean=False):
        if not self.current:
            return False
        if self.host:
            if self.clean_output != clean:
                self.clean_output = clean
                self.restart = True
                self.host.cancel()
            return True
        if self.fallback:
            self.fallback.close()
            self.fallback = None
        self.clean_output = clean
        image, rate, _, dark, captured_at = self.current
        self.host = Presenter(
            "off" if clean else self.fg.currentData(),
            "" if clean else self.fx.currentData(),
            image,
            rate,
            max_fps=self.fg_cap.currentData(),
            captured_at=captured_at,
            dark=dark,
        )
        self.host.start()
        self.launch.setText("  Закрыть проектор")
        return True

    def lossless_dialog(self):
        from lossless import launch, suggest_executable

        if not self.current:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Lossless Scaling")
        box = QVBoxLayout(dlg)
        box.setContentsMargins(20, 20, 20, 20)
        box.setSpacing(12)
        tips = label(
            "Выберите установленный Lossless Scaling или запустите через Steam. "
            "В чистом проекторе внутренняя генерация и ReShade выключаются. "
            "Сделайте окно проектора активным и примените горячую клавишу Lossless Scaling.",
            13, "#b2bad1",
        )
        tips.setWordWrap(True)
        box.addWidget(tips)
        dlg.setMinimumWidth(440)
        path = self.settings.value("lossless/executable", "", type=str)
        if not path:
            suggested = suggest_executable()
            path = str(suggested) if suggested else ""
        choice = label(path or "Steam по умолчанию", 12, "#abb1c8")
        choice.setWordWrap(True)
        box.addWidget(choice)

        def browse():
            nonlocal path
            selected, _ = QFileDialog.getOpenFileName(
                dlg, "Выберите LosslessScaling.exe", path, "Lossless Scaling (LosslessScaling.exe)"
            )
            if selected:
                path = selected
                choice.setText(path)
                self.settings.setValue("lossless/executable", path)

        def use_steam():
            nonlocal path
            path = ""
            choice.setText("Steam по умолчанию")
            self.settings.setValue("lossless/executable", "")

        def start_external():
            if not self.current:
                choice.setText("Сигнал потерян. Возобновите захват и попробуйте ещё раз.")
                return
            try:
                launch(path or None)
            except (OSError, ValueError, RuntimeError) as exc:
                choice.setText(f"Не удалось запустить Lossless Scaling: {exc}")
                return
            dlg.accept()

        box.addLayout(row(
            button("Выбрать EXE", "folder", browse, height=34),
            button("Через Steam", None, use_steam, height=34),
        ))
        box.addWidget(button("Открыть только чистое окно", None, dlg.accept, height=36))
        box.addWidget(button("Запустить LS и открыть окно", None, start_external, "primary", 42))
        if dlg.exec():
            self.open_project(clean=True)

    def tick(self):
        if self.scanning:
            old = self.source.currentData()
            self.source.clear()
            for item in self.scanning:
                title = item.name + (" · по имени" if item.key == "manual" else "")
                self.source.addItem(title, item)
                if old and item.key == old.key:
                    self.source.setCurrentIndex(self.source.count() - 1)
            self.scanning = None
            if self.scan_issues:
                self.status.setText(
                    "Часть источников недоступна · " + self.scan_issues[0]
                )
            self.refresh.setEnabled(not self.feed)
            self.connect.setEnabled(True)
        if self.host:
            self.host.watchdog()
            if not self.host.is_alive():
                proj, self.host = self.host, None
                restart, self.restart = self.restart, False
                self.output_rates.clear()
                self.launch.setText("  Открыть проектор")
                if restart and self.current:
                    self.open_project(clean=self.clean_output)
                elif (
                    self.current
                    and proj.error
                    and not proj.closed
                    and not proj.stopping.is_set()
                ):
                    self.fallback = Stage(False)
                    self.fallback.resize(960, 540)
                    self.fallback.display(self.preview.frame)
                    self.fallback.show()
                    self.launch.setText("  Закрыть проектор")
                    self.status.setToolTip(proj.error)
        if self.fallback and not self.fallback.isVisible():
            self.fallback = None
            self.launch.setText("  Открыть проектор")
        if not self.feed:
            return
        if self.feed.failure:
            self.disconnect(self.feed.failure)
            return
        item = self.feed.latest
        now = time.monotonic()
        if item is None or now - item[4] > 2:
            self.status.setText(self.feed.status + "   /   Ожидание кадров…")
            if self.current is not None:
                self.current = self.dark_since = None
                self.preview.message = "Сигнал прерван"
                self.preview.hint = "Ожидаем новые кадры от источника"
                self.preview.display(None)
                self.badge.setText("●   НЕТ СИГНАЛА")
                self.badge.setStyleSheet("color:#ffb07d;font-weight:700;font-size:11px;")
                self.freq.setText("—")
                self.resolution.setText("—")
                self.samples = 0
                self.sample_time = None
            self.launch.setEnabled(bool(self.host or self.fallback))
            self.ls_button.setEnabled(False)
            self.output_rates.clear()
            return
        if item is self.current:
            return
        self.current = item
        image, rate, name, dark, _ = item
        h, w = image.shape[:2]
        image = np.ascontiguousarray(image)
        qimage = QImage(image.data, w, h, image.strides[0], QImage.Format_BGR888).copy()
        self.preview.display(qimage)
        if self.sample_time is None:
            self.sample_time = now
        self.samples += 1
        self.rate = rate
        if now - self.sample_time >= 1:
            self.freq.setText(f"{self.samples / (now - self.sample_time):.1f} FPS")
            self.samples = 0
            self.sample_time = now
        self.backend.setText(name)
        self.resolution.setText(f"{w} × {h}")
        self.launch.setEnabled(True)
        self.ls_button.setEnabled(sys.platform == "win32")
        self.dark_since = (self.dark_since or now) if dark else None
        warning = dark and now - self.dark_since > 1.5
        badge = (
            "●   ЧЁРНЫЙ КАДР"
            if warning
            else "●   ТЕСТ"
            if self.feed.source == DEMO
            else "●   ЕСТЬ СИГНАЛ"
        )
        if badge != self.badge.text():
            self.badge.setText(badge)
            self.badge.setStyleSheet(
                "font-size:11px;font-weight:700;letter-spacing:1px;color:"
                + ("#ffb07d" if warning else MINT)
            )
        text = "Исходное видео   /   " + self.feed.source.name
        if self.host:
            self.host.submit(image, self.rate, captured_at=item[4], dark=dark)
            text = ("Чистый вывод для Lossless Scaling" if self.clean_output else self.host.status)
            if not self.clean_output and self.host.source_fps:
                self.output_rates.setText(f"{self.host.source_fps:.1f} + {self.host.synth_fps:.1f} FPS")
            else:
                self.output_rates.clear()
            if self.host.error:
                text += "   /   Переключение · " + self.host.error
        if self.fallback:
            self.fallback.display(qimage)
            text = (
                "Lossless Scaling · чистый резервный вывод Qt"
                if self.clean_output
                else "Резервный вывод Qt без эффектов. DirectX недоступен."
            )
        if warning:
            text = "Кадры приходят, но экран чёрный. Проверьте сцену или выберите окно Streamlabs."
        self.status.setText(text)
        if not self.fallback:
            self.status.setToolTip(text)

    def closeEvent(self, event):
        self.disconnect()
        if self.host:
            self.host.join(1)
            proc = self.host.proc
            if proc and proc.poll() is None:
                proc.kill()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(logo())
    smoke = "--self-test" in sys.argv
    window = Workspace(not smoke)
    window.show()
    if smoke:
        window.start(DEMO)

        def check_package():
            if not window.current or window.fx.count() < 17:
                app.exit(3)
                return
            if sys.platform != "win32":
                app.exit(0)
                return
            try:
                import av
                import windows_capture
                import cv2_enumerate_cameras
                import directshow

                directshow.load()
                if "dshow" not in av.formats_available:
                    app.exit(4)
                    return
            except Exception:
                app.exit(5)
                return
            window.fx.blockSignals(True)
            window.fx.setCurrentIndex(window.fx.findData("Noir"))
            window.fx.blockSignals(False)
            window.project()

            def verify():
                host = window.host
                ok = (
                    host
                    and not host.error
                    and "Noir" in host.status
                    and host.is_alive()
                )
                window.disconnect()
                if host:
                    host.join(2)
                app.exit(0 if ok else 6)

            QTimer.singleShot(4000, verify)

        QTimer.singleShot(1300, check_package)
    sys.exit(app.exec())
