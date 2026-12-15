"""Shared widgets. They get their colours only from ``core.theme``: through role properties in the style sheet, or
read from ``theme.COLOURS`` / ``theme.STATUS`` while painting. None keeps a colour, so a light/dark switch needs no
work here (DESIGN.md hard rule "never cache colours").

- ``label(text, role)``, ``button(text, role, icon=)``, ``rule()`` / ``line()``, ``tabular(widget)``
- ``Icon``: a Lucide icon drawn in a colour role at paint time; ``themed_icon()`` the same as a QIcon for buttons
- ``StatusBadge``: a status as shape + word on a tint (never colour alone), the reason as tooltip
- ``VerdictHeader``: the page verdict (status shape, sentence, summary, meta) with room for the page's buttons
- ``RangeStrip``: the signature move: where a reading sits against its healthy range
- ``LimitedNote``: the inline "Limited:" line under a table (no box)
- ``Meter``: a thin neutral usage bar (old pages; the range strip replaces it page by page)
- ``scrolling_page(page)``, ``tidy_table(view)``, ``style_chart(chart)``
Every button fades its hover colour in and out over 100 ms (owner's button rule) via ``HoverFade``; keyboard focus
shows a ring outside the button (``FocusRing`` + ``core.appearance.AppStyle``).
"""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import QEvent, QMargins, QObject, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QFocusFrame, QFrame, QHBoxLayout, QHeaderView, QLabel, QProgressBar,
                               QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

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

class FocusRing(QFocusFrame):
    """The one keyboard-focus ring of the app: follows the focused button, drawn outside it by the app style."""

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)


_ring: FocusRing | None = None


def _live_ring() -> FocusRing | None:
    """The ring, or None once Qt deleted it (it lives inside a window that may close)."""
    global _ring
    if _ring is not None and not shiboken6.isValid(_ring):
        _ring = None
    return _ring


def show_focus_ring(widget) -> None:
    global _ring
    if _live_ring() is None:
        _ring = FocusRing()
    _ring.setWidget(widget)


def hide_focus_ring(widget=None) -> None:
    """Hide the ring (only if it is on ``widget``, when given)."""
    ring = _live_ring()
    if ring is not None and (widget is None or ring.widget() is widget):
        ring.setWidget(None)


class HoverFade(QObject):
    """Steps ``hin`` 1, 2 when the mouse comes (then the style sheet's :hover look) and ``hout`` 2, 1 when it goes
    (then the resting look). A pressed, checked or disabled button shows its own look at once. Also shows the focus
    ring when the button gets keyboard focus (not after a click)."""

    KEYBOARD = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason,
                Qt.FocusReason.OtherFocusReason)

    def eventFilter(self, button, event):
        kind = event.type()
        if kind == QEvent.Type.Enter:
            self._fade(button, 'hin', ('1', '2'))
        elif kind == QEvent.Type.Leave:
            self._fade(button, 'hout', ('2', '1'))
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.EnabledChange):
            self._finish(button)
            if kind == QEvent.Type.MouseButtonPress:
                hide_focus_ring()
        elif kind == QEvent.Type.FocusIn and not button.property('nav'):
            if event.reason() in self.KEYBOARD:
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
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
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

    ``RangeStrip(low, high, band_low, band_high, low_text='0 %', high_text='100 %')``, then
    ``set_value(value, status, value_text)``; ``value=None`` hides the tick (no reading yet). Only use it where the
    feature's logic has an honest scale: no strip is better than a made-up one."""

    def __init__(self, low: float, high: float, band_low: float, band_high: float, low_text: str = '',
                 high_text: str = '', healthy_text: str = '', parent=None):
        super().__init__(parent)
        if high <= low:
            raise ValueError('A range strip needs high > low.')
        self.low, self.high = low, high
        self.band_low, self.band_high = max(low, band_low), min(high, band_high)
        self.low_text, self.high_text, self.healthy_text = low_text, high_text, healthy_text
        self.value: float | None = None
        self.status = Status.GOOD
        self.setFixedSize(theme.SIZE['range'], theme.SIZE['range_height'])

    def set_value(self, value: float | None, status: Status = Status.GOOD, value_text: str = '') -> None:
        self.value, self.status = value, status
        healthy = self.healthy_text or f'{self.band_low:g} – {self.band_high:g}'
        self.setToolTip(texts.RANGE_TIP.format(value=value_text or ('–' if value is None else f'{value:g}'),
                                               healthy=healthy, low=self.low_text or f'{self.low:g}',
                                               high=self.high_text or f'{self.high:g}'))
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
        row.addWidget(Icon(theme.STATUS['limited']['icon'], 'status.limited'), 0, Qt.AlignmentFlag.AlignVCenter)
        self.word = label(texts.LIMITED_NOTE, 'note-word')
        row.addWidget(self.word, 0, Qt.AlignmentFlag.AlignVCenter)
        self.message = label(text, wrap=True)
        row.addWidget(self.message, 1)
        if action is not None:
            row.addWidget(action, 0, Qt.AlignmentFlag.AlignVCenter)
        self.set_text(text)

    def set_text(self, text: str) -> None:
        self.message.setText(text)
        self.setAccessibleName(f'{texts.LIMITED_NOTE} {text}')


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

def chart_colours() -> dict:
    """The chart roles in the ACTIVE mode. Read it inside ``restyle()``, never keep it."""
    c = theme.COLOURS
    return {'line': c['accent'], 'second': c['ink_muted'], 'grid': c['rule'], 'axis': c['rule_strong'],
            'labels': c['ink_muted'], 'band': c['range_band'], 'lost': theme.STATUS['warning']['fg'],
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
    font = theme.ui_font('small', tabular=True)
    for axis in chart.axes():
        axis.setLabelsFont(font)
        axis.setLabelsColor(QColor(colours['labels']))
        axis.setTitleBrush(QBrush(QColor(colours['labels'])))
        axis.setGridLineColor(QColor(colours['grid']))
        axis.setLinePen(QPen(QColor(colours['axis']), 1))
