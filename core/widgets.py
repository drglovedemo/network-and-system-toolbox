"""Shared widgets. They get their colours only from ``core.theme``: through role properties in the style sheet, or
read from ``theme.COLOURS`` / ``theme.STATUS`` while painting. None keeps a colour, so a light/dark switch needs no
work here (DESIGN.md hard rule "never cache colours").

- ``label(text, role)``, ``button(text, role, icon=)``, ``rule()`` / ``line()``, ``tabular(widget)``
- ``Icon``: a Lucide icon drawn in a colour role at paint time; ``themed_icon()`` the same as a QIcon for buttons
- ``StatusBadge``: a status as shape + word on a tint (never colour alone), the reason as tooltip
- ``VerdictHeader``: the page verdict (status shape, sentence, summary, meta) with room for the page's buttons
- ``RangeStrip``: the signature move: where a reading sits against its healthy range
- ``LimitedNote``: the inline "Limited:" line under a table (no box)
- ``ReportTable`` (+ ``ReportRow``): Status | Check | Result | Healthy range | Where it sits, drops columns when narrow
- ``PageState``: a page's empty / loading / error state; ``split_verdict(text)``: first sentence + the rest
- ``Meter``: a thin neutral usage bar (old pages; the range strip replaces it page by page)
- ``scrolling_page(page)``, ``tidy_table(view)``, ``style_chart(chart)``
Every button fades its hover colour in and out over 100 ms (owner's button rule) via ``HoverFade``; keyboard focus
shows a ring outside the button (``FocusRing``; only after a key press, ``InputTracker``).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import shiboken6
from PySide6.QtCore import QEvent, QMargins, QObject, QPoint, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QIconEngine, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QAbstractScrollArea, QApplication, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from . import texts, theme
from .verdict import Status, label as status_label, word as status_word

FADE_STEP_MS = 33       # three steps of the 100 ms fade


def restyle(widget, name: str, value):
    """Set a style property and refresh the look, only when it changes."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


# ---------------------------------------------------------------- focus ring

class FocusRing(QWidget):
    """The one keyboard-focus ring of the app: 2 px wide, 2 px outside the focused button. It is a see-through child of
    the button's WINDOW (so the button's own parent can't cut it off), follows the button when it or a parent moves,
    and is cut only to the visible part of a scroll area. Colour read while painting."""

    def __init__(self, window):
        super().__init__(window)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.target = None
        self._watched: list = []
        self._full = QRect()
        self.hide()

    def follow(self, widget) -> None:
        self.release()
        self.target = widget
        node = widget
        while node is not None and node is not self.parentWidget():
            node.installEventFilter(self)
            self._watched.append(node)
            node = node.parentWidget()
        widget.destroyed.connect(self.release)
        self.place()

    def release(self, *_args) -> None:
        if self.target is not None and shiboken6.isValid(self.target):
            try:
                self.target.destroyed.disconnect(self.release)
            except (RuntimeError, TypeError):
                pass
        for node in self._watched:
            if shiboken6.isValid(node):
                node.removeEventFilter(self)
        self._watched = []
        self.target = None
        self.hide()

    def eventFilter(self, _obj, event):
        if event.type() in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide):
            self.place()
        return False

    def place(self) -> None:
        target, window = self.target, self.parentWidget()
        if target is None or not shiboken6.isValid(target) or not target.isVisible():
            self.hide()
            return
        out = theme.FOCUS_RING['width'] + theme.FOCUS_RING['gap']
        full = QRect(target.mapTo(window, QPoint(0, 0)), target.size()).adjusted(-out, -out, out, out)
        shown = QRect(full)
        node = target.parentWidget()
        while node is not None and node is not window:        # only a scroll area's viewport cuts the ring
            holder = node.parentWidget()
            if isinstance(holder, QAbstractScrollArea) and holder.viewport() is node:
                shown = shown.intersected(QRect(node.mapTo(window, QPoint(0, 0)), node.size()))
            node = holder
        if shown.isEmpty():
            self.hide()
            return
        self._full = full.translated(-shown.topLeft())
        self.setGeometry(shown)
        self.raise_()
        self.show()
        self.update()

    def paintEvent(self, _event):
        ring = theme.FOCUS_RING
        half = ring['width'] / 2
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.COLOURS[ring['colour']]), ring['width']))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(self._full).adjusted(half, half, -half, -half), ring['radius'], ring['radius'])
        painter.end()


