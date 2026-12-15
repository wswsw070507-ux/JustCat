"""A short writing action drawn over the original cat sprite."""

from math import cos, hypot, pi, radians, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from sprites import tone

DURATION = 6.2
FIRST_LINE = (
    (108, 165), (110, 162), (113, 164), (115, 161), (117, 163),
    (120, 160), (122, 161), (124, 164), (128, 162), (131, 158),
    (133, 159), (132, 161), (135, 161), (138, 158), (140, 160),
    (143, 158), (148, 157),
)
SECOND_LINE = (
    (113, 178), (116, 175), (118, 176), (119, 179), (123, 175),
    (126, 175), (128, 173), (130, 175), (134, 176), (137, 172),
    (141, 172), (143, 174), (147, 171), (151, 172), (155, 169),
)
EDGE = QColor("#262329")
PAW_EDGE = QColor("#121212")
INK = QColor("#3b3141")
PAPER = QColor("#faf4e5")
FEATHER = QColor("#fffefd")
GUIDE = QColor("#dcd1bd")


def phase(t, start, end):
    return max(0.0, min(1.0, (t - start) / (end - start)))


def ease(t):
    return t * t * (3 - 2 * t)


def pen(color, width):
    return QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def partial_line(points, progress):
    """Return the ink drawn so far and its exact pen-tip position."""
    position = progress * (len(points) - 1)
    index = min(int(position), len(points) - 2)
    fraction = position - index
    a, b = points[index:index + 2]
    tip = QPointF(a[0] + (b[0] - a[0]) * fraction,
                  a[1] + (b[1] - a[1]) * fraction)
    line = QPainterPath(QPointF(*points[0]))
    for point in points[1:index + 1]:
        line.lineTo(*point)
    line.lineTo(tip)
    return line, tip


def tip_on_page(elapsed):
    first, tip1 = partial_line(FIRST_LINE, phase(elapsed, 0.97, 2.65))
    second, tip2 = partial_line(SECOND_LINE, phase(elapsed, 3.05, 4.55))
    if elapsed < 0.97:
        tip1 -= QPointF(0, 15 * (1 - ease(phase(elapsed, 0.48, 0.97))))
    if elapsed < 3.05:
        travel = ease(phase(elapsed, 2.65, 3.05))
        point = tip1 * (1 - travel) + tip2 * travel
        point -= QPointF(0, 12 * sin(pi * travel))
    else:
        point = tip2 - QPointF(0, 13 * ease(phase(elapsed, 4.55, 4.90)))
    return point, first, second


def paint_paper(painter: QPainter, first, second):
    sheet = QPainterPath(QPointF(93, 152))
    sheet.quadTo(124, 149, 160, 145)
    sheet.lineTo(181, 178)
    sheet.quadTo(183, 181, 175, 184)
    sheet.lineTo(112, 195)
    sheet.quadTo(108, 195, 106, 191)
    sheet.lineTo(91, 156)
    sheet.quadTo(90, 153, 93, 152)
    sheet.closeSubpath()
    painter.fillPath(sheet.translated(0, 2.3), QColor(28, 24, 26, 52))
    painter.fillPath(sheet, PAPER)
    painter.strokePath(sheet, pen(EDGE, 2.6))
    painter.setPen(pen(GUIDE, 0.9))
    for x1, y1, x2, y2 in ((102, 164, 160, 155), (108, 177, 166, 168),
                           (114, 189, 173, 179)):
        painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    painter.strokePath(first, pen(INK, 1.95))
    painter.strokePath(second, pen(INK, 1.95))


