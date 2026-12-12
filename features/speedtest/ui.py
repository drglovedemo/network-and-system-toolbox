"""The Speed test page: the verdict large at the top left, the Start / Cancel buttons with progress, the last result
as rows, then the history chart. A test runs as a background job (``ctx.jobs``), so the window never freezes and
Cancel stops the program at once. Without librespeed-cli the page shows the grey "Limited" badge with the reason and
an Install button instead of Start.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from core import history as histories
from core.checks import texts as checks_texts
from core.install_widget import InstallBox
from core.jobs import CANCELLED, DONE
from core.programs import LIBRESPEED, ProgramState
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, button, label, line, restyle

from . import logic, texts
from .chart import PRIMARY_COLOUR, SECONDARY_COLOUR, HistoryChart

TOOL = 'speedtest'


class SpeedPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self._rows: list[histories.SpeedRow] = []
        self._history_job = None
        self._now = time.time()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 18)
        outer.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.status = label(status_label(Status.GOOD), 'verdict')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.verdict = label('', 'verdict', wrap=True)
        head.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(self.verdict, 1)
        outer.addLayout(head)
        self.status.hide()
        self.verdict.hide()
        self.empty = label(texts.NO_TEST_YET, 'dim', wrap=True)         # until there is a result
        outer.addWidget(self.empty)
        self.details = label(role='dim', wrap=True)
        self.details.hide()
        outer.addWidget(self.details)
        self.problem = label(role='error', wrap=True)
        self.problem.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.problem.hide()
        outer.addWidget(self.problem)

        # ----- without the helper program: Limited + the reason + Install -----
        self.missing = QWidget()
        missing = QVBoxLayout(self.missing)
        missing.setContentsMargins(0, 0, 0, 0)
        missing.setSpacing(6)
        badge_row = QHBoxLayout()
        self.badge = StatusBadge(Status.LIMITED, checks_texts.NOT_INSTALLED)
        badge_row.addWidget(self.badge)
        badge_row.addWidget(label(checks_texts.NOT_INSTALLED, wrap=True), 1)
        missing.addLayout(badge_row)
        self.install_box: InstallBox | None = None
        self._missing_layout = missing
        outer.addWidget(self.missing)
        self.missing.hide()

        # ----- start, cancel, progress -----
        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.start = button(texts.START, 'primary', on_click=self.start_test)
        self.cancel = button(texts.CANCEL, on_click=self.cancel_test)
        self.cancel.hide()
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(260)
        self.progress.hide()
        self.message = label(role='dim')
        controls.addWidget(self.start)
        controls.addWidget(self.cancel)
        controls.addWidget(self.progress)
        controls.addWidget(self.message, 1)
        outer.addLayout(controls)
        outer.addWidget(line())

        # ----- the last result -----
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        self.values: dict[str, object] = {}
        for number, (key, name) in enumerate((('download', texts.ROW_DOWNLOAD), ('upload', texts.ROW_UPLOAD),
                                              ('ping', texts.ROW_PING), ('jitter', texts.ROW_JITTER),
                                              ('server', texts.ROW_SERVER), ('connection', texts.ROW_CONNECTION),
                                              ('when', texts.ROW_WHEN))):
            self.values[key] = label(texts.NOT_MEASURED, selectable=True)
            grid.addWidget(label(name, 'dim'), number, 0)
            grid.addWidget(self.values[key], number, 1)
        outer.addLayout(grid)
        self.note = label(texts.UNDER_REPORT_NOTE, 'dim', wrap=True)
        self.note.hide()
        outer.addWidget(self.note)

        # ----- the history -----
        outer.addWidget(label(texts.HISTORY_HEADING, 'section'))
        chart_controls = QHBoxLayout()
        chart_controls.addWidget(label(texts.METRIC_LABEL, 'dim'))
        self.metric_choice = QComboBox()
        self.metric_choice.setAccessibleName(texts.METRIC_LABEL)
        for key, name in texts.METRICS.items():
            self.metric_choice.addItem(name, key)
        chart_controls.addWidget(self.metric_choice)
        chart_controls.addWidget(label(texts.RANGE_LABEL, 'dim'))
        self.range_choice = QComboBox()
        self.range_choice.setAccessibleName(texts.RANGE_LABEL)
        for key, name in texts.RANGES.items():
            self.range_choice.addItem(name, key)
        self.range_choice.setCurrentIndex(max(0, self.range_choice.findData(logic.DEFAULT_RANGE)))
        chart_controls.addWidget(self.range_choice)
        chart_controls.addStretch(1)
        outer.addLayout(chart_controls)
        self.chart = HistoryChart()
        outer.addWidget(self.chart, 1)
        self.legend = label(role='dim', wrap=True)
        self.legend.setTextFormat(Qt.TextFormat.RichText)
        outer.addWidget(self.legend)
        self.summary = label(role='dim', wrap=True)
        outer.addWidget(self.summary)
        self.history_problem = label(role='error', wrap=True)
        self.history_problem.hide()
        outer.addWidget(self.history_problem)
        self.metric_choice.currentIndexChanged.connect(self._redraw)
        self.range_choice.currentIndexChanged.connect(self._redraw)
        self._legend()

    # ----- the program is there or not -----

    def _program_state(self) -> ProgramState:
        system = self.ctx.platform
        return ProgramState(LIBRESPEED, system.program_path(logic.PROGRAM), system.name)

    def refresh_program(self):
        state = self._program_state()
        missing = not state.found
        running = self.job is not None and self.job.active
        self.missing.setVisible(missing)
        self.start.setEnabled(not missing and not running)
        if missing and state.installable_here and self.install_box is None:
            self.install_box = InstallBox(self.ctx, state)
            self.install_box.installed.connect(self._installed)
            self._missing_layout.addWidget(self.install_box)
            self._missing_layout.addWidget(label(state.where_from, 'dim', wrap=True))

    def _installed(self, _path):
        self.missing.hide()
        self.start.setEnabled(not (self.job is not None and self.job.active))

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_program()
        self.load_history()

    # ----- running a test -----

    def start_test(self):
        if self.job is not None and self.job.active:
            return
        self.problem.hide()
        self.start.setEnabled(False)
        self.cancel.show()
        self.progress.setRange(0, 0)
        self.progress.show()
        self.message.setText(checks_texts.CHOOSING_SERVER)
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
        if job.progress is None:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(round(job.progress))
        self.message.setText(job.message)

    def _finished(self, outcome):
        job = self.job
        self.progress.hide()
        self.cancel.hide()
        self.start.setEnabled(self._program_state().found)
        if job.state == DONE and outcome is not None:
            self.message.setText('')
            self.show_result(outcome.row, outcome.assessment)
            if outcome.saved_problem:
                self._problem(texts.SAVE_FAILED.format(detail=outcome.saved_problem))
            else:
                self.load_history()
        elif job.state == CANCELLED:
            self.message.setText(texts.TEST_CANCELLED)
        else:
            self.message.setText('')
            self._problem(job.error)
        self.refresh_program()

    def _problem(self, text: str):
        self.problem.setText(text)
        self.problem.show()

    # ----- showing a result -----

    def show_result(self, row: histories.SpeedRow, assessment: logic.Assessment | None = None):
        assessment = assessment or logic.assess(row)
        verdict = assessment.verdict
        self.status.setText(status_label(verdict.status))
        restyle(self.status, 'verdict', verdict.status.value)
        self.status.show()
        self.verdict.show()
        self.empty.hide()
        self.verdict.setText(verdict.text)
        self.setAccessibleDescription(f'{status_label(verdict.status)}. {verdict.text}')
        self.details.setText('\n'.join(assessment.details))
        self.details.setVisible(bool(assessment.details))
        self.values['download'].setText(texts.MBPS.format(value=logic.format_mbps(row.download)))
        self.values['upload'].setText(texts.MBPS.format(value=logic.format_mbps(row.upload)))
        self.values['ping'].setText(texts.MS.format(value=logic.format_ms(row.ping)))
        self.values['jitter'].setText(texts.MS.format(value=logic.format_ms(row.jitter)))
        self.values['server'].setText(row.server)
        self.values['connection'].setText(texts.CONNECTION_KINDS.get(row.connection, texts.CONNECTION_KINDS['unknown']))
        self.values['when'].setText(time.strftime('%Y-%m-%d %H:%M', time.localtime(row.time)))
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
        if self.status.isHidden() and self._rows and not (self.job and self.job.active):
            self.show_result(self._rows[-1])           # the page opens with the last saved test
        self._redraw()

    def _redraw(self):
        metric, range_key = self.metric_choice.currentData(), self.range_choice.currentData()
        since = logic.since_for(range_key, self._now)
        rows = [r for r in self._rows if r.time >= since]
        self.chart.set_metric(metric)
        self.chart.show_rows(rows, since, self._now)
        self._legend()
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
        first, second = (texts.LEGEND_DOWNLOAD, texts.LEGEND_UPLOAD) if speed else (texts.LEGEND_PING,
                                                                                    texts.LEGEND_JITTER)
        self.legend.setText(f'<span style="color:{PRIMARY_COLOUR}">━━</span> {first} &nbsp;&nbsp; '
                            f'<span style="color:{SECONDARY_COLOUR}">━━</span> {second}')