_ring: FocusRing | None = None


def _live_ring() -> FocusRing | None:
    """The ring, or None once Qt deleted it (it lives inside a window that may close)."""
    global _ring
    if _ring is not None and not shiboken6.isValid(_ring):
        _ring = None
    return _ring


def show_focus_ring(widget) -> None:
    global _ring
    window = widget.window()
    if widget.isWindow():
        return                                              # a lone button is its own window: nothing around it
    if _live_ring() is None or _ring.parentWidget() is not window:
        if _ring is not None:
            _ring.release()
            _ring.deleteLater()
        _ring = FocusRing(window)
    _ring.follow(widget)


def hide_focus_ring(widget=None) -> None:
    """Hide the ring (only if it is on ``widget``, when given)."""
    ring = _live_ring()
    if ring is not None and (widget is None or ring.target is widget):
        ring.release()


class InputTracker(QObject):
    """App-wide: was the last input a key press (keyboard user) or a click / touch? The ring shows only for keys."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.keyboard = False

    def eventFilter(self, _obj, event):
        kind = event.type()
        if kind == QEvent.Type.KeyPress:
            self.keyboard = True
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.TouchBegin):
            if self.keyboard:
                self.keyboard = False
                hide_focus_ring()
        return False


_tracker: InputTracker | None = None


def input_tracker() -> InputTracker:
    """Installed on the application the first time a button is made (one filter for the whole app)."""
    global _tracker
    app = QApplication.instance()
    if _tracker is None or not shiboken6.isValid(_tracker):
        _tracker = InputTracker()
        if app is not None:
            app.installEventFilter(_tracker)
    return _tracker


class HoverFade(QObject):
    """Steps ``hin`` 1, 2 when the mouse comes (then the style sheet's :hover look) and ``hout`` 2, 1 when it goes
    (then the resting look). A pressed, checked or disabled button shows its own look at once. Also shows the focus
    ring when the button gets focus while the keyboard is in use (never after a click or a step change by mouse)."""

    def eventFilter(self, button, event):
        kind = event.type()
        if kind == QEvent.Type.Enter:
            self._fade(button, 'hin', ('1', '2'))
        elif kind == QEvent.Type.Leave:
            self._fade(button, 'hout', ('2', '1'))
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.EnabledChange):
            self._finish(button)
        elif kind == QEvent.Type.FocusIn and not button.property('nav'):
            if input_tracker().keyboard and event.reason() != Qt.FocusReason.MouseFocusReason:
                show_focus_ring(button)
        elif kind == QEvent.Type.FocusOut:
            hide_focus_ring(button)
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
    input_tracker()
    return _fade


# ---------------------------------------------------------------- icons

class _TintedEngine(QIconEngine):
    """Draws a Lucide icon in a colour ROLE, looked up every time Qt paints it (so a mode switch needs nothing).
    ``roles``: 'off' (normal), and optionally 'on' (checked) and 'disabled'."""

    def __init__(self, name: str, roles: dict):
        super().__init__()
        self.name, self.roles = name, dict(roles)

    def _role(self, mode, state) -> str:
        if mode == QIcon.Mode.Disabled and 'disabled' in self.roles:
            return self.roles['disabled']
        if state == QIcon.State.On and 'on' in self.roles:
            return self.roles['on']
        return self.roles['off']

    def paint(self, painter, rect, mode, state):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme.paint_icon(painter, QRectF(rect), self.name, theme.colour(self._role(mode, state)))

    def pixmap(self, size, mode, state):
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        self.paint(painter, pixmap.rect(), mode, state)
        painter.end()
        return pixmap

    def clone(self):
        return _TintedEngine(self.name, self.roles)


def themed_icon(name: str, off: str = 'ink', *, on: str | None = None, disabled: str = 'ink_faint') -> QIcon:
    """A QIcon for buttons that follows the mode by itself. Colours are role names ('ink', 'on_accent', 'rail_text'…)."""
    roles = {'off': off, 'disabled': disabled}
    if on:
        roles['on'] = on
    return QIcon(_TintedEngine(name, roles))


class Icon(QWidget):
    """A Lucide icon in a colour role ('ink', 'accent', 'status.warning'…), painted with the active colours."""

    def __init__(self, name: str, role: str = 'ink', size: int = theme.SIZE['icon'], parent=None):
        super().__init__(parent)
        self.name, self.role = name, role
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_icon(self, name: str, role: str | None = None):
        if (name, role or self.role) != (self.name, self.role):
            self.name, self.role = name, role or self.role
            self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme.paint_icon(painter, QRectF(self.rect()), self.name, theme.colour(self.role))
        painter.end()


# ---------------------------------------------------------------- small building blocks

def label(text: str = '', role: str | None = None, *, wrap: bool = False, selectable: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty('role', role)
    widget.setWordWrap(wrap)
    if selectable:
        widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


def button(text: str, role: str | None = None, *, on_click=None, tip: str = '', icon: str | None = None
           ) -> QPushButton:
    """A button: secondary (no role) or 'primary' (one per page), with an optional 16 px Lucide icon."""
    widget = QPushButton(text)
    widget.setAccessibleName(text)
    if role:
        widget.setProperty('role', role)
    if tip:
        widget.setToolTip(tip)
    if on_click:
        widget.clicked.connect(on_click)
    if icon:
        widget.setText(' ' + text)                          # a little air between the icon and the words
        widget.setIcon(themed_icon(icon, 'on_accent' if role == 'primary' else 'ink'))
        widget.setIconSize(QSize(theme.SIZE['icon'], theme.SIZE['icon']))
    widget.installEventFilter(hover_fade())
    return widget


def rule(strong: bool = False) -> QFrame:
    """A 1 px separator (``strong``: the line under a table header)."""
    widget = QFrame()
    widget.setProperty('role', 'rule-strong' if strong else 'rule')
    return widget


def line() -> QFrame:
    return rule()


def tabular(widget, mono: bool = False):
    """Tabular figures (numbers line up and don't jump while they change); ``mono`` for addresses and paths."""
    font = widget.font()
    font.setFeature(QFont.Tag('tnum'), 1)
    if mono:
        font.setFamily(theme.FONT_DATA)
    widget.setFont(font)
    return widget


TABLE_MIN_HEIGHT = 150          # px: a page's table keeps the header and about five rows before the page scrolls


def page_margins(layout) -> None:
    """The standard page margins and spacing (every page, Settings and error pages alike)."""
    x, y = theme.SIZE['page_margin'], theme.SIZE['page_margin_y']
    layout.setContentsMargins(x, y, x, y)
    layout.setSpacing(theme.SPACE[3])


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
    page_margins(outer)
    scroll.setWidget(body)
    holder.addWidget(scroll)
    return outer


def tidy_table(view) -> None:
    """The report-table look for a QTableView / QTableWidget: rules between rows, no grid, no row numbers, header
    left-aligned, 36 px rows, whole-row selection. Colours come from the style sheet."""
    view.setShowGrid(False)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(theme.SIZE['row'])
    header = view.horizontalHeader()
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setHighlightSections(False)
    header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    view.setAlternatingRowColors(False)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setFrameShape(QFrame.Shape.NoFrame)


# ---------------------------------------------------------------- status

class StatusBadge(QFrame):
    """Shape + word on a tint, in the status colour; never colour alone. The reason (if any) is the tooltip and the
    screen-reader text. ``text()`` gives the plain form ('✓ Good') for copying and older tests."""

    def __init__(self, status: Status = Status.LIMITED, reason: str = '', parent=None):
        super().__init__(parent)
        self.status: Status | None = None
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 0, 9, 0)
        row.setSpacing(5)
        self.icon = Icon('circle-dashed', 'status.limited', theme.SIZE['icon_badge'])
        self.word = label('', 'badge')
        row.addWidget(self.icon)
        row.addWidget(self.word)
        self.setFixedHeight(theme.SIZE['badge'])
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.set_status(status, reason)

    def set_status(self, status: Status, reason: str = ''):
        word = status_word(status)
        if status != self.status or self.word.text() != word:
            self.word.setText(word)
            self.icon.set_icon(theme.STATUS[status.value]['icon'], f'status.{status.value}')
            self.status = status
            restyle(self, 'status', status.value)
        self.setToolTip(reason)
        self.setAccessibleName(f'{word}. {reason}'.strip(' .') if reason else word)

    def text(self) -> str:
        return status_label(self.status) if self.status is not None else ''


class VerdictHeader(QWidget):
    """The top of a page: status shape (26 px) + the verdict sentence (the page's one focal line) + a summary + a
    meta line ("Checked 14:32:05 · updates every second"), and the page's buttons at the top right (``add_action``;
    one primary at most). No badge above it, no kicker."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.status: Status | None = None
        grid = QHBoxLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(theme.SPACE[3])
        self.icon = Icon('circle-check', 'status.good', theme.SIZE['icon_verdict'])
        icon_col = QVBoxLayout()
        icon_col.setContentsMargins(0, 4, 0, 0)
        icon_col.addWidget(self.icon)
        icon_col.addStretch(1)
        grid.addLayout(icon_col)
        text = QVBoxLayout()
        text.setSpacing(theme.SPACE[1])
        self.sentence = label('', 'verdict', wrap=True)
        self.summary = label('', wrap=True)
        self.meta = label('', 'small', wrap=True)
        tabular(self.meta)
        for widget in (self.sentence, self.summary, self.meta):
            text.addWidget(widget)
        text.addStretch(1)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)   # wrapped lines get their height
        self.summary.hide()
        self.meta.hide()
        grid.addLayout(text, 1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(theme.SPACE[2])
        action_col = QVBoxLayout()
        action_col.addLayout(self.actions)
        action_col.addStretch(1)
        grid.addLayout(action_col)

    def add_action(self, widget) -> None:
        self.actions.addWidget(widget)

    def set_verdict(self, status: Status, sentence: str, summary: str = '', meta: str = '') -> None:
        self.status = status
        self.icon.set_icon(theme.STATUS[status.value]['icon'], f'status.{status.value}')
        self.icon.setToolTip(status_word(status))
        self.sentence.setText(sentence)
        self.summary.setText(summary)
        self.summary.setVisible(bool(summary))
        self.set_meta(meta)
        self.setAccessibleName(f'{status_word(status)}. {sentence} {summary}'.strip())

    def set_meta(self, meta: str) -> None:
        self.meta.setText(meta)
        self.meta.setVisible(bool(meta))


class RangeStrip(QWidget):
    """Where a reading sits against its healthy range, like a lab result (184 x 44).
    Top: the word "healthy" over the healthy END of the scale (left when lower is better, right when higher is better,
    centred for a band in the middle), so direction never depends on colour. Middle: the scale track, the healthy band,
    a 3 x 16 px tick in the row's status colour, clamped to the ends. Bottom: the scale ends with units.

    ``RangeStrip(low, high, band_low, band_high, low_text='0 %', high_text='100 %', unit='%')``, then
    ``set_value(value, status, value_text)``; ``value=None`` hides the tick (no reading yet). ``unit`` is added to
    the numbers the tooltip makes itself. Only use it where the feature's logic has an honest scale: no strip is better
    than a made-up one."""

    def __init__(self, low: float, high: float, band_low: float, band_high: float, low_text: str = '',
                 high_text: str = '', healthy_text: str = '', unit: str = '', parent=None):
        super().__init__(parent)
        if high <= low:
            raise ValueError('A range strip needs high > low.')
        self.low, self.high = low, high
        self.band_low, self.band_high = max(low, band_low), min(high, band_high)
        self.low_text, self.high_text, self.healthy_text = low_text, high_text, healthy_text
        self.unit = unit
        self.value: float | None = None
        self.status = Status.GOOD
        self.setFixedSize(theme.SIZE['range'], theme.SIZE['range_height'])

    def set_value(self, value: float | None, status: Status = Status.GOOD, value_text: str = '') -> None:
        self.value, self.status = value, status
        unit = f' {self.unit}' if self.unit else ''
        healthy = self.healthy_text or f'{self.band_low:g} – {self.band_high:g}{unit}'
        self.setToolTip(texts.RANGE_TIP.format(value=value_text or ('–' if value is None else f'{value:g}{unit}'),
                                               healthy=healthy, low=self.low_text or f'{self.low:g}{unit}',
                                               high=self.high_text or f'{self.high:g}{unit}'))
        self.setAccessibleName(self.toolTip())
        self.update()

    def x(self, value: float) -> float:
        width = self.width()
        clamped = min(max(value, self.low), self.high)
        return 1 + (width - 2) * (clamped - self.low) / (self.high - self.low)

    def paintEvent(self, _event):
        c, s = theme.COLOURS, theme.STATUS
        width = self.width()
        track_y = 18
        left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(theme.ui_font('small', tabular=True))
        p.setPen(QColor(c['ink_muted']))
        p.drawText(QRectF(0, 28, width, 16), left, self.low_text)
        p.drawText(QRectF(0, 28, width, 16), right, self.high_text)
        p.setFont(theme.ui_font('label'))
        p.setPen(QColor(c['ink']))
        word = texts.HEALTHY
        if self.band_low <= self.low:                        # healthy at the low end (lower is better)
            p.drawText(QRectF(0, 0, width, 15), left, word)
        elif self.band_high >= self.high:                    # healthy at the high end (higher is better)
            p.drawText(QRectF(0, 0, width, 15), right, word)
        else:
            middle = (self.x(self.band_low) + self.x(self.band_high)) / 2
            p.drawText(QRectF(middle - 60, 0, 120, 15), Qt.AlignmentFlag.AlignCenter, word)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c['range_track']))
        p.drawRoundedRect(QRectF(0, track_y, width, 6), 3, 3)
        p.setBrush(QColor(c['range_band']))
        band_x = self.x(self.band_low)
        p.drawRoundedRect(QRectF(band_x, track_y, self.x(self.band_high) - band_x, 6), 3, 3)
        if self.value is not None:
            p.setBrush(QColor(s[self.status.value]['fg']))
            p.drawRoundedRect(QRectF(self.x(self.value) - 1.5, track_y - 5, 3, 16), 1.5, 1.5)
        p.end()


class LimitedNote(QWidget):
    """The inline note under a table when some checks can't see everything: dashed-circle shape + bold "Limited:" in
    the Limited colour + what is missing and how to get it, and one secondary action at the right. No box, no fill."""

    def __init__(self, text: str = '', action=None, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, theme.SPACE[2], 0, theme.SPACE[2])
        row.setSpacing(theme.SPACE[2])
        top = Qt.AlignmentFlag.AlignTop                 # against a reason that wraps, shape and word stay on line one
        row.addWidget(Icon(theme.STATUS['limited']['icon'], 'status.limited'), 0, top)
        self.word = label(texts.LIMITED_NOTE, 'note-word')
        row.addWidget(self.word, 0, top)
        self.message = label(text, wrap=True)
        row.addWidget(self.message, 1)
        if action is not None:
            row.addWidget(action, 0, Qt.AlignmentFlag.AlignVCenter)
        self.set_text(text)

    def set_text(self, text: str) -> None:
        self.message.setText(text)
        self.setAccessibleName(f'{texts.LIMITED_NOTE} {text}')


_SENTENCE_END = re.compile(r'[.!?…]+["”’»)\]]*(?=\s+\S)')


def split_verdict(text: str) -> tuple[str, str]:
    """A long verdict -> (headline, summary) for ``VerdictHeader``: the first sentence, then the rest. Splits only at
    a sentence end followed by a space (., !, ?, …, with closing quotes or brackets), so "1.5 GB", "v.0.9.0" or a
    Spanish "¿…?" / "¡…!" in the middle never break wrongly; no sentence end = all headline."""
    text = ' '.join((text or '').split())
    found = _SENTENCE_END.search(text)
    if found is None:
        return text, ''
    return text[:found.end()], text[found.end():].strip()


class PageState(QWidget):
    """The empty, loading and error states of a page, as on the style tile: a title, one sentence, and at most one
    primary action. Loading = title (default "Checking…") + a thin accent progress bar (busy when no percent is
    known) + a muted detail line ("Reading 3 of 8 checks"), no spinner. Error = the critical shape before the title.

    ``state.loading(title='', detail='', percent=None)``, ``state.empty(title, sentence, action=None)``,
    ``state.error(title, sentence, action=None)``, ``state.clear()`` (hides it). ``action`` is a button the page made
    (``button(text, 'primary', on_click=...)``); the page keeps it."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.kind = ''
        self.action = None
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[3])
        head = QHBoxLayout()
        head.setSpacing(theme.SPACE[3])
        self.icon = Icon(theme.STATUS['critical']['icon'], 'status.critical', theme.SIZE['icon_verdict'])
        head.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        self.title = label('', 'title', wrap=True)
        head.addWidget(self.title, 1)
        col.addLayout(head)
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setTextVisible(False)
        self.progress.setMaximumWidth(420)
        col.addWidget(self.progress)
        self.sentence = label('', wrap=True)
        col.addWidget(self.sentence)
        self.actions = QHBoxLayout()
        self.actions.setContentsMargins(0, theme.SPACE[1], 0, 0)
        self.actions.addStretch(1)
        col.addLayout(self.actions)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.clear()

    def _show(self, kind: str, title: str, sentence: str, action, role: str = '') -> None:
        self.kind = kind
        self.icon.setVisible(kind == 'error')
        self.title.setText(title)
        restyle(self.sentence, 'role', role or None)
        self.sentence.setText(sentence)
        self.sentence.setVisible(bool(sentence))
        self.progress.setVisible(kind == 'loading')
        if self.action is not None and self.action is not action and shiboken6.isValid(self.action):
            self.actions.removeWidget(self.action)
            self.action.hide()
        self.action = action
        if action is not None:
            self.actions.insertWidget(0, action)
            action.show()
        self.setAccessibleName(f'{title} {sentence}'.strip())
        self.show()

    def loading(self, title: str = '', detail: str = '', percent: float | None = None) -> None:
        if percent is None:
            self.progress.setRange(0, 0)                        # busy: no percent known
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(max(0, min(100, round(percent))))
        self._show('loading', title or texts.CHECKING, detail, None, 'small')

    def empty(self, title: str, sentence: str = '', action=None) -> None:
        self._show('empty', title, sentence, action)

    def error(self, title: str, sentence: str = '', action=None) -> None:
        self._show('error', title, sentence, action)

    def clear(self) -> None:
        self.kind = ''
        self.progress.setRange(0, 100)                          # a hidden busy bar would keep animating
        self.hide()


