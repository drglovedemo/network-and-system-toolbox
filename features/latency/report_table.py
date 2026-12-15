"""The report table of DESIGN.md ("Report table"): Status | Check | Result | Healthy range | Where it sits, rules
between rows, the reason (small, muted) under the check for rows that are not good, and a range strip where the
reading has an honest scale.

Also here: ``ProblemLine`` (an inline "could not be done just now" line) and ``split_sentence`` / ``keep_units`` for
verdict texts. It imports only ``core`` and is the same file in ``features/overview``, ``features/latency`` and ``features/speedtest``
(features never import each other); it is meant to move into ``core/widgets.py`` as one shared widget.

The table fits the window it is in: wide (five columns), medium (the healthy range goes under the result, so the
default 1000 px window keeps the strip beside the text) and narrow (each row stacked: name, result, reason, strip),
so it still reads at the 720 px minimum window. Colours come only from the style sheet and the shared widgets.
"""
from __future__ import annotations

from dataclasses import dataclass

import shiboken6

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.verdict import Status
from core.widgets import Icon, RangeStrip, StatusBadge, label, restyle, rule, tabular

WIDE, MEDIUM, NARROW = 'wide', 'medium', 'narrow'
WIDE_FROM = 900                 # px of table width for five columns
MEDIUM_FROM = 600               # px for four columns (healthy range under the result)
STATUS_WIDTH = 112
CHECK_WIDTH = 190
HEALTHY_WIDTH = 150
TOP = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop


@dataclass(frozen=True)
class ReportRow:
    key: str
    status: Status | None           # None: still checking (a muted "Checking…" instead of a badge)
    name: str
    result: str
    healthy: str = ''               # the healthy range in words: 'under 85 % in use'
    reason: str = ''                # shown under the check when the status is not good
    note: str = ''                  # a mono line under the check (an address)
    scale: object | None = None     # .low .high .band_low .band_high .low_text .high_text; None: no strip
    value: float | None = None      # where the tick sits on the scale
    value_text: str = ''            # the value with its unit, for the strip's tooltip


UNITS = (' %', ' °C', ' ms', ' Mbps', ' GB', ' TB', ' MB', ' KB', ' kbit/s', ' Mbit/s', ' Gbit/s')


def keep_units(text: str) -> str:
    """A number and its unit never split over two lines ('2 %' stays together)."""
    for unit in UNITS:
        text = text.replace(unit, '\u00a0' + unit[1:])
    return text


def mode_for(width: int) -> str:
    return WIDE if width >= WIDE_FROM else MEDIUM if width >= MEDIUM_FROM else NARROW


