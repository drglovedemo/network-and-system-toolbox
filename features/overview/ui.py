"""The Overview page: the verdict large at the top left, then the report table (one row per part: status, check,
result, healthy range, and where the reading sits on its range strip), and the Limited note when some part can't be
read. The numbers come from ``logic.Sampler`` once a second on a background thread (``core.jobs.Ticker``); this page
only shows them. Sampling runs only while the page is visible.

Colours come only from the style sheet and the shared widgets (nothing here keeps one), so a light/dark switch needs
no work on this page.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import theme
from core.jobs import Ticker
from core.verdict import Status, problems
from core.widgets import (LimitedNote, PageState, ReportTable, VerdictHeader, label, restyle, scrolling_page,
                          split_verdict)

from . import logic, texts

INTERVAL = 1.0      # seconds between readings


def _shape(rows) -> tuple:
    """What decides the table's widgets (a badge, a reason line, a strip): the same shape is updated in place."""
    return tuple((r.key, r.verdict.status == Status.LIMITED, r.verdict.status != Status.GOOD, r.scale is not None)
                 for r in rows)


class OverviewPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self._sampler: logic.Sampler | None = None
        self.snapshot: logic.Snapshot | None = None
        self._shape = None
        self.rows: dict = {}                                # key -> core.widgets.ReportRow

        outer = scrolling_page(self)
        self.state = PageState()
        self.state.loading(texts.LOADING_TITLE, texts.LOADING_TEXT)
        outer.addWidget(self.state)
        self.header = VerdictHeader()
        self.header.hide()
        outer.addWidget(self.header)
        self.problem = label('', 'error', wrap=True, selectable=True)
        self.problem.hide()
        outer.addWidget(self.problem)
        outer.addSpacing(theme.SPACE[2])
        self.table = ReportTable(texts.TABLE_HEAD.values())
        # Until core's fix: the table's own width changes must not resize it again (endless resize loop).
        self.table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.table.hide()
        outer.addWidget(self.table)
        self.limited = LimitedNote()
        self.limited.hide()
        outer.addWidget(self.limited)
        outer.addStretch(1)

        self.ticker = Ticker(self._read, INTERVAL, parent=self)
        self.ticker.ticked.connect(self.apply)
        self.ticker.failed.connect(self.show_problem)

    # ----- runs on the ticker's thread -----

    def _read(self) -> logic.Snapshot:
        if self._sampler is None:
            self._sampler = logic.Sampler(self.ctx.platform)
        return self._sampler.sample()

    # ----- window thread -----

    def showEvent(self, event):
        super().showEvent(event)
        self.ticker.start()

    def hideEvent(self, event):
        self.ticker.stop()
        super().hideEvent(event)

    def stop(self):
        """Called by the window when it closes."""
        self.ticker.stop()

    def apply(self, snapshot: logic.Snapshot, now: float | None = None):
        self.snapshot = snapshot
        self.problem.hide()
        self.state.clear()
        verdicts = [row.verdict for row in snapshot.rows]
        found = problems(verdicts)
        worst = found[0] if found else snapshot.verdict
        headline, rest = split_verdict(worst.text)
        more = texts.MORE.format(count=len(found) - 1) if len(found) > 1 else ''
        self.header.set_verdict(worst.status, headline, ' '.join(part for part in (rest, more) if part))
        stamp = time.strftime('%H:%M:%S', time.localtime(time.time() if now is None else now))
        self.header.set_meta(texts.CHECKED.format(time=stamp))
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())
        self._show_rows(snapshot.rows)
        limited = sum(1 for v in verdicts if v.status == Status.LIMITED)
        self.limited.set_text(texts.LIMITED_SOME.format(count=limited) if limited else '')
        self.limited.setVisible(bool(limited))

    def _show_rows(self, rows):
        """Rebuild the table when its rows change (a drive plugged in); otherwise update the numbers in place, so
        a reading every second does not rebuild every widget."""
        shape = _shape(rows)
        if shape != self._shape:
            self.table.clear()
            self.rows = {}
            for row in rows:
                status = row.verdict.status
                reason = '' if status == Status.GOOD else row.verdict.text
                self.rows[row.key] = self.table.add_row(status, row.name, row.value, row.healthy, reason, row.scale,
                                                        reason)
            self._shape = shape
            self.table.show()
            return
        for row in rows:
            widgets, status = self.rows[row.key], row.verdict.status
            reason = '' if status == Status.GOOD else row.verdict.text
            widgets.badge.set_status(status, reason)
            widgets.result.setText(row.value)
            widgets.healthy.setText(row.healthy)
            if widgets.why is not None:
                widgets.why.setText(reason)
            if widgets.strip is not None:
                widgets.strip.set_value(row.scale.value, status, row.scale.value_text)
            restyle(widgets.result, 'role', 'result-muted' if status == Status.LIMITED else 'result')

    def show_problem(self, message: str):
        if self.snapshot is None:                         # nothing read yet: the error is the page's state
            self.state.error(texts.ERROR_TITLE, texts.ERROR_RETRY.format(detail=message))
        else:
            self.problem.setText(texts.SAMPLE_FAILED.format(detail=message))
            self.problem.show()