def paint_quill(painter, point, angle):
    painter.save()
    painter.translate(point)
    painter.rotate(angle)
    shaft = QPainterPath(QPointF(0, 0))
    shaft.cubicTo(-0.6, -15, -0.2, -41, 2.3, -61)
    painter.strokePath(shaft, pen(EDGE, 2.6))
    painter.strokePath(shaft, pen(QColor("#e6ddd0"), 1.15))

    vane = QPainterPath(QPointF(0, -15))
    vane.cubicTo(-8, -24, -10, -36, -7, -46)
    vane.lineTo(-5, -42)
    vane.cubicTo(-5.8, -51, -2.1, -59, 2.3, -63)
    vane.cubicTo(6.8, -57, 12.7, -46, 9.7, -36)
    vane.lineTo(7, -38)
    vane.cubicTo(8.6, -28, 5, -21, 0, -15)
    vane.closeSubpath()
    painter.fillPath(vane, FEATHER)
    painter.strokePath(vane, pen(EDGE, 2.0))

    spine = QPainterPath(QPointF(0, -16))
    spine.cubicTo(0, -25, 0.2, -46, 2.1, -61)
    painter.strokePath(spine, pen(QColor("#a9a2a4"), 1.15))
    painter.setPen(pen(QColor("#c3bdbf"), 0.85))
    for x1, y1, x2, y2 in ((0, -25, -6.1, -32), (0.6, -34, 6.7, -43),
                           (1, -43, -4.3, -51), (1.6, -50, 4, -55)):
        painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    painter.restore()


def paint_paw(painter, shoulder, grip, fur):
    """Keep the short foreleg behind a rounded, atlas-sized paw."""
    distance = hypot(grip.x() - shoulder.x(), grip.y() - shoulder.y())
    if distance > 16:
        arm = QPainterPath(shoulder)
        arm.quadTo((shoulder.x() + grip.x()) / 2, shoulder.y() + 4, grip.x(), grip.y())
        painter.save()
        painter.setOpacity(painter.opacity() * ease(phase(distance, 16, 24)))
        painter.strokePath(arm, pen(PAW_EDGE, 22))
        painter.strokePath(arm, pen(fur, 15))
        painter.restore()

    painter.save()
    painter.translate(grip)
    paw = QPainterPath(QPointF(-12.3, -1.5))
    paw.cubicTo(-12.0, -8.1, -6.1, -12, 0.7, -11.9)
    paw.cubicTo(7.3, -11.7, 12.6, -7.2, 12.5, -0.5)
    paw.cubicTo(12.5, 5.8, 8.2, 10.9, 1.1, 11.2)
    paw.cubicTo(-6.7, 11.5, -12.6, 5.4, -12.3, -1.5)
    paw.closeSubpath()
    painter.fillPath(paw, fur)
    painter.strokePath(paw, pen(PAW_EDGE, 3.8))
    painter.restore()


def cat_frame(elapsed):
    if elapsed < 0.32 or elapsed >= 5.9:
        return "idle", 0
    if 4.97 <= elapsed < 5.09:
        return "idle", 2
    return "look", 8


def paint(painter, rect, cat, elapsed, memory):
    setup = ease(phase(elapsed, 0.05, 0.63)) * (1 - ease(phase(elapsed, 5.57, DURATION)))
    tip, first, second = tip_on_page(elapsed)
    reach = (tip.x() - FIRST_LINE[0][0]) * 0.41
    cat_x = (-13 + reach) * setup
    nod = 1.25 * setup * sin(elapsed * 5.8)
    painter.save()
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.translate(rect.topLeft())
    painter.scale(rect.width() / 192, rect.height() / 208)
    painter.drawPixmap(QRectF(cat_x, nod, 192, 208), cat, QRectF(cat.rect()))

    if setup > 0.01:
        angle = 18 + 4 * sin(11 * elapsed)
        painter.setOpacity(setup)
        painter.translate(7 * (1 - setup), 7 * (1 - setup))
        paint_paper(painter, first, second)

        # Draw the paw over the shaft where it grips the pen.
        grip_dist = 22.0
        grip = tip + QPointF(grip_dist * sin(radians(angle)),
                             -grip_dist * cos(radians(angle)))
        factor, lift = tone(memory)
        fur = QColor(*(int(v * factor + (235 - v) * lift) for v in (154, 152, 151)))
        shoulder = QPointF(128 + cat_x, 148 + nod)
        paint_quill(painter, tip, angle)
        paint_paw(painter, shoulder, grip, fur)
    painter.restore()
    return rect.translated(cat_x * rect.width() / 192, nod * rect.height() / 208)

