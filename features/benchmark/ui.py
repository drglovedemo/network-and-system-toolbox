"""The Benchmark page: the verdict large at the top left with Run benchmark (the one primary button) and Cancel at the
top right, then a report table (one row per test: the speed, how it compares with your usual, where it sits on a range
strip), a note about what could not run, and the table of earlier runs. The test runs as a background job
(``ctx.jobs``), so the window never freezes; Cancel stops it within a fraction of a second, deletes the scratch file
and keeps nothing.

States: empty (no run yet, with what the test does), running (title + thin progress bar + the part running now),
result, error (what went wrong + Try again). The page opens with the newest saved run. Colours come from the style
sheet (or are read while painting), so a light/dark switch needs no slot.
"""
from __future__ import annotations

import textwrap

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from core import history as histories, theme
from core.jobs import CANCELLED, DONE
from core.verdict import Status
from core.widgets import (LimitedNote, PageState, ReportTable, VerdictHeader, button, label, scrolling_page,
                          split_verdict, tabular, tidy_table)

from . import logic, texts

TOOL = 'benchmark'
HISTORY_ROWS = 10


class BenchmarkPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.report: logic.Report | None = None
        self.runs: list = []
        self._history_job = None
        self.rows: dict = {}

        outer = scrolling_page(self)
        top = QHBoxLayout()
        top.setSpacing(theme.SPACE[4])
        left = QVBoxLayout()
        left.setSpacing(theme.SPACE[3])
        self.header = VerdictHeader()
        self.header.hide()
        left.addWidget(self.header)
        self.state = PageState()
        left.addWidget(self.state)
        top.addLayout(left, 1)
        actions = QVBoxLayout()
        buttons = QHBoxLayout()
        buttons.setSpacing(theme.SPACE[2])
        self.cancel_button = button(texts.CANCEL, on_click=self.cancel)
        self.cancel_button.hide()
        self.start_button = button(texts.START, 'primary', on_click=self.start, icon='hard-drive-download')
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.start_button)
        actions.addLayout(buttons)
        actions.addStretch(1)
        top.addLayout(actions)
        outer.addLayout(top)
        self.message = label('', 'small', wrap=True)
        self.message.hide()
        outer.addWidget(self.message)

        outer.addSpacing(theme.SPACE[2])
        self.table = ReportTable(texts.HEADERS.values())
        self.table.hide()
        outer.addWidget(self.table)
        self.limited = LimitedNote()
        self.limited.hide()
        outer.addWidget(self.limited)
        self.note = label(texts.UNDER_REPORT_NOTE, 'small', wrap=True)
        self.note.hide()
        outer.addWidget(self.note)

        heading = label(texts.HISTORY_HEADING, 'section')
        outer.addSpacing(theme.SPACE[3])
        outer.addWidget(heading)
        self.history = QTableWidget(0, len(texts.HISTORY_HEADERS))
        self.history.setHorizontalHeaderLabels([textwrap.fill(h, 11) for h in texts.HISTORY_HEADERS.values()])
        for column in range(1, self.history.columnCount()):          # numbers sit right, so their headings do too
            self.history.horizontalHeaderItem(column).setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        tidy_table(self.history)
        self.history.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.history.setAccessibleName(texts.HISTORY_HEADING)
        self.history.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.history.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        header = self.history.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setMinimumSectionSize(96)                  # narrower than that the table scrolls sideways
        header.setFixedHeight(2 * 18 + theme.SPACE[2])    # two lines: the longer Spanish headings wrap
        self.history.setWordWrap(False)
        self.history.hide()
        outer.addWidget(self.history)
        self.summary = label('', 'small', wrap=True)
        outer.addWidget(self.summary)
        self.history_problem = label('', role='error', wrap=True)
        self.history_problem.hide()
        outer.addWidget(self.history_problem)
        outer.addStretch(1)
        self._show_empty()

    # ----- the page opens: the newest saved run -----

    def showEvent(self, event):
        super().showEvent(event)
        self.load_history()

    def load_history(self):
        """Read the history on a background job (a locked file must never freeze the window)."""
        def read(job):
            return histories.History().benchmarks(0)
        job = self.ctx.jobs.submit(texts.HISTORY_HEADING, TOOL, read, start=False)
        job.finished.connect(self._history_loaded)
        self._history_job = job
        job.start()

    def _history_loaded(self, runs):
        job = self.sender()
        if job is not self._history_job:
            return
        if runs is None:
            self.history_problem.setText(texts.HISTORY_FAILED.format(detail=job.error))
            self.history_problem.setVisible(bool(job.error))
            return
        self.history_problem.hide()
        self.runs = list(runs)
        self._fill_history()
        running = self.job is not None and self.job.active
        if self.report is None and self.runs and not running and self.state.kind != 'error':
            self.show_report(logic.last_report(self.runs))

    def _fill_history(self):
        rows = logic.table_rows(self.runs, HISTORY_ROWS)
        self.history.setRowCount(len(rows))
        for r, cells in enumerate(rows):
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if c:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.history.setItem(r, c, item)
        tabular(self.history)
        self.history.setFixedHeight(self.history.horizontalHeader().height() + theme.SIZE['row'] * len(rows) + 2 +
                                    self.history.horizontalScrollBar().sizeHint().height())
        self.history.setVisible(bool(rows))
        self.summary.setText(texts.HISTORY_COUNT.format(count=len(self.runs)) if rows else texts.NO_HISTORY)

    # ----- running -----

    def start(self):
        if self.job is not None and self.job.active:
            return
        self.message.hide()
        self.start_button.setEnabled(False)
        self.cancel_button.show()
        self.header.hide()
        self.table.hide()
        self.limited.hide()
        self.note.hide()
        self.state.loading(texts.RUNNING_TITLE, texts.STAGES['cpu_single'], 0)
        system, settings = self.ctx.platform, self.ctx.settings
        days = float(settings.get('history_days', 365)) if settings is not None else 365.0
        job = self.ctx.jobs.submit(texts.JOB_TITLE, TOOL,
                                   lambda job: logic.run(system, logic.QUICK, job, histories.History(), days),
                                   start=False)
        job.changed.connect(self._progress)
        job.finished.connect(self._finished)
        self.job = job
        job.start()

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    def stop(self):
        """Called by the window when it closes: stop a running test (its scratch file is deleted on the way out)."""
        self.cancel()

    def _progress(self):
        job = self.job
        if job is not None and job.active:
            self.state.loading(texts.RUNNING_TITLE, job.message or texts.STAGES['cpu_single'], job.progress)

    def _finished(self, outcome):
        job = self.job
        self.cancel_button.hide()
        self.start_button.setEnabled(True)
        if job.state == DONE and outcome is not None:
            self.show_report(outcome.report)
            if outcome.row is not None:
                self.runs = list(outcome.earlier) + [outcome.row]
                self._fill_history()
        elif job.state == CANCELLED:
            if self.report is not None:
                self.show_report(self.report)
            else:
                self._show_empty()
            self.message.setText(texts.CANCELLED_NOTE)
            self.message.show()
        else:
            self.header.hide()
            self.state.error(texts.ERROR_TITLE, texts.ERROR_WHAT.format(detail=job.error))     # Run benchmark is the retry

    # ----- showing a result -----

    def _show_empty(self):
        self.header.hide()
        self.table.hide()
        self.limited.hide()
        self.note.hide()
        self.state.empty(texts.EMPTY_TITLE, texts.EMPTY_SENTENCE)

    def show_report(self, report: logic.Report):
        self.report = report
        headline, rest = split_verdict(report.verdict.text)
        meta = ' · '.join(p for p in (report.meta, report.saved) if p)
        self.header.set_verdict(report.verdict.status, headline, rest, meta)
        self.state.clear()
        self.header.show()
        self.table.clear()
        self.rows = {}
        for row in report.rows:
            reasons = tuple(p for p in (row.reason, row.detail if row.status != Status.LIMITED else '') if p)
            self.rows[row.key] = self.table.add_row(row.status, row.name, row.value, row.healthy, reasons, row.scale,
                                                    row.reason)
        self.table.show()
        self.limited.set_text(report.note)
        self.limited.setVisible(bool(report.note))
        self.note.show()
        self.setAccessibleDescription(self.header.accessibleName())
