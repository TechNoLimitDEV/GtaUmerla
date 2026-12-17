"""Home and device controls for Miami Studio."""
import math

import random
from PySide6.QtCore import Qt, QPointF, QLocale
from PySide6.QtGui import QPainter,QColor,QLinearGradient,QRadialGradient,QPolygonF,QPixmap
from PySide6.QtWidgets import (QWidget,QFrame,QLabel,QPushButton,QComboBox,
    QHBoxLayout,QVBoxLayout,QDialog,QDialogButtonBox,QFormLayout)
import directshow
from studio_style import icon, tool


def tr(en,ru):
    return ru if QLocale().language()==QLocale.Russian else en


def select_mode(parent,device):
    modes=directshow.modes(device)
    if not modes:
        raise RuntimeError(tr("No compatible modes","Нет совместимых режимов"))
    dialog=QDialog(parent)
    dialog.setWindowTitle("DirectShow  /  "+device.name)
    layout=QFormLayout(dialog)
    layout.setContentsMargins(24,24,24,24)
    layout.setSpacing(14)
    size,fmt,rate=QComboBox(),QComboBox(),QComboBox()
    layout.addRow(tr("Resolution","Разрешение"),size)
    layout.addRow(tr("Pixel format","Формат пикселей"),fmt)
    layout.addRow(tr("Frame rate","Частота кадров"),rate)
    for w,h in dict.fromkeys(m[:2] for m in modes):
        size.addItem(f"{w} × {h}",(w,h))
    def rates():
        rate.clear()
        for mode in modes:
            if mode[:2]==size.currentData() and mode[2]==fmt.currentData():
                rate.addItem(f"{10_000_000/mode[3]:.3f} FPS",mode)
    def formats():
        fmt.clear()
        for code in dict.fromkeys(m[2] for m in modes if m[:2]==size.currentData()):
            fmt.addItem(directshow.format_name(code),code)
        rates()
    fmt.currentIndexChanged.connect(rates)
    size.currentIndexChanged.connect(formats)
    formats()
    note=QLabel(tr("Processing up to 1080p. The driver may reject some combinations.",
                   "Обработка до 1080p. Драйвер может отклонить отдельные сочетания."))
    note.setWordWrap(True)
    layout.addRow(note)
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addRow(buttons)
    dialog.setMinimumWidth(410)
    if dialog.exec():
        return rate.currentData()


def landscape(p,w,h,theme):
    rng=random.Random(81)
    top,mid,edge,moon,rock=[
        ("#060c21","#1d4783","#79d8ed","#cbfaff","#051225"),
        ("#200f37","#a03870","#ffac72","#ffe4a6","#1c102e"),
        ("#050f14","#125657","#8bd8aa","#dbffd7","#04151a")][theme]
    sky=QLinearGradient(0,0,0,h*.86)
    for stop,color in [(0,top),(.62,mid),(1,edge)]:
        sky.setColorAt(stop,QColor(color))
    p.fillRect(0,0,w,h,sky)
    p.setPen(Qt.NoPen)
    for i in range(420):
        p.setBrush(QColor(220,240,255,rng.randrange(55,210)))
        p.drawEllipse(QPointF(rng.random()*w,rng.random()*h*.65),rng.uniform(.3,1.3),.8)
    x,y=w*.49,h*.27
    r=min(w,h)*.093
    glow=QRadialGradient(x,y,r*3.6)
    glow.setColorAt(0,QColor(moon))
    glow.setColorAt(1,QColor(145,195,255,0))
    p.fillRect(0,0,w,h,glow)
    p.setBrush(QColor(moon))
    p.drawEllipse(QPointF(x,y),r,r)
    for layer in range(5):
        pts=[QPointF(0,h)]
        color=QColor(rock)
        color.setAlpha(90+layer*40)
        p.setBrush(color)
        for i in range(201):
            t=i/200
            altitude=.55+.091*layer+.069*math.sin(t*11+layer*2)+.035*math.cos(t*31+layer)
            altitude+=.015*math.sin(t*120)+rng.uniform(-.014,.014)
            pts.append(QPointF(t*w,h*altitude))
        pts.append(QPointF(w,h))
        p.drawPolygon(QPolygonF(pts))
        if layer>=3:
            for pt in pts[1:-1]:
                ht=rng.uniform(.018,.087)*h
                p.drawPolygon(QPolygonF([pt+QPointF(-ht*.23,4),pt+QPointF(0,-ht),pt+QPointF(ht*.23,4)]))
    shade=QLinearGradient(0,h*.55,0,h)
    shade.setColorAt(0,QColor(3,6,15,0))
    shade.setColorAt(1,QColor(3,6,15,210))
    p.fillRect(0,0,w,h,shade)