@dataclass
class ReportRow:
    """The widgets of one ReportTable row (None where the row has none), for tests and later updates."""
    badge: StatusBadge | None
    name: QLabel
    result: QLabel
    healthy: QLabel
    strip: RangeStrip | None
    why: QLabel | None


class ReportTable(QWidget):
    """The report table of DESIGN.md: Status | Check | Result | Healthy range | Where it sits. A strong rule under the
    header, a rule between rows, the result in 500 weight with tabular figures, the healthy range in small words, a
    range strip where the reading has an honest scale, and a reason line (small, muted) under Check..Healthy range on
    any row that has one. Colours only from the style sheet or read while painting.

    ``table = ReportTable(headers)`` (the five column words, the page's own texts), then
    ``table.add_row(status, name, result, healthy, reasons=(), scale=None, badge_reason='')`` -> ``ReportRow``;
    ``status`` None = a plain number that is not judged (no badge); ``scale`` = ``core.verdict.Scale`` (or any object
    with its fields) or None for no strip. ``clear()`` empties it.

    A narrow table drops columns instead of squeezing them (it follows its own width; ``fit(width)`` forces it): below
    WIDE px the healthy-range words go (the strip still shows the range), below MEDIUM px the strips go and the words
    come back."""

    STATUS, CHECK, RESULT, HEALTHY, WHERE = range(5)
    WIDE, MEDIUM = 860, 640
    HYSTERESIS = 32         # px more than a limit before columns come back: a scroll bar that appears or goes when they
                            # change cannot flip them back and forth
    _TOP = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
    _FILL = Qt.AlignmentFlag.AlignTop               # words fill their column (a left alignment keeps them too narrow)

    def __init__(self, headers, parent=None):
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(theme.SPACE[4])
        self.grid.setVerticalSpacing(0)
        self.grid.setColumnMinimumWidth(self.STATUS, 104)
        # The width comes from the page, never from the columns shown: the table picks its columns from its own width,
        # so a minimum width that followed them would resize it again and the two would chase each other for ever.
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        for column, stretch in ((self.CHECK, 3), (self.RESULT, 2), (self.HEALTHY, 2)):
            self.grid.setColumnStretch(column, stretch)
        self.heads = [label(text, 'head', wrap=True) for text in headers]
        for column, head in enumerate(self.heads):
            self.grid.addWidget(head, 0, column, self._FILL)
        self.grid.setRowMinimumHeight(1, theme.SPACE[2])
        self.grid.addWidget(rule(strong=True), 2, 0, 1, 5)
        self._row = 3
        self._widgets: list[list] = []
        self._strips: list = []
        self._healthy: list = []
        self._whys: list = []          # reason lines: a grid does not grow a row for a wrapped, spanning label
        self._level = 0
        self._fitting = False
        self.rows: list[ReportRow] = []

    def clear(self) -> None:
        for widgets in self._widgets:
            for widget in widgets:
                self.grid.removeWidget(widget)
                widget.hide()                           # it would paint over the new rows until it is deleted
                widget.deleteLater()
        self._widgets, self._strips, self._healthy, self._whys, self.rows = [], [], [], [], []
        self._row = 3

    @staticmethod
    def _spacer() -> QWidget:
        gap = QWidget()
        gap.setFixedHeight(theme.SPACE[2])
        return gap

    def add_row(self, status: Status | None, name: str, result: str, healthy: str = '', reasons=(), scale=None,
                badge_reason: str = '') -> ReportRow:
        line = self._row + 1
        gap, end, separator = self._spacer(), self._spacer(), rule()
        self.grid.addWidget(gap, self._row, 0)
        widgets = [gap]
        badge = None
        if status is not None:
            badge = StatusBadge(status, badge_reason)
            self.grid.addWidget(badge, line, self.STATUS, self._TOP)
            widgets.append(badge)
        name_label = label(name, 'cell', wrap=True)
        result_label = tabular(label(result, 'result-muted' if status == Status.LIMITED else 'result', wrap=True,
                                     selectable=True))
        healthy_label = tabular(label(healthy, 'small', wrap=True))
        for widget, column in ((name_label, self.CHECK), (result_label, self.RESULT), (healthy_label, self.HEALTHY)):
            widget.setMinimumHeight(theme.SIZE['badge'])
            self.grid.addWidget(widget, line, column, self._FILL)
            widgets.append(widget)
        self._healthy.append(healthy_label)
        strip = None
        if scale is not None:
            strip = RangeStrip(scale.low, scale.high, scale.band_low, scale.band_high, scale.low_text,
                               scale.high_text, healthy, getattr(scale, 'unit', ''))
            strip.set_value(scale.value, status or Status.GOOD, scale.value_text)
            strip.setAccessibleName(f'{name}: {strip.toolTip()}')
            self.grid.addWidget(strip, line, self.WHERE, 2, 1, self._TOP)
            widgets.append(strip)
            self._strips.append(strip)
        text = ' '.join(r for r in (reasons if not isinstance(reasons, str) else (reasons,)) if r)
        why = None
        if text:
            why = label(text, 'small', wrap=True, selectable=True)
            self.grid.addWidget(why, line + 1, self.CHECK, 1, 3, self._FILL)
            widgets.append(why)
            self._whys.append(why)
        self.grid.addWidget(end, line + 2, 0)
        self.grid.addWidget(separator, line + 3, 0, 1, 5)
        widgets += [end, separator]
        self._widgets.append(widgets)
        self._row = line + 4
        row = ReportRow(badge, name_label, result_label, healthy_label, strip, why)
        self.rows.append(row)
        self._apply()
        return row

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._fitting:                               # a resize caused by our own column change: look again later
            QTimer.singleShot(0, self._refit)
            return
        self._fitting = True
        try:
            self.fit(self.width())
            self._fit_reasons()
        finally:
            self._fitting = False

    def _refit(self) -> None:
        if shiboken6.isValid(self) and not self._fitting:
            self._fitting = True
            try:
                self.fit(self.width())
                self._fit_reasons()
            finally:
                self._fitting = False

    def _fit_reasons(self) -> None:
        """Give each reason line the height its words need at its width now (the grid would cut it otherwise)."""
        for why in self._whys:
            needed = why.heightForWidth(why.width()) if why.width() > 0 else -1
            if needed > 0 and why.minimumHeight() != needed:
                why.setMinimumHeight(needed)

    def fit(self, width: int) -> None:
        """Choose which columns show for a table this wide. Columns go as soon as the width is under a limit and come
        back only HYSTERESIS px above it, so the table settles."""
        narrower = 0 if width >= self.WIDE else 1 if width >= self.MEDIUM else 2
        wider = 0 if width >= self.WIDE + self.HYSTERESIS else 1 if width >= self.MEDIUM + self.HYSTERESIS else 2
        level = narrower if narrower > self._level else wider if wider < self._level else self._level
        if level != self._level:
            self._level = level
            self._apply()

    def _apply(self) -> None:
        words = self._level != 1
        strips = self._level < 2
        self.heads[self.HEALTHY].setVisible(words)
        self.grid.setColumnStretch(self.HEALTHY, 2 if words else 0)
        self.heads[self.WHERE].setVisible(strips and bool(self._strips))
        for widget in self._healthy:
            widget.setVisible(words)
        for strip in self._strips:
            strip.setVisible(strips)


