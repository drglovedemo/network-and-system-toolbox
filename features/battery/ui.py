"""The Battery page: a Refresh button, the verdict large at the top left (with a note when something is missing), then
one row per number (name, value, bar, badge; a dim line under it), like the Overview. Reading runs as a background job
(``ctx.jobs``) each time the page is shown and on Refresh, so the charge is fresh. Nothing is changed; the first
reading of each day is saved in the history.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from core.jobs import DONE
from core.verdict import Status, label as status_label
from core.widgets import Meter, StatusBadge, button, label, line, restyle

from . import logic, texts

TOOL = 'battery'
KEYS = ('health', 'cycles', 'charge', 'time')


class _RowWidgets:
    def __init__(self, grid: QGridLayout, row: int, key: str):
        self.name = label(texts.NAMES[key], 'dim')
        self.value = label(role='value', wrap=True, selectable=True)
        self.meter = Meter()
        self.meter.setAccessibleName(texts.NAMES[key])
        self.badge = StatusBadge()
        self.detail = label(role='dim', wrap=True, selectable=True)
        grid.addWidget(self.name, row, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.value, row, 1, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.meter, row, 2, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.badge, row, 3, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.detail, row + 1, 1, 1, 3)
        self.widgets = (self.name, self.value, self.meter, self.badge, self.detail)
        self.set_visible(False)

    def set_visible(self, visible: bool):
        for widget in self.widgets:
            widget.setVisible(visible)

    def show(self, row: logic.Row):
        self.set_visible(True)
        self.value.setText(row.value)
        self.meter.set_percent(row.percent)
        self.meter.setVisible(row.percent is not None)
        if row.status is not None:
            self.badge.set_status(row.status, '' if row.status == Status.GOOD else row.detail)
        self.badge.setVisible(row.status is not None)
        self.detail.setText(row.detail)
        self.detail.setVisible(bool(row.detail))


class BatteryPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.report: logic.Report | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(12)
        outer.addWidget(label(texts.INTRO, 'dim', wrap=True))

        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.refresh_button = button(texts.REFRESH, 'primary', on_click=self.refresh)
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(120)
        self.progress.hide()
        controls.addWidget(self.refresh_button)
        controls.addWidget(self.progress)
        controls.addStretch(1)
        outer.addLayout(controls)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.status = label(status_label(Status.GOOD), 'verdict')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.verdict = label(role='verdict', wrap=True, selectable=True)
        head.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(self.verdict, 1)
        outer.addLayout(head)
        self.problem = label(role='error', wrap=True, selectable=True)
        self.problem.hide()
        outer.addWidget(self.problem)
        self.note = label(role='dim', wrap=True, selectable=True)
        outer.addWidget(self.note)
        self.status.hide()
        self.verdict.hide()
        self.note.hide()
        outer.addWidget(line())

        body = QWidget()
        self.grid = QGridLayout(body)
        self.grid.setContentsMargins(0, 4, 0, 0)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(1, 1)
        self.rows = {key: _RowWidgets(self.grid, 2 * number, key) for number, key in enumerate(KEYS)}
        self.grid.setRowStretch(2 * len(KEYS), 1)
        outer.addWidget(body, 1)

    # ----- reading -----

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()                  # nothing slow before the window is up; the charge is fresh on each visit

    def refresh(self):
        if self.job is not None and self.job.active:
            return
        self.problem.hide()
        self.refresh_button.setEnabled(False)
        self.progress.show()
        system, settings = self.ctx.platform, self.ctx.settings

        def work(job):
            days = float(settings.get('history_days', 365)) if settings is not None else 365.0
            return logic.read(system, keep_days=days)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(lambda message: self.show_problem(texts.FAILED.format(detail=message)))
        self.job.start()

    def stop(self):
        """Called by the window when it closes."""
        if self.job is not None:
            self.job.cancel()

    # ----- window thread -----

    def _finished(self, report):
        self.refresh_button.setEnabled(True)
        self.progress.hide()
        if self.job is not None and self.job.state == DONE and report is not None:
            self.show_report(report)

    def show_problem(self, message: str):
        self.refresh_button.setEnabled(True)
        self.progress.hide()
        self.problem.setText(message)
        self.problem.show()

    def show_report(self, report: logic.Report):
        self.problem.hide()
        self.report = report
        self.status.setText(status_label(report.verdict.status))
        restyle(self.status, 'verdict', report.verdict.status.value)
        self.status.show()
        self.verdict.setText(report.verdict.text)
        self.verdict.show()
        self.note.setText(report.note)
        self.note.setVisible(bool(report.note))
        self.setAccessibleDescription(f'{status_label(report.verdict.status)}. {report.verdict.text} {report.note}')
        shown = {row.key: row for row in report.rows}
        for key, widgets in self.rows.items():
            if key in shown:
                widgets.show(shown[key])
            else:
                widgets.set_visible(False)