def _drop_layout(widget) -> None:
    """Remove a widget's layout but keep the widgets in it (they stay the widget's children)."""
    old = widget.layout()
    if old is None:
        return

    def empty(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.layout() is not None:
                empty(item.layout())
    empty(old)
    shiboken6.delete(old)


def _medium_weight(widget):
    font = widget.font()
    font.setWeight(QFont.Weight.Medium)
    widget.setFont(font)
    return widget


class _Row(QWidget):
    def __init__(self, checking: str, healthy_inline: str, parent=None):
        super().__init__(parent)
        self.checking_text, self.healthy_inline = checking, healthy_inline
        self.data: ReportRow | None = None
        self.mode = None
        self.status_cell = QWidget(self)                    # badge, or "Checking…" while the row is being read
        cell = QHBoxLayout(self.status_cell)
        cell.setContentsMargins(0, 0, 0, 0)
        self.badge = StatusBadge()
        self.checking = label(checking, 'small')
        self.checking.setMinimumHeight(theme.SIZE['badge'])
        cell.addWidget(self.badge, 0, TOP)
        cell.addWidget(self.checking, 0, TOP)
        cell.addStretch(1)
        self.status_cell.setMinimumHeight(theme.SIZE['badge'])
        self.name = label('', 'cell', wrap=True)
        self.note = tabular(label('', 'data', selectable=True), mono=True)
        self.result = _medium_weight(tabular(label('', 'cell', wrap=True, selectable=True)))
        self.healthy = tabular(label('', 'small', wrap=True))
        self.reason = label('', 'small', wrap=True)
        for widget, top in ((self.name, 3), (self.result, 3), (self.note, 0), (self.healthy, 4), (self.reason, 0)):
            widget.setAlignment(TOP)                        # wrapped text fills its cell; its first line meets
            widget.setContentsMargins(0, top, 0, 0)         # the badge's middle
        self.holder = QWidget(self)                         # the strip's column: the same width on every row
        self.holder.setFixedWidth(theme.SIZE['range'])
        self._holder_layout = QVBoxLayout(self.holder)
        self._holder_layout.setContentsMargins(0, 0, 0, 0)
        self.strip: RangeStrip | None = None
        self._scale = None
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

    # ----- content -----

    def show_row(self, row: ReportRow) -> None:
        self.data = row
        checking = row.status is None
        if not checking:
            self.badge.set_status(row.status, '' if row.status == Status.GOOD else row.reason)
        self.badge.setVisible(not checking)
        self.checking.setVisible(checking)
        self.name.setText(row.name)
        self.note.setText(row.note)
        self.note.setVisible(bool(row.note))
        self.result.setText('' if checking else keep_units(row.result))     # the status column says it
        restyle(self.result, 'role', 'small' if checking or row.status == Status.LIMITED else 'cell')
        self.reason.setText(keep_units(row.reason))
        self.reason.setVisible(bool(row.reason) and row.status not in (None, Status.GOOD))
        if row.scale != self._scale:
            if self.strip is not None:
                self._holder_layout.removeWidget(self.strip)
                self.strip.deleteLater()
                self.strip = None
            if row.scale is not None:
                s = row.scale
                self.strip = RangeStrip(s.low, s.high, s.band_low, s.band_high, s.low_text, s.high_text, row.healthy)
                self._holder_layout.addWidget(self.strip, 0, TOP)
            self._scale = row.scale
        has_strip = self.strip is not None and row.status not in (None, Status.LIMITED)
        if self.strip is not None:
            self.strip.set_value(row.value, row.status or Status.GOOD, row.value_text)
            self.strip.setVisible(has_strip)
        self.holder.setVisible(has_strip or self.mode != NARROW)
        self._show_healthy()
        self.setAccessibleName(f'{row.name}: {self.result.text()}')

    def _has_strip(self) -> bool:
        row = self.data
        return self.strip is not None and row is not None and row.status not in (None, Status.LIMITED)

    def _show_healthy(self):
        row = self.data
        if row is None:
            return
        text = row.healthy if self.mode == WIDE else self.healthy_inline.format(range=row.healthy)
        self.healthy.setText(keep_units(text) if row.healthy else '')
        self.healthy.setVisible(bool(row.healthy) and not (self.mode == NARROW and self._has_strip()))

    # ----- layout -----

    def place(self, mode: str) -> None:
        if mode == self.mode:
            return
        self.mode = mode
        _drop_layout(self)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, theme.SPACE[2], 0, theme.SPACE[2])
        grid.setVerticalSpacing(2)
        self.status_cell.setFixedWidth(STATUS_WIDTH if mode != NARROW else STATUS_WIDTH - 12)
        grid.addWidget(self.status_cell, 0, 0, TOP)
        if mode == NARROW:
            for widget in (self.name, self.note):
                widget.setMinimumWidth(0)
                widget.setMaximumWidth(16777215)
            self.healthy.setMinimumWidth(0)
            self.healthy.setMaximumWidth(16777215)
            grid.setHorizontalSpacing(theme.SPACE[3])
            column = QVBoxLayout()
            column.setSpacing(2)
            for widget in (self.name, self.note, self.result, self.healthy, self.reason):
                column.addWidget(widget)
            column.addSpacing(theme.SPACE[1])
            column.addWidget(self.holder, 0, TOP)
            grid.addLayout(column, 0, 1)
            grid.setColumnStretch(1, 1)
            self.holder.setVisible(self._has_strip())
        else:
            wide = mode == WIDE
            grid.setHorizontalSpacing(theme.SPACE[4] if wide else theme.SPACE[3])
            for widget in (self.name, self.note):
                widget.setFixedWidth(CHECK_WIDTH)
            name = QVBoxLayout()
            name.setSpacing(0)
            name.addWidget(self.name)
            name.addWidget(self.note)
            name.addStretch(1)
            grid.addLayout(name, 0, 1)
            if wide:
                self.healthy.setFixedWidth(HEALTHY_WIDTH)
                grid.addWidget(self.result, 0, 2)
                grid.addWidget(self.healthy, 0, 3)
                grid.addWidget(self.reason, 1, 1, 1, 3)
            else:
                self.healthy.setMinimumWidth(0)
                self.healthy.setMaximumWidth(16777215)
                result = QVBoxLayout()
                result.setSpacing(0)
                result.addWidget(self.result)
                result.addWidget(self.healthy)
                result.addStretch(1)
                grid.addLayout(result, 0, 2)
                grid.addWidget(self.reason, 1, 1, 1, 2)
            grid.setColumnStretch(2, 1)
            grid.addWidget(self.holder, 0, 4 if wide else 3, 2, 1, TOP)
            self.holder.setVisible(True)
        self._show_healthy()


