"""Home and device controls for Miami Studio."""
import math

import random
from PySide6.QtCore import Qt, QPointF, QLocale
from PySide6.QtGui import QPainter,QColor,QLinearGradient,QRadialGradient,QPolygonF,QPixmap
from PySide6.QtWidgets import (QWidget,QFrame,QLabel,QPushButton,QComboBox,
    QHBoxLayout,QVBoxLayout,QDialog,QDialogButtonBox,QFormLayout)
import directshow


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
    x,y=w*(.78 if theme!=2 else .24),h*.34
    r=min(w,h)*.105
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
    def __init__(self,studio):
        super().__init__()
        self.studio=studio
        self.cache=None
        layout=QVBoxLayout(self)
        layout.setContentsMargins(32,22,32,24)
        header=QHBoxLayout()
        layout.addLayout(header)
        brand=QLabel("◈   G T A U M E R L A")
        brand.setStyleSheet("font-size:16px;font-weight:800")
        header.addWidget(brand)
        header.addStretch()
        self.theme=QComboBox()
        self.theme.addItems(["Orbit","Sunset","Boreal"])
        self.theme.setAccessibleName(tr("Appearance","Оформление"))
        header.addWidget(self.theme)
        def button(row,title,fn):
            b=QPushButton(title)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            row.addWidget(b)
            return b
        button(header,tr("Open studio  →","В студию  →"),studio.show_studio)
        layout.addStretch(3)
        row=QHBoxLayout()
        layout.addLayout(row)
        self.left=QWidget()
        self.right=QWidget()
        row.addWidget(self.left)
        center=QVBoxLayout()
        row.addLayout(center)
        self.row=row
        title=QLabel("MIAMI")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:63px;font-weight:900;letter-spacing:9px;color:white")
        center.addWidget(title)
        tag=QLabel("V I D E O    S T U D I O     /     0 7")
        tag.setStyleSheet("font-size:12px;font-weight:700;letter-spacing:2px;color:#d6efff")
        tag.setAlignment(Qt.AlignCenter)
        center.addWidget(tag)
        center.addSpacing(18)
        panel=QFrame()
        panel.setObjectName("hub")
        panel.setFixedWidth(464)
        center.addWidget(panel)
        box=QVBoxLayout(panel)
        box.setContentsMargins(22,19,22,21)
        box.setSpacing(12)
        caption=QHBoxLayout()
        box.addLayout(caption)
        caption.addWidget(QLabel(tr("Capture device","Карта захвата")))
        caption.addStretch()
        self.count=QLabel()
        caption.addWidget(self.count)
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
        button(source,tr("Refresh","Обновить"),studio.refresh_devices)
        opts=QHBoxLayout()
        box.addLayout(opts)
        self.size_box=QComboBox()
        self.size_box.setModel(studio.input_mode.model())
        self.size_box.view().setMinimumWidth(310)
        self.size_box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.size_box.activated.connect(studio.input_mode.setCurrentIndex)
        studio.input_mode.currentIndexChanged.connect(self.size_box.setCurrentIndex)
        opts.addWidget(self.size_box,1)
        self.properties=button(opts,tr("Device modes","Режимы карты"),studio.card_modes)
        button(opts,tr("By name","По имени"),studio.manual_source)
        self.connect_button=button(box,tr("START CAPTURE","НАЧАТЬ ЗАХВАТ"),studio.connect_capture)
        self.connect_button.setObjectName("launch")
        self.connect_button.setMinimumHeight(48)
        other=QHBoxLayout()
        box.addLayout(other)
        button(other,tr("Open video","Открыть видео"),studio.open_video)
        button(other,tr("Demo scene","Демо-сцена"),studio.demo_button.click)
        row.addWidget(self.right)
        layout.addStretch(4)
        footer=QHBoxLayout()
        layout.addLayout(footer)
        footer.addWidget(QLabel("MIAMI STUDIO    /    0.7.0 BETA"))
        footer.addStretch()
        footer.addWidget(QLabel("HDMI    •    DIRECTSHOW    •    WEBGPU"))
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
        self.row.setStretch(0,[1,1,4][n])
        self.row.setStretch(2,[1,4,1][n])
        accent=["#85e5ff","#ffb484","#80f0bf"][n]
        self.setStyleSheet("""
        QFrame#hub {background:rgba(8,14,30,225);border:1px solid rgba(210,230,255,60);border-radius:20px}
        QPushButton,QComboBox {background:rgba(38,50,75,210);border:1px solid #43516a;padding:9px 12px;border-radius:8px}
        QPushButton:hover,QComboBox:hover {background:#394e72;border-color:white}
        QPushButton#launch {background:ACCENT;color:#102032;font-weight:800;letter-spacing:1px;font-size:15px}
        QPushButton#launch:hover {background:white}
        QPushButton#launch:disabled {background:#374760;color:#a5b7d3}
        """.replace("ACCENT",accent))
        self.count.setStyleSheet("color:"+accent)
        self.update()

    def paintEvent(self,event):
        if self.cache is None or self.cache.size()!=self.size():
            self.cache=QPixmap(self.size())
            p=QPainter(self.cache)
            p.setRenderHint(QPainter.Antialiasing)
            landscape(p,self.width(),self.height(),self.theme.currentIndex())
            p.end()
        painter=QPainter(self)
        painter.drawPixmap(0,0,self.cache)
        painter.end()
