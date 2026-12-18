"""Vector artwork for the empty stage, branding and control icons."""

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

MINT = "#9bffce"
WHITE = "#f2f4ff"


def font(px, bold=False, family="Segoe UI", spaced=0):
    f = QFont(family)
    f.setPixelSize(px)
    f.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spaced)
    return f


def poly(points):
    return QPolygonF([QPointF(*p) for p in points])


def logo():
    pix = QPixmap(96, 96)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(MINT))
    p.drawPolygon(
        poly(
            [
                (2, 76),
                (36, 12),
                (90, 12),
                (66, 57),
                (41, 57),
                (50, 40),
                (57, 40),
                (63, 29),
                (46, 29),
                (21, 76),
            ]
        )
    )
    p.setBrush(QColor("#a99aff"))
    p.drawPolygon(poly([(30, 76), (37, 63), (63, 63), (56, 76)]))
    p.end()
    return QIcon(pix)


def icon(name, color="#bec2d2"):
    pix = QPixmap(48, 48)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    p.setPen(QPen(QColor(color), 1.75, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

    def path(*points):
        p.drawPolyline(poly(points))

    if name == "refresh":
        p.drawArc(QRectF(4, 4, 16, 16), 45 * 16, 275 * 16)
        path((19, 3), (19, 7), (15, 7))
    elif name == "screen":
        p.drawRoundedRect(QRectF(2.5, 4, 19, 13), 2, 2)
        path((8, 21), (16, 21))
        path((12, 17), (12, 21))
    elif name == "layers":
        path((2, 8), (12, 3), (22, 8), (12, 13), (2, 8))
        for y in (12, 16):
            path((3, y), (12, y + 4.5), (21, y))
    elif name == "folder":
        path((3, 19), (3, 5), (9, 5), (12, 8), (21, 8), (21, 19), (3, 19))
    elif name == "bolt":
        path((14, 2), (4, 14), (11, 14), (10, 22), (20, 9), (13, 9), (14, 2))
    elif name == "help":
        p.drawEllipse(QRectF(3, 3, 18, 18))
        p.drawArc(QRectF(9, 7, 6, 6), 180 * 16, -270 * 16)
        path((12, 13), (12, 14))
        p.drawPoint(12, 17)
    elif name == "play":
        p.setBrush(QColor(color))
        p.drawPolygon(poly([(7, 5), (19, 12), (7, 19)]))
    elif name == "stop":
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(6, 6, 12, 12), 2, 2)
    elif name == "expand":
        for i in range(4):
            path((3, 9), (3, 3), (9, 3))
            p.translate(24, 0)
            p.rotate(90)
    elif name == "down":
        path((7, 10), (12, 15), (17, 10))
    p.end()
    return QIcon(pix)


def sunset():
    # Draw once at design resolution. The stage caches this until the first frame.
    img = QImage(1600, 1000, QImage.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    r = random.Random(354)

    def gradient(y, h, *stops):
        g = QLinearGradient(0, y, 0, y + h)
        for t, c in stops:
            g.setColorAt(t, QColor(c))
        return g

    def fill(shape, color):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawPolygon(poly(shape))

    p.fillRect(
        0,
        0,
        800,
        500,
        gradient(
            0,
            500,
            (0, "#111531"),
            (0.25, "#46367c"),
            (0.46, "#c45d98"),
            (0.61, "#ffb283"),
            (0.64, "#995393"),
            (0.85, "#211934"),
            (1, "#0d1120"),
        ),
    )
    glow = QRadialGradient(440, 267, 255)
    glow.setColorAt(0, QColor("#ff9d61"))
    glow.setColorAt(0.62, QColor("#49ff705c"))
    glow.setColorAt(1, QColor("#00ff62af"))
    p.fillRect(0, 0, 800, 320, glow)
    for _ in range(220):
        x, y = r.uniform(0, 800), r.uniform(0, 197)
        c = QColor("#f0e2ff")
        c.setAlpha(r.randint(38, 180))
        p.setPen(QPen(c, r.uniform(0.5, 1.8)))
        p.drawPoint(QPointF(x, y))
    p.setPen(Qt.NoPen)
    p.setBrush(gradient(132, 157, (0, "#fff5b0"), (0.58, "#ffba80"), (1, "#ff7680")))
    clip = QPainterPath()
    clip.addRect(340, 120, 200, 94)
    for i in range(7):
        clip.addRect(340, 216 + i * 11, 200, 9 - i)
    p.setClipPath(clip)
    p.drawEllipse(QPointF(439, 213), 79, 79)
    p.setClipping(False)
    for i in range(43):
        x, y = r.uniform(0, 800), r.uniform(153, 277)
        w = r.uniform(18, 175)
        fill(
            [(x - w, y), (x, y - r.uniform(1, 3)), (x + w * 0.15, y + 0.5)], "#28ffd3bc"
        )
    # Layered coastline and skyline
    for level, color in enumerate(["#95619e", "#714e94", "#493975", "#292750"]):
        pts = [(0, 311)]
        for x in range(0, 820, 18):
            y = (
                258
                + level * 14
                + 18 * math.sin(x / 69 + level)
                + 13 * math.cos(x / 27 + level)
                + r.uniform(-7, 7)
            )
            y -= max(0, abs(422 - x) - 160) * 0.32
            pts.append((x, min(y, 307)))
        fill(pts + [(800, 311)], color)
    for x in range(107, 736, 8):
        y = int(303 - (18 + 39 * math.sin(x / 100) ** 6) * r.random())
        if 353 < x < 505:
            y = max(y, 292)
        p.fillRect(x, y, 9, 310 - y, QColor("#322758"))
        if x % 3 == 0:
            p.fillRect(x + 4, y - 8, 1, 8, QColor("#322758"))
        for wy in range(y + 4, 307, 4):
            if r.random() < 0.54:
                p.fillRect(x + 2, wy, 3, 1, QColor("#df88a0"))
    p.fillRect(
        0,
        309,
        800,
        191,
        gradient(
            309,
            191,
            (0, "#ed839f"),
            (0.18, "#8a539d"),
            (0.55, "#463576"),
            (1, "#201934"),
        ),
    )
    for _ in range(800):
        y = r.uniform(310, 500)
        x = r.uniform(0, 800)
        c = r.choice(["#55433676", "#65664493", "#44ffb6ab"])
        if abs(x - 440) < r.uniform(20, 50) + (y - 310) * 0.48:
            c = r.choice(["#aaffe09c", "#b4ff9b83", "#7aff75a5"])
        p.fillRect(QRectF(x, y, r.uniform(4, 38), r.uniform(0.35, 2)), QColor(c))
    fill(
        [
            (0, 219),
            (76, 251),
            (173, 285),
            (263, 298),
            (331, 312),
            (130, 320),
            (27, 338),
            (0, 340),
        ],
        "#211c41",
    )
    fill([(800, 231), (664, 276), (609, 298), (523, 310), (800, 319)], "#211b3f")

    def palm(x, y, scale, flip):
        p.save()
        p.translate(x, y)
        p.scale(scale * flip, scale)
        ink = "#111328"
        trunk = QPainterPath()
        trunk.moveTo(0, 0)
        trunk.quadTo(33, -152, 14, -259)
        trunk.lineTo(9, -259)
        trunk.quadTo(21, -138, -19, 0)
        p.fillPath(trunk, QColor(ink))
        p.translate(11, -256)
        for angle in (-170, -145, -120, -97, -70, -44, -21, 6, 28, 55, 96, 132, 165):
            p.save()
            p.rotate(angle)
            length = r.uniform(64, 133) if angle > -80 else r.uniform(44, 100)
            pts = []
            for j in range(22):
                t = j / 21
                pts.append(
                    (
                        t * length,
                        (t * t * 49 - 31 * t)
                        - math.sin(t * math.pi) * r.uniform(3, 10),
                    )
                )
            for j in range(21, -1, -1):
                t = j / 21
                f = math.sin(t * math.pi)
                pts.append((t * length, (t * t * 49 - 31 * t) + f * 3))
                pts.append(
                    (t * length + 10 * f, (t * t * 49 - 31 * t) + f * r.uniform(11, 26))
                )
            fill(pts, ink)
            p.restore()
        p.restore()

    palm(750, 420, 1.18, -1)
    palm(667, 372, 0.62, -1)
    palm(65, 412, 1.3, 1)
    palm(151, 385, 0.71, 1)
    fill(
        [
            (0, 314),
            (134, 351),
            (281, 388),
            (389, 422),
            (598, 379),
            (694, 343),
            (800, 332),
            (800, 500),
            (0, 500),
        ],
        "#0e1123",
    )
    p.fillRect(
        0,
        308,
        800,
        192,
        gradient(308, 192, (0, "#000d101c"), (0.57, "#c70d101c"), (1, "#fd0d101c")),
    )
    p.end()
    return img


class Stage(QWidget):
    def __init__(self, preview=True):
        super().__init__()
        self.art = sunset() if preview else None
        self.frame = None
        self.message = "Ожидание сигнала"
        self.hint = "Подключите виртуальную камеру Streamlabs или карту захвата."
        self.setMinimumSize(320, 180)
        self.setWindowTitle(
            "GTAPROECTOR   /   Qt    ·    F11  На весь экран    ·    Esc  Закрыть"
        )

    def display(self, frame):
        self.frame = frame
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        area = QRectF(self.rect())
        if self.art is not None:
            clip = QPainterPath()
            clip.addRoundedRect(area, 18, 18)
            p.setClipPath(clip)
        p.fillRect(area, QColor("#030409"))
        if self.frame is not None:
            size = self.frame.size().scaled(self.size(), Qt.KeepAspectRatio)
            p.drawImage(
                QRectF(
                    (self.width() - size.width()) / 2,
                    (self.height() - size.height()) / 2,
                    size.width(),
                    size.height(),
                ),
                self.frame,
            )
        elif self.art is not None:
            p.drawImage(area, self.art)
            p.setFont(font(24, True))
            p.setPen(QColor(WHITE))
            p.drawText(28, self.height() - 59, self.message)
            p.setFont(font(14))
            p.setPen(QColor("#c2c7d8"))
            p.drawText(
                28,
                self.height() - 29,
                p.fontMetrics().elidedText(self.hint, Qt.ElideRight, self.width() - 52),
            )
        p.end()

    def mouseDoubleClickEvent(self, event):
        if self.art is None:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        if event.key() == Qt.Key_F11:
            self.mouseDoubleClickEvent(event)
