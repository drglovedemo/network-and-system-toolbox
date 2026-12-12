"""The slow-internet wizard's page: the verdict large at the top left with what to do, the one button with Cancel and
progress, then the checklist that fills in row by row (waiting → checking → a status badge with what was found and
the numbers; rows after the cause say "Not checked"). The whole check runs as one background job (``ctx.jobs``), so the
window never freezes and Cancel works at any step.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from core import history as histories
from core.jobs import CANCELLED, DONE
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, button, label, line, restyle

from . import logic, texts

TOOL = 'wizard'


class _Relay(QObject):
    """Carries each finished check from the job's thread to the page (Qt queues it onto the window's thread)."""
    check = Signal(object)


class _StepRow:
    """One row of the checklist: state or badge | step name | what was found, with the numbers under it."""

    def __init__(self, grid: QGridLayout, row: int, key: str):
        self.key = key
        top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        self.state = label(texts.WAITING, 'dim')
        self.badge = StatusBadge()
        self.name = label(texts.STEP_NAMES[key])
        self.finding = label(wrap=True, selectable=True)
        self.numbers = label(role='dim', wrap=True, selectable=True)
        self._widgets = (self.state, self.badge, self.name, self.finding, self.numbers)
        grid.addWidget(self.state, row, 0, top)
        grid.addWidget(self.badge, row, 0, top)
        grid.addWidget(self.name, row, 1, top)
        grid.addWidget(self.finding, row, 2)            # no alignment: wrapped text fills the column's width
        grid.addWidget(self.numbers, row + 1, 2)
        self.waiting()

    def _state(self, text: str, finding: str = ''):
        self.badge.hide()
        self.state.setText(text)
        self.state.show()
        self.finding.setText(finding)
        restyle(self.finding, 'role', 'dim')
        self.finding.setVisible(bool(finding))
        self.numbers.hide()

    def waiting(self):
        self._state(texts.WAITING)

    def show(self, check: logic.Check):
        if check.state == logic.RUNNING:
            self._state(texts.CHECKING)
        elif check.state == logic.SKIPPED:
            self._state(texts.NOT_CHECKED, texts.SKIPPED)
        else:
            self.state.hide()
            self.badge.set_status(check.verdict.status, check.verdict.text)
            self.badge.show()
            self.finding.setText(check.verdict.text)
            restyle(self.finding, 'role', None)
            self.finding.show()
            self.numbers.setText(check.value)
            self.numbers.setVisible(bool(check.value))

    def set_visible(self, visible: bool):
        for widget in self._widgets:
            widget.setVisible(visible)
        if visible:
            self.waiting()


class WizardPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.result: logic.Result | None = None
        self.relay = _Relay(self)
        self.relay.check.connect(self._on_check)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 18)
        outer.setSpacing(10)

        # ----- the verdict and what to do (after a check) -----
        head = QHBoxLayout()
        head.setSpacing(14)
        self.status = label(status_label(Status.GOOD), 'verdict')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.verdict = label('', 'verdict', wrap=True, selectable=True)
        head.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(self.verdict, 1)
        outer.addLayout(head)
        self.advice_heading = label(texts.WHAT_TO_DO, 'section')
        self.advice = label(wrap=True, selectable=True)
        outer.addWidget(self.advice_heading)
        outer.addWidget(self.advice)
        for widget in (self.status, self.verdict, self.advice_heading, self.advice):
            widget.hide()
        self.intro = label(texts.INTRO, 'dim', wrap=True)          # until the first check
        outer.addWidget(self.intro)

        # ----- the button, cancel, progress -----
        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.start = button(texts.START, 'primary', on_click=self.start_check)
        self.cancel = button(texts.CANCEL, on_click=self.cancel_check)
        self.cancel.hide()
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(260)
        self.progress.hide()
        self.message = label(role='dim')
        controls.addWidget(self.start)
        controls.addWidget(self.cancel)
        controls.addWidget(self.progress)
        controls.addWidget(self.message, 1)
        outer.addLayout(controls)
        self.problem = label(role='error', wrap=True, selectable=True)
        self.problem.hide()
        outer.addWidget(self.problem)
        outer.addWidget(line())

        # ----- the checklist -----
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(3)
        grid.setColumnMinimumWidth(0, 112)
        grid.setColumnMinimumWidth(1, 120)
        grid.setColumnStretch(2, 1)
        self.rows: dict[str, _StepRow] = {}
        for number, key in enumerate(logic.STEPS):
            self.rows[key] = _StepRow(grid, number * 3, key)
            grid.setRowMinimumHeight(number * 3 + 2, 8)            # a little air between steps
        outer.addLayout(grid)
        outer.addStretch(1)
        self.rows[logic.WIFI].set_visible(False)                  # only on Wi-Fi

    # ----- running -----

    def start_check(self):
        if self.job is not None and self.job.active:
            return
        self.problem.hide()
        self.intro.hide()
        for key, row in self.rows.items():
            row.waiting()
        self.rows[logic.WIFI].set_visible(False)
        self.start.setEnabled(False)
        self.cancel.show()
        self.progress.setValue(0)
        self.progress.show()
        system, settings, relay = self.ctx.platform, self.ctx.settings, self.relay

        def send(check):
            try:
                relay.check.emit(check)
            except RuntimeError:            # the page is gone (window closed): the job just finishes
                pass

        def work(job):
            return logic.run(system, settings, job, on_check=send, history=histories.History())

        job = self.ctx.jobs.submit(texts.JOB_TITLE, TOOL, work, start=False)
        job.changed.connect(self._progress)
        job.finished.connect(self._finished)
        self.job = job
        job.start()

    def cancel_check(self):
        if self.job is not None:
            self.job.cancel()

    def stop(self):
        """Called by the window when it closes: stop a running check."""
        self.cancel_check()

    def _progress(self):
        job = self.job
        if job is None or not job.active:
            return
        if job.progress is not None:
            self.progress.setValue(round(job.progress))
        if job.message:
            self.message.setText(job.message)

    def _on_check(self, check: logic.Check):
        row = self.rows[check.key]
        if check.key == logic.WIFI and row.name.isHidden():
            row.set_visible(True)
        row.show(check)

    def _finished(self, result):
        job = self.job
        self.progress.hide()
        self.cancel.hide()
        self.start.setEnabled(True)
        self.start.setText(texts.AGAIN)
        self.message.setText('')
        if job.state == DONE and result is not None:
            self.show_result(result)
            return
        for row in self.rows.values():                          # the step that was running did not finish
            if not row.state.isHidden() and row.state.text() == texts.CHECKING:
                row.show(logic.Check(row.key, logic.SKIPPED))
        if job.state == CANCELLED:
            self.message.setText(texts.CANCELLED)
        else:
            self.problem.setText(texts.FAILED.format(detail=job.error))
            self.problem.show()

    # ----- showing the verdict -----

    def show_result(self, result: logic.Result):
        self.result = result
        verdict = result.verdict
        self.status.setText(status_label(verdict.status))
        restyle(self.status, 'verdict', verdict.status.value)
        self.verdict.setText(verdict.text)
        self.advice.setText(result.advice)
        for widget in (self.status, self.verdict, self.advice_heading, self.advice):
            widget.show()
        self.setAccessibleDescription(f'{status_label(verdict.status)}. {verdict.text} {result.advice}')
        self.rows[logic.WIFI].set_visible(any(c.key == logic.WIFI for c in result.checks))
        for check in result.checks:
            self.rows[check.key].show(check)
