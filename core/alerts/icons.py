"""The tray icon: the app's own pulse mark (``core.theme.paint_mark``, nothing new to ship), in three states.

- ``ok``: the mark on its petrol square (Windows) or as a plain black pulse line the Mac menu bar tints itself
  (``QIcon.setIsMask``: macOS draws it in the colour that suits a light or a dark menu bar).
- ``problem``: the same, with a small filled dot in the corner (a shape, so it also works in a one-colour menu bar).
- ``paused``: the same, faded.
The icon lives outside the app's own window, so it uses the light palette, like the desktop icon (``theme.app_icon``).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap

from core import theme

SIZES = (16, 22, 24, 32, 44, 48, 64)
OK, PROBLEM, PAUSED = 'ok', 'problem', 'paused'


def _image(size: int, state: str, template: bool) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if state == PAUSED:
        painter.setOpacity(0.45)
    if template:                                   # a black line on nothing: macOS colours it
        theme.paint_mark(painter, size, 'transparent', '#000000')
    else:
        theme.paint_mark(painter, size, theme.LIGHT_COLOURS['accent'], theme.LIGHT_COLOURS['on_accent'],
                         inset=size / 32)
    painter.setOpacity(1.0)
    if state == PROBLEM:                           # a dot with a ring of the ground colour round it, bottom right
        radius = size * 0.22
        centre = QPointF(size - radius - size * 0.02, size - radius - size * 0.02)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor('#FFFFFF' if not template else '#000000'))
        if not template:
            painter.drawEllipse(centre, radius * 1.3, radius * 1.3)
        painter.setBrush(QColor(theme.LIGHT_STATUS['critical']['fg'] if not template else '#000000'))
        painter.drawEllipse(centre, radius, radius)
    painter.end()
    return image


def tray_icon(state: str = OK, template: bool = False) -> QIcon:
    """The icon for one state. ``template``: the Mac menu bar form (a mask)."""
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(QPixmap.fromImage(_image(size, state, template)))
    if template:
        icon.setIsMask(True)
    return icon
