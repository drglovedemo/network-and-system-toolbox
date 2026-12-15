"""The Speed test page: the verdict large at the top left with Start test (primary) and Cancel at the top right, the
last result as a report table (download, upload, ping and jitter, each on its healthy range), then the history chart.
A test runs as a background job (``ctx.jobs``), so the window never freezes and Cancel stops the program at once.

States: empty (no test yet), running (title + thin progress bar + what the program is doing), error (what went
wrong), and Limited when librespeed-cli is missing (the reason and an Install button; Start is hidden).
The chart bakes colours, so the page calls its ``restyle()`` on ``theme_changed``.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QVBoxLayout, QSizePolicy, QWidget

from core import history as histories, theme
from core.checks import texts as checks_texts
from core.install_widget import InstallBox
from core.jobs import CANCELLED, DONE
from core.programs import LIBRESPEED, ProgramState
from core.verdict import Status
from core.widgets import PageState, ReportTable, VerdictHeader, button, label, scrolling_page, split_verdict

from . import logic, texts
from .chart import HistoryChart, LegendKey

TOOL = 'speedtest'


class SpeedPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.result = None                                  # (SpeedRow, Assessment) shown now
        self._rows: list[histories.SpeedRow] = []
        self._history_job = None
        self._now = time.time()
        self.rows: dict = {}                                # key -> core.widgets.ReportRow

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
        self.cancel = button(texts.CANCEL, on_click=self.cancel_test)
        self.cancel.hide()
        self.start = button(texts.START, 'primary', on_click=self.start_test, icon='arrow-down-up')
        buttons.addWidget(self.cancel)
        buttons.addWidget(self.start)
        actions.addLayout(buttons)
        actions.addStretch(1)
        top.addLayout(actions)
        outer.addLayout(top)
        self.message = label('', 'small', wrap=True)        # "Test cancelled. Nothing was saved."
        self.message.hide()
        outer.addWidget(self.message)

        # ----- without the helper program: Install (the header says Limited and why) -----
        self.missing = QWidget()
        missing = QVBoxLayout(self.missing)
        missing.setContentsMargins(0, 0, 0, 0)
        missing.setSpacing(theme.SPACE[1])
        self.install_box: InstallBox | None = None
        self._missing_layout = missing
        outer.addWidget(self.missing)
        self.missing.hide()

        # ----- the last result -----
        outer.addSpacing(theme.SPACE[2])
        self.table = ReportTable(texts.TABLE_HEAD.values())
        # Until core's fix: the table's own width changes must not resize it again (endless resize loop).
        self.table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.table.hide()
        outer.addWidget(self.table)
        self.note = label(texts.UNDER_REPORT_NOTE, 'small', wrap=True)
        self.note.hide()
        outer.addWidget(self.note)

        # ----- the history -----
        title = label(texts.HISTORY_HEADING, 'section')
        title.setIndent(0)
        outer.addSpacing(theme.SPACE[3])
        outer.addWidget(title)
        heading = QHBoxLayout()                             # under the title, so it fits the 720 px window
        heading.setSpacing(theme.SPACE[2])
        self.metric_choice = QComboBox()
        self.metric_choice.setAccessibleName(texts.METRIC_LABEL)
        for key, name in texts.METRICS.items():
            self.metric_choice.addItem(name, key)
        heading.addWidget(self.metric_choice)
        self.range_choice = QComboBox()
        self.range_choice.setAccessibleName(texts.RANGE_LABEL)
        for key, name in texts.RANGES.items():
            self.range_choice.addItem(name, key)
        self.range_choice.setCurrentIndex(max(0, self.range_choice.findData(logic.DEFAULT_RANGE)))
        heading.addWidget(self.range_choice)
        heading.addStretch(1)
        outer.addLayout(heading)
        self.chart = HistoryChart()
        outer.addWidget(self.chart, 1)
        self.legend = QWidget()
        legend = QHBoxLayout(self.legend)
        legend.setContentsMargins(0, 0, 0, 0)
        legend.setSpacing(theme.SPACE[1])
        self.legend_words = []
        for role in ('line', 'second'):
            legend.addWidget(LegendKey(role), 0, Qt.AlignmentFlag.AlignVCenter)
            word = label('', 'small')
            legend.addWidget(word)
            legend.addSpacing(theme.SPACE[3])
            self.legend_words.append(word)
        legend.addStretch(1)
        outer.addWidget(self.legend)
        self.summary = label(role='small', wrap=True)
        outer.addWidget(self.summary)
        self.history_problem = label(role='error', wrap=True)
        self.history_problem.hide()
        outer.addWidget(self.history_problem)
        outer.addStretch(0)                                 # takes the spare room while there is no chart
        self._outer, self._spare = outer, outer.count() - 1
        self.metric_choice.currentIndexChanged.connect(self._redraw)
        self.range_choice.currentIndexChanged.connect(self._redraw)
        self._legend()
        self._show_empty()
        ctx.theme.theme_changed.connect(self.restyle)

    def restyle(self):
        """After a light/dark switch: the chart's baked pens (the rest follows the style sheet)."""
        self.chart.restyle()
        self.update()

    # ----- the program is there or not -----

    def _program_state(self) -> ProgramState:
        system = self.ctx.platform
        return ProgramState(LIBRESPEED, system.program_path(logic.PROGRAM), system.name)

    def refresh_program(self):
        state = self._program_state()
        missing = not state.found
        running = self.job is not None and self.job.active
        self.missing.setVisible(missing)
        self.start.setVisible(not missing)
        self.start.setEnabled(not missing and not running)
        if missing:
            self.state.clear()
            self.header.set_verdict(Status.LIMITED, texts.LIMITED_TITLE, checks_texts.NOT_INSTALLED)
            self.header.show()
            if state.installable_here and self.install_box is None:
                self.install_box = InstallBox(self.ctx, state)
                self.install_box.installed.connect(self._installed)
                self._missing_layout.addWidget(self.install_box)
                self._missing_layout.addWidget(label(state.where_from, 'small', wrap=True))

    def _installed(self, _path):
        self.missing.hide()
        self.start.show()
        self.start.setEnabled(not (self.job is not None and self.job.active))
        self._show_last()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_program()
        self.load_history()

    # ----- running a test -----

    def start_test(self):
        if self.job is not None and self.job.active:
            return
        self.message.hide()
        self.start.setEnabled(False)
        self.cancel.show()
        self.header.hide()
        self.state.loading(texts.RUNNING_TITLE, checks_texts.CHOOSING_SERVER)
        system, settings = self.ctx.platform, self.ctx.settings
        job = self.ctx.jobs.submit(texts.JOB_TITLE, TOOL,
                                   lambda job: logic.run_test(system, settings, job, histories.History()), start=False)
        job.changed.connect(self._progress)
        job.finished.connect(self._finished)
        self.job = job
        job.start()

    def cancel_test(self):
        if self.job is not None:
            self.job.cancel()

    def stop(self):
        """Called by the window when it closes: stop a running test."""
        self.cancel_test()

    def _progress(self):
        job = self.job
        if job is None or not job.active:
            return
        self.state.loading(texts.RUNNING_TITLE, job.message or checks_texts.CHOOSING_SERVER, job.progress)

    def _finished(self, outcome):
        job = self.job
        self.cancel.hide()
        self.start.setEnabled(self._program_state().found)
        if job.state == DONE and outcome is not None:
            self.show_result(outcome.row, outcome.assessment)
            if outcome.saved_problem:
                self._history_problem(texts.SAVE_FAILED.format(detail=outcome.saved_problem))
            else:
                self.load_history()
        elif job.state == CANCELLED:
            self._show_last()
            self.message.setText(texts.TEST_CANCELLED)
            self.message.show()
        else:
            self.header.hide()
            self.state.error(texts.ERROR_TITLE, job.error)
        self.refresh_program()

    def _history_problem(self, text: str):
        self.history_problem.setText(text)
        self.history_problem.show()

    # ----- showing a result -----

    def _show_empty(self):
        self.header.hide()
        self.table.hide()
        self.note.hide()
        self.state.empty(texts.EMPTY_TITLE, texts.NO_TEST_YET)

    def _show_last(self):
        """Back to what was shown before a test started: the last result, or the empty state."""
        if self.result is not None:
            self.show_result(*self.result)
        else:
            self._show_empty()

    def show_result(self, row: histories.SpeedRow, assessment: logic.Assessment | None = None):
        assessment = assessment or logic.assess(row)
        self.result = (row, assessment)
        verdict = assessment.verdict
        connection = texts.CONNECTION_KINDS.get(row.connection, texts.CONNECTION_KINDS['unknown'])
        when = time.strftime('%Y-%m-%d %H:%M', time.localtime(row.time))
        self.header.set_verdict(verdict.status, *split_verdict(verdict.text),
                                texts.META.format(when=when, server=row.server, connection=connection))
        self.state.clear()
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())
        self.table.clear()
        self.rows = {r.key: self.table.add_row(r.status, r.name, r.value, r.healthy, r.reason, r.scale, r.reason)
                     for r in logic.readings(row)}
        self.table.show()
        self.note.setVisible(logic.under_reporting_note(row))

    # ----- the history -----

    def load_history(self):
        """Read the history on a background job (a locked file must never freeze the window). Only the newest
        request counts: an older one that ends later is ignored."""
        def read(job):
            return histories.History().speedtests(0), time.time()

        job = self.ctx.jobs.submit(texts.HISTORY_HEADING, TOOL, read, start=False)
        job.finished.connect(self._history_loaded)
        self._history_job = job
        job.start()

    def _history_loaded(self, result):
        job = self.sender()
        if job is not self._history_job:
            return
        if result is None:
            self.history_problem.setText(texts.HISTORY_FAILED.format(detail=job.error))
            self.history_problem.setVisible(bool(job.error))
            return
        self._rows, self._now = result
        self.history_problem.hide()
        running = self.job is not None and self.job.active
        if self.result is None and self._rows and not running:
            self.show_result(self._rows[-1])                # the page opens with the last saved test
            self.refresh_program()
        self._redraw()

    def _redraw(self):
        metric, range_key = self.metric_choice.currentData(), self.range_choice.currentData()
        since = logic.since_for(range_key, self._now)
        rows = [r for r in self._rows if r.time >= since]
        self.chart.set_metric(metric)
        self.chart.show_rows(rows, since, self._now)
        self._legend()
        self.chart.setVisible(bool(rows))                   # nothing to draw: the sentence below says so
        self.legend.setVisible(bool(rows))
        self._outer.setStretch(self._spare, 0 if rows else 1)
        if not rows:
            self.summary.setText(texts.NO_HISTORY)
        elif len(rows) == 1:
            self.summary.setText(texts.SUMMARY_ONE)
        else:
            summary = logic.summarise(rows)
            self.summary.setText(texts.SUMMARY.format(count=summary.count, download=logic.format_mbps(summary.download),
                                                      upload=logic.format_mbps(summary.upload),
                                                      ping=logic.format_ms(summary.ping)))

    def _legend(self):
        speed = self.metric_choice.currentData() == 'speed'
        words = (texts.LEGEND_DOWNLOAD, texts.LEGEND_UPLOAD) if speed else (texts.LEGEND_PING, texts.LEGEND_JITTER)
        for widget, word in zip(self.legend_words, words):
            widget.setText(word)
