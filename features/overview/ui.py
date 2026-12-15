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
from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from core import theme
from core.jobs import Ticker
from core.verdict import Status, problems
from core.widgets import Icon, LimitedNote, VerdictHeader, label, scrolling_page

from . import logic, texts
from .report_table import ReportRow, ReportTable, keep_units

INTERVAL = 1.0      # seconds between readings


def split_sentence(text: str) -> tuple[str, str]:
    """The first sentence for the verdict line and the rest for the summary under it."""
    first, dot, rest = text.partition('. ')
    return (first + '.', rest.strip()) if dot and rest.strip() else (text, '')


def report_row(row: logic.Row) -> ReportRow:
    verdict = row.verdict
    return ReportRow(row.key, verdict.status, row.name, row.value, row.healthy,
                     '' if verdict.status == Status.GOOD else verdict.text, scale=row.scale, value=row.reading,
                     value_text=row.reading_text)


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


class OverviewPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self._sampler: logic.Sampler | None = None
        self.snapshot: logic.Snapshot | None = None

        outer = scrolling_page(self)
        # ----- loading: until the first reading -----
        self.loading = QWidget()
        column = QVBoxLayout(self.loading)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE[2])
        column.addWidget(label(texts.LOADING_TITLE, 'title'))
        self.loading_bar = QProgressBar()
        self.loading_bar.setProperty('role', 'progress')
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setMaximumWidth(360)
        column.addWidget(self.loading_bar)
        column.addWidget(label(texts.LOADING_TEXT, 'small'))
        outer.addWidget(self.loading)

        self.header = VerdictHeader()
        self.header.hide()
        outer.addWidget(self.header)
        self.problem = ProblemLine()
        outer.addWidget(self.problem)
        outer.addSpacing(theme.SPACE[2])
        self.table = ReportTable(texts.TABLE_HEAD, texts.CHECKING, texts.HEALTHY_INLINE)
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

    @property
    def rows(self):
        """The table's rows by key (for tests and the window)."""
        return self.table.rows

    def apply(self, snapshot: logic.Snapshot, now: float | None = None):
        self.snapshot = snapshot
        self.problem.set_text('')
        self.loading.hide()
        verdicts = [row.verdict for row in snapshot.rows]
        found = problems(verdicts)
        worst = found[0] if found else snapshot.verdict
        sentence, rest = split_sentence(worst.text)
        more = texts.MORE.format(count=len(found) - 1) if len(found) > 1 else ''
        self.header.set_verdict(worst.status, keep_units(sentence),
                                keep_units(' '.join(part for part in (rest, more) if part)))
        stamp = time.strftime('%H:%M:%S', time.localtime(time.time() if now is None else now))
        self.header.set_meta(texts.CHECKED.format(time=stamp))
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())
        self.table.set_rows([report_row(row) for row in snapshot.rows])
        self.table.show()
        limited = sum(1 for v in verdicts if v.status == Status.LIMITED)
        self.limited.set_text(texts.LIMITED_SOME.format(count=limited) if limited else '')
        self.limited.setVisible(bool(limited))

    def show_problem(self, message: str):
        text = texts.SAMPLE_FAILED.format(detail=message)
        if self.snapshot is None:                         # nothing read yet: the error is the page's verdict
            self.loading.hide()
            self.header.set_verdict(Status.CRITICAL, texts.ERROR_TITLE, texts.ERROR_RETRY.format(detail=message))
            self.header.show()
        else:
            self.problem.set_text(text)