class Meter(QProgressBar):
    """A thin neutral bar showing how full or busy something is (0-100). Pages move to ``RangeStrip``."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRange(0, 100)
        self.setTextVisible(False)
        self.setFixedWidth(140)

    def set_percent(self, value: float | None):
        self.setVisible(value is not None)
        if value is not None:
            self.setValue(max(0, min(100, round(value))))


# ---------------------------------------------------------------- charts (QtCharts bakes colours: restyle on switch)

def chart_font():
    """The font for chart axis labels and titles: 12 px with tabular figures (TYPE['axis']), the same on Windows
    and Mac. Make a new one in each restyle (a QFont is a value, not a colour cache)."""
    return theme.ui_font('axis', tabular=True)


def chart_colours() -> dict:
    """The chart roles in the ACTIVE mode. Read it inside ``restyle()``, never keep it."""
    c = theme.COLOURS
    return {'line': c['accent'], 'second': c['ink_muted'], 'grid': c['rule'], 'axis': c['rule_strong'],
            'labels': c['ink_muted'], 'band': c['chart_band'], 'lost': theme.STATUS['warning']['fg'],
            'ground': c['paper']}


def style_chart(chart) -> None:
    """Apply the active mode to a QChart and its axes: no background, labels 12 px muted with tabular figures, grid in
    the rule colour, legend hidden (pages draw their own keys). Series colours stay the page's job (use
    ``chart_colours()``). Call it at build time AND from the page's ``restyle()`` on ``theme_changed``."""
    from PySide6.QtGui import QBrush, QPen
    colours = chart_colours()
    chart.setBackgroundVisible(False)
    chart.setPlotAreaBackgroundVisible(False)
    chart.setBackgroundBrush(QBrush(QColor(colours['ground'])))
    chart.legend().hide()
    chart.setMargins(QMargins(0, 0, 0, 0))
    font = chart_font()
    for axis in chart.axes():
        axis.setLabelsFont(font)
        axis.setTitleFont(font)
        axis.setLabelsColor(QColor(colours['labels']))
        axis.setTitleBrush(QBrush(QColor(colours['labels'])))
        axis.setGridLineColor(QColor(colours['grid']))
        axis.setLinePen(QPen(QColor(colours['axis']), 1))