class Home(QWidget):
    def __init__(self,studio,version):
        super().__init__()
        self.studio=studio
        self.cache=None
        layout=QVBoxLayout(self)
        layout.setContentsMargins(36,24,36,24)
        header=QHBoxLayout()
        layout.addLayout(header)
        mark=QLabel()
        mark.setPixmap(icon("logo","#ff965b").pixmap(34,34))
        header.addWidget(mark)
        brand=QLabel("GtaUmerla")
        brand.setStyleSheet("font-size:19px;font-weight:700")
        header.addWidget(brand)
        header.addStretch()
        self.theme=QComboBox()
        self.theme.addItems(["Orbit","Sunset","Boreal"])
        self.theme.setAccessibleName(tr("Appearance","Оформление"))
        header.addWidget(self.theme)

        def button(row,title,fn,glyph=None):
            b=QPushButton(title)
            b.setCursor(Qt.PointingHandCursor)
            if glyph:
                b.setIcon(icon(glyph))
            b.clicked.connect(fn)
            row.addWidget(b)
            return b

        button(header,tr("Studio","В студию"),studio.show_studio,"layers")
        layout.addStretch()
        row=QHBoxLayout()
        layout.addLayout(row)
        hero=QVBoxLayout()
        row.addLayout(hero,1)
        hero.addStretch()
        self.kicker=QLabel("M I A M I     /     V I D E O   S T U D I O")
        hero.addWidget(self.kicker)
        title=QLabel(tr("Your video,\nyour way","Видео в вашем\nстиле"))
        title.setStyleSheet("font-size:50px;font-weight:800;letter-spacing:-2px;color:white")
        hero.addWidget(title)
        hero.addSpacing(18)
        other=QHBoxLayout()
        hero.addLayout(other)
        button(other,tr("Open video","Открыть видео"),studio.open_video,"folder")
        button(other,tr("Demo scene","Демо-сцена"),studio.demo_button.click,"play")
        other.addStretch()
        hero.addStretch()
        panel=QFrame()
        panel.setObjectName("hub")
        panel.setFixedWidth(414)
        row.addWidget(panel)
        box=QVBoxLayout(panel)
        box.setContentsMargins(24,22,24,24)
        box.setSpacing(12)
        caption=QHBoxLayout()
        box.addLayout(caption)
        name=QLabel(tr("Capture card","Карта захвата"))
        name.setStyleSheet("font-size:20px;font-weight:700")
        caption.addWidget(name)
        caption.addStretch()
        self.count=QLabel()
        caption.addWidget(self.count)
        box.addSpacing(4)
        box.addWidget(QLabel(tr("Video input","Видеовход")))
        source=QHBoxLayout()
        box.addLayout(source)
        self.device=QComboBox()
        self.device.setModel(studio.device.model())
        self.device.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.device.setPlaceholderText(tr("No video inputs","Нет источников"))
        self.device.setAccessibleName(tr("Capture device","Карта захвата"))
        self.device.activated.connect(studio.device.setCurrentIndex)
        studio.device.currentIndexChanged.connect(self.device.setCurrentIndex)
        source.addWidget(self.device,1)
        tool(button(source,tr("Refresh","Обновить"),studio.refresh_devices),"refresh")
        box.addWidget(QLabel(tr("Capture format","Формат захвата")))
        self.size_box=QComboBox()
        self.size_box.setModel(studio.input_mode.model())
        self.size_box.setAccessibleName(tr("Capture format","Формат захвата"))
        self.size_box.view().setMinimumWidth(310)
        self.size_box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.size_box.activated.connect(studio.input_mode.setCurrentIndex)
        studio.input_mode.currentIndexChanged.connect(self.size_box.setCurrentIndex)
        box.addWidget(self.size_box)
        opts=QHBoxLayout()
        box.addLayout(opts)
        self.properties=button(opts,tr("Device modes","Режимы карты"),studio.card_modes,"settings")
        button(opts,tr("By name","По имени"),studio.manual_source)
        box.addSpacing(6)
        self.connect_button=button(box,tr("Start capture","Начать захват"),studio.connect_capture)
        self.connect_button.setObjectName("launch")
        self.connect_button.setMinimumHeight(44)
        layout.addStretch()
        footer=QHBoxLayout()
        layout.addLayout(footer)
        footer.addWidget(QLabel("MIAMI STUDIO    /    "+version))
        footer.addStretch()
        footer.addWidget(QLabel("HDMI    /    DIRECTSHOW    /    WEBGPU"))
        self.theme.currentIndexChanged.connect(self.apply_theme)
        self.apply_theme(0)
        self.sync()

    def sync(self):
        n=self.studio.device.count()
        self.device.setCurrentIndex(self.studio.device.currentIndex())
        self.size_box.setCurrentIndex(self.studio.input_mode.currentIndex())
        self.connect_button.setEnabled(n>0)
        self.properties.setEnabled(n>0)
        self.count.setText(tr(f"Found  ·  {n}",f"Найдено  ·  {n}"))
        self.count.setToolTip(self.studio.source_info.text())

    def apply_theme(self,n):
        self.cache=None
        accent=["#85e5ff","#ffb484","#80f0bf"][n]
        self.setStyleSheet("""
        QFrame#hub {background:rgba(19,20,25,245);border:1px solid rgba(210,230,255,40);border-radius:20px}
        QPushButton,QComboBox {background:rgba(42,44,52,230);border:1px solid #41434e;padding:9px 12px;border-radius:8px}
        QPushButton:hover,QComboBox:hover {background:#383942;border-color:white}
        QPushButton#launch {background:ACCENT;color:#102032;font-weight:800;letter-spacing:1px;font-size:15px}
        QPushButton#launch:hover {background:white}
        QPushButton#launch:disabled {background:#374760;color:#a5b7d3}
        """.replace("ACCENT",accent))
        self.count.setStyleSheet("color:"+accent)
        self.kicker.setStyleSheet("font-weight:700;color:"+accent)
        self.update()

    def paintEvent(self,event):
        if self.cache is None or self.cache.size()!=self.size():
            self.cache=QPixmap(self.size())
            p=QPainter(self.cache)
            p.setRenderHint(QPainter.Antialiasing)
            landscape(p,self.width(),self.height(),self.theme.currentIndex())
            shadow=QLinearGradient(0,0,self.width()*.65,0)
            shadow.setColorAt(0,QColor(8,9,14,196))
            shadow.setColorAt(1,QColor(8,9,14,0))
            p.fillRect(self.rect(),shadow)
            p.end()
        painter=QPainter(self)
        painter.drawPixmap(0,0,self.cache)
        painter.end()