class ReportTable(QWidget):
    """``ReportTable(heads, checking, healthy_inline)``; ``set_rows([ReportRow, …])`` (rows are kept by key and
    updated in place; a new set of keys lays the rows out again). ``heads`` are the five column names, ``checking`` the
    muted word for a row still being read, ``healthy_inline`` the healthy range under the result ('Healthy: {range}')
    when the table is too narrow for its own column."""

    def __init__(self, heads, checking: str, healthy_inline: str, parent=None):
        super().__init__(parent)
        self.heads = tuple(heads)
        self.checking, self.healthy_inline = checking, healthy_inline
        self.rows: dict[str, _Row] = {}
        self._keys: tuple[str, ...] = ()
        self.mode = NARROW
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(0)
        self.header = QWidget()
        self.column.addWidget(self.header)
        self.column.addWidget(rule(strong=True))
        self.body = QVBoxLayout()
        self.body.setSpacing(0)
        self.column.addLayout(self.body)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._place_header()

    def _place_header(self):
        _drop_layout(self.header)
        for child in self.header.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly):
            child.deleteLater()
        row = QHBoxLayout(self.header)
        row.setContentsMargins(0, 0, 0, theme.SPACE[2])
        wide = self.mode == WIDE
        row.setSpacing(theme.SPACE[4] if wide else theme.SPACE[3])
        status, check, result, healthy, where = (label(text, 'head') for text in self.heads)
        status.setFixedWidth(STATUS_WIDTH)
        check.setFixedWidth(CHECK_WIDTH)
        healthy.setFixedWidth(HEALTHY_WIDTH)
        where.setFixedWidth(theme.SIZE['range'])
        row.addWidget(status)
        row.addWidget(check)
        row.addWidget(result, 1)
        if wide:
            row.addWidget(healthy)
        else:
            healthy.deleteLater()
        row.addWidget(where)
        self.header.setVisible(self.mode != NARROW)

    def set_rows(self, rows) -> None:
        rows = list(rows)
        keys = tuple(row.key for row in rows)
        if keys != self._keys:
            for key, widget in self.rows.items():
                widget.deleteLater()
            while self.body.count():
                self.body.takeAt(0)
            self.rows = {}
            for number, row in enumerate(rows):
                if number:
                    self.body.addWidget(rule())
                widget = _Row(self.checking, self.healthy_inline, self)
                self.rows[row.key] = widget
                self.body.addWidget(widget)
            self.body.addWidget(rule())
            self._keys = keys
        for row in rows:
            self.rows[row.key].show_row(row)
            self.rows[row.key].place(self.mode)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        mode = mode_for(event.size().width())
        if mode != self.mode:
            self.mode = mode
            self._place_header()
            for row in self.rows.values():
                row.place(mode)


class ProblemLine(QWidget):
    """One inline line in the critical colour with its shape: something could not be done just now."""

    def __init__(self, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.SPACE[2])
        row.addWidget(Icon(theme.STATUS['critical']['icon'], 'status.critical'), 0, Qt.AlignmentFlag.AlignTop)
        self.message = label('', 'error', wrap=True, selectable=True)
        row.addWidget(self.message, 1)
        self.hide()

    def set_text(self, text: str):
        self.message.setText(text)
        self.setVisible(bool(text))


def split_sentence(text: str) -> tuple[str, str]:
    """The first sentence for the verdict line and the rest for the summary under it."""
    first, dot, rest = text.partition('. ')
    return (first + '.', rest.strip()) if dot and rest.strip() else (text, '')
