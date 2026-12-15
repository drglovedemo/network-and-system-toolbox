"""Small shared widgets. Styling comes from ``core.theme`` through role properties, never from colours set here.

- ``label(text, role)``, ``button(text, role)``, ``line()``
- ``StatusBadge``: a status as symbol + word in its colour ("✓ Good"), with an optional reason as tooltip.
- ``Meter``: a thin usage bar (0-100).
Every button fades its hover colour in and out over 100 ms (owner's button rule) via ``HoverFade``.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QFrame, QLabel, QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .verdict import Status, label as status_label

FADE_STEP_MS = 33       # three steps of the 100 ms fade


def restyle(widget, name: str, value):
    """Set a style property and refresh the look, only when it changes."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


class HoverFade(QObject):
    """Steps ``hin`` 1, 2 when the mouse comes (then the style sheet's :hover look) and ``hout`` 2, 1 when it goes
    (then the resting look). A pressed, checked or disabled button shows its own look at once."""

    def eventFilter(self, button, event):
        kind = event.type()
        if kind == QEvent.Type.Enter:
            self._fade(button, 'hin', ('1', '2'))
        elif kind == QEvent.Type.Leave:
            self._fade(button, 'hout', ('2', '1'))
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.EnabledChange):
            self._finish(button)
        return False

    def _fade(self, button, name, steps):
        self._finish(button)
        if not button.isEnabled() or button.isChecked() or button.isDown():
            return
        restyle(button, name, steps[0])
        token = object()
        button._fade_token = token

        def step(value):
            if getattr(button, '_fade_token', None) is token:
                restyle(button, name, value)

        QTimer.singleShot(FADE_STEP_MS, button, lambda: step(steps[1]))
        QTimer.singleShot(2 * FADE_STEP_MS, button, lambda: step(None))

    @staticmethod
    def _finish(button):
        button._fade_token = None
        restyle(button, 'hin', None)
        restyle(button, 'hout', None)


_fade: HoverFade | None = None


def hover_fade() -> HoverFade:
    global _fade
    if _fade is None:
        _fade = HoverFade()
    return _fade


def label(text: str = '', role: str | None = None, *, wrap: bool = False, selectable: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty('role', role)
    widget.setWordWrap(wrap)
    if selectable:
        widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


def button(text: str, role: str | None = None, *, on_click=None, tip: str = '') -> QPushButton:
    widget = QPushButton(text)
    if role:
        widget.setProperty('role', role)
    if tip:
        widget.setToolTip(tip)
    if on_click:
        widget.clicked.connect(on_click)
    widget.installEventFilter(hover_fade())
    return widget


def line() -> QFrame:
    widget = QFrame()
    widget.setProperty('role', 'line')
    return widget


TABLE_MIN_HEIGHT = 150          # px: a page's table keeps the header and about five rows before the page scrolls


def scrolling_page(page: QWidget) -> QVBoxLayout:
    """Give a tool page one vertical scroll for all its content and return the layout to fill (the usual page margins
    and spacing). When the window is too short, the page scrolls instead of squeezing a long verdict until its words
    are cut off; a table added with stretch fills the room when there is enough."""
    holder = QVBoxLayout(page)
    holder.setContentsMargins(0, 0, 0, 0)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body = QWidget()
    outer = QVBoxLayout(body)
    outer.setContentsMargins(28, 24, 28, 24)
    outer.setSpacing(12)
    scroll.setWidget(body)
    holder.addWidget(scroll)
    return outer


class StatusBadge(QLabel):
    """Colour + symbol + word, never colour alone. The reason (if any) is the tooltip and the screen-reader text."""

    def __init__(self, status: Status = Status.LIMITED, reason: str = '', parent=None):
        super().__init__(parent)
        self.status: Status | None = None
        self.set_status(status, reason)

    def set_status(self, status: Status, reason: str = ''):
        text = status_label(status)
        if status != self.status or self.text() != text:
            self.setText(text)
            self.status = status
            restyle(self, 'status', status.value)
        self.setToolTip(reason)
        self.setAccessibleName(f'{text}. {reason}'.strip(' .') if reason else text)


class Meter(QProgressBar):
    """A thin bar showing how full or busy something is (0-100)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRange(0, 100)
        self.setTextVisible(False)
        self.setFixedWidth(140)

    def set_percent(self, value: float | None):
        self.setVisible(value is not None)
        if value is not None:
            self.setValue(max(0, min(100, round(value))))
