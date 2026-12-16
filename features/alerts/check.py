"""A check box with a label that wraps, drawn from the style tokens (the app had no check box yet).

``CheckRow(text, hint)``: the box (an accessible, keyboard-reachable button) and the words beside it; clicking the words
toggles it. Colours are read from ``theme.COLOURS`` every time it paints (DESIGN.md: never cache a colour), so it follows
light / dark by itself.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.widgets import label

BOX = 20


class _Box(QAbstractButton):
    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(BOX + 6, BOX + 6)         # room for the focus ring
        self.setAccessibleName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._keys = False

    def sizeHint(self):
        return QSize(BOX + 6, BOX + 6)

    def focusInEvent(self, event):
        self._keys = event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
                                        Qt.FocusReason.ShortcutFocusReason)
        super().focusInEvent(event)

    def paintEvent(self, _event):
        colours = theme.COLOURS
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        on, enabled = self.isChecked(), self.isEnabled()
        hover = enabled and self.underMouse()
        box = QRectF(3, 3, BOX, BOX)
        radius = theme.RADIUS['control'] - 1
        if self.hasFocus() and self._keys:          # the same ring as the buttons: 2 px wide, 2 px outside
            painter.setPen(QPen(QColor(colours['focus']), theme.FOCUS_RING['width']))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(box.adjusted(-2, -2, 2, 2), radius + 2, radius + 2)
        if on:
            fill = colours['accent'] if enabled else colours['ink_faint']
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(fill))
            painter.drawRoundedRect(box, radius, radius)
            pen = QPen(QColor(colours['on_accent']), 2.2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.drawPolyline([QPointF(box.left() + 5, box.center().y() + 0.5),
                                  QPointF(box.left() + 8.5, box.bottom() - 6),
                                  QPointF(box.right() - 4.5, box.top() + 6)])
        else:
            edge = colours['outline_hover'] if hover else colours['outline'] if enabled else colours['rule_strong']
            painter.setPen(QPen(QColor(edge), 1.5))
            painter.setBrush(QColor(colours['sheet']))
            painter.drawRoundedRect(box.adjusted(0.75, 0.75, -0.75, -0.75), radius, radius)
        painter.end()

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)


class _Words(QWidget):
    """The label and hint; a click anywhere on them toggles the box."""
    def __init__(self, box: _Box, text: str, hint: str, parent=None):
        super().__init__(parent)
        self.box = box
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        self.text = label(text, wrap=True)
        column.addWidget(self.text)
        self.hint = label(hint, 'dim', wrap=True)
        self.hint.setVisible(bool(hint))
        column.addWidget(self.hint)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.box.isEnabled() and self.rect().contains(event.pos()):
            self.box.click()
        super().mouseReleaseEvent(event)


class CheckRow(QWidget):
    toggled = Signal(bool)

    def __init__(self, text: str, hint: str = '', parent=None):
        super().__init__(parent)
        self.box = _Box(text)
        self.words = _Words(self.box, text, hint)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.SPACE[2])
        top = QVBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(self.box)
        top.addStretch(1)
        row.addLayout(top)
        row.addWidget(self.words, 1)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.box.toggled.connect(self.toggled)

    def isChecked(self) -> bool:
        return self.box.isChecked()

    def setChecked(self, on: bool) -> None:
        self.box.setChecked(on)

    def setEnabled(self, on: bool) -> None:
        super().setEnabled(on)
        self.words.text.setProperty('role', None if on else 'dim')
        self.words.text.style().unpolish(self.words.text)
        self.words.text.style().polish(self.words.text)
