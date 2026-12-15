"""TEMPORARY (TODO, redesign push 2): replace with the shared ``core.widgets.ReportTable`` and delete this file.

The report table of this page (DESIGN.md "Report table"): Status | Check | Result | Healthy range | Where it sits,
a strong rule under the header, a rule between rows, the reason (small, muted) under the check for rows that are not
good, and a range strip where the reading has an honest scale. Built only from the shared widgets; every colour comes
from the style sheet or is read while painting, so a light/dark switch needs nothing here.

A narrow window drops columns instead of squeezing them: first the healthy range in words (the strip still shows it),
then the strips (the words come back)."""
from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QWidget

from core import theme
from core.verdict import Status
from core.widgets import RangeStrip, StatusBadge, label, rule, tabular

STATUS, CHECK, RESULT, HEALTHY, WHERE = range(5)
WIDE, MEDIUM = 860, 640                 # px of table width: below WIDE no healthy-range words, below MEDIUM no strips
TOP = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
FILL = Qt.AlignmentFlag.AlignTop     # words fill their column's width (a left alignment would keep them narrow)


class ReportTable(QWidget):
    def __init__(self, headers, parent=None):
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(theme.SPACE[4])
        self.grid.setVerticalSpacing(0)
        self.grid.setColumnMinimumWidth(STATUS, 104)
        for column, stretch in ((CHECK, 3), (RESULT, 2), (HEALTHY, 2)):
            self.grid.setColumnStretch(column, stretch)
        self.heads = [label(text, 'head', wrap=True) for text in headers]
        for column, head in enumerate(self.heads):
            self.grid.addWidget(head, 0, column, FILL)
        self.grid.setRowMinimumHeight(1, theme.SPACE[2])
        self.grid.addWidget(rule(strong=True), 2, 0, 1, 5)
        self._row = 3
        self._rows: list[list] = []         # widgets of each row, to clear and to hide columns
        self._strips: list = []
        self._healthy: list = []
        self._whys: list = []               # reason lines: a grid does not grow a row for a wrapped, spanning label
        self._level = 0

    def clear(self) -> None:
        for widgets in self._rows:
            for widget in widgets:
                self.grid.removeWidget(widget)
                widget.deleteLater()
        self._rows, self._strips, self._healthy, self._whys = [], [], [], []
        self._row = 3

    def add_row(self, status: Status | None, name: str, result: str, healthy: str, reasons=(), scale=None,
                badge_reason: str = '') -> SimpleNamespace:
        """One check. ``status`` None = a plain number that is not judged (no badge). ``scale``: an object with
        low, high, band_low, band_high, low_text, high_text, value, value_text (None: no strip). Returns the row's
        widgets (badge, name, result, healthy, strip, why; None where there is none)."""
        row = self._row
        widgets = []
        found = SimpleNamespace(badge=None, strip=None, why=None)
        gap = QWidget()
        gap.setFixedHeight(theme.SPACE[2])
        self.grid.addWidget(gap, row, 0)
        widgets.append(gap)
        line = row + 1
        if status is not None:
            badge = StatusBadge(status, badge_reason)
            self.grid.addWidget(badge, line, STATUS, TOP)
            widgets.append(badge)
            found.badge = badge
        cells = [(label(name, 'cell', wrap=True), CHECK),
                 (tabular(label(result, 'dim' if status == Status.LIMITED else 'cell', wrap=True, selectable=True)),
                  RESULT),
                 (tabular(label(healthy, 'small', wrap=True)), HEALTHY)]
        for widget, column in cells:
            widget.setMinimumHeight(theme.SIZE['badge'])
            self.grid.addWidget(widget, line, column, FILL)
            widgets.append(widget)
        self._healthy.append(cells[2][0])
        found.name, found.result, found.healthy = (widget for widget, _ in cells)
        if scale is not None:
            strip = RangeStrip(scale.low, scale.high, scale.band_low, scale.band_high, scale.low_text,
                               scale.high_text)
            strip.set_value(scale.value, status or Status.GOOD, scale.value_text)
            strip.setAccessibleName(f'{name}: {strip.toolTip()}')
            self.grid.addWidget(strip, line, WHERE, 2, 1, TOP)
            widgets.append(strip)
            self._strips.append(strip)
            found.strip = strip
        text = ' '.join(r for r in reasons if r)
        if text:
            why = label(text, 'small', wrap=True, selectable=True)
            self.grid.addWidget(why, line + 1, CHECK, 1, 3, FILL)
            widgets.append(why)
            found.why = why
            self._whys.append(why)
        end = QWidget()
        end.setFixedHeight(theme.SPACE[2])
        self.grid.addWidget(end, line + 2, 0)
        separator = rule()
        self.grid.addWidget(separator, line + 3, 0, 1, 5)
        widgets += [end, separator]
        self._rows.append(widgets)
        self._row = line + 4
        self._apply()
        return found

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_reasons()

    def _fit_reasons(self) -> None:
        """Give each reason line the height its words need at its width now (the children are laid out already)."""
        for why in self._whys:
            needed = why.heightForWidth(why.width()) if why.width() > 0 else -1
            if needed > 0 and why.minimumHeight() != needed:
                why.setMinimumHeight(needed)

    def fit(self, width: int) -> None:
        """Choose which columns show for this width of table."""
        level = 0 if width >= WIDE else 1 if width >= MEDIUM else 2
        if level != self._level:
            self._level = level
            self._apply()

    def _apply(self) -> None:
        words = self._level != 1
        strips = self._level < 2
        self.heads[HEALTHY].setVisible(words)
        self.grid.setColumnStretch(HEALTHY, 2 if words else 0)
        self.heads[WHERE].setVisible(strips and bool(self._strips))
        for widget in self._healthy:
            widget.setVisible(words)
        for strip in self._strips:
            strip.setVisible(strips)
