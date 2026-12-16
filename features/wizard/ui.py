"""The slow-internet wizard's page: the verdict large at the top left with what to do, the one button with
Cancel, then the checklist that fills in row by row (waiting → checking → a status badge with what was found and the
numbers; rows after the cause say "Not checked"). The whole check runs as one background job (``ctx.jobs``), so the
window never freezes and Cancel works at any step.

States: ready (a title, what the check does, the button), running (title + thin progress + the step in progress),
result (verdict + what to do), cancelled (a short line), error (what went wrong). Colours come only from the style
sheet and the shared widgets, so a light/dark switch needs nothing here.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QWidget

from core import history as histories, theme
from core.fixes.ui import fix_button
from core.jobs import CANCELLED, DONE
from core.verdict import Status
from core.widgets import (PageState, StatusBadge, VerdictHeader, button, label, restyle, rule, scrolling_page,
                          split_verdict, tabular)

from . import logic, texts

TOOL = 'wizard'
STATUS_WIDTH = 112


class _Relay(QObject):
    """Carries each finished check from the job's thread to the page (Qt queues it onto the window's thread)."""
    check = Signal(object)


class _StepRow:
    """One row of the checklist: state or badge | step name | what was found, with the numbers under it."""

    def __init__(self, grid: QGridLayout, row: int, key: str):
        self.key = key
        top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        self.state = label(texts.WAITING, 'small')
        self.state.setMinimumHeight(theme.SIZE['badge'])
        self.badge = StatusBadge()
        self.name = label(texts.STEP_NAMES[key], 'cell')
        self.name.setMinimumHeight(theme.SIZE['badge'])
        self.finding = label('', 'cell', wrap=True, selectable=True)
        self.finding.setMinimumHeight(theme.SIZE['badge'])
        self.numbers = tabular(label('', 'small', wrap=True, selectable=True))
        self.line = rule()
        self._widgets = (self.state, self.badge, self.name, self.finding, self.numbers, self.line)
        grid.addWidget(self.state, row, 0, top)
        grid.addWidget(self.badge, row, 0, top)
        grid.addWidget(self.name, row, 1, top)
        grid.addWidget(self.finding, row, 2, Qt.AlignmentFlag.AlignTop)     # wrapped text fills the column
        grid.addWidget(self.numbers, row + 1, 2, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.line, row + 2, 0, 1, 3)
        self.waiting()

    def _state(self, text: str, finding: str = ''):
        self.badge.hide()
        self.state.setText(text)
        self.state.show()
        self.finding.setText(finding)
        restyle(self.finding, 'role', 'small')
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
            restyle(self.finding, 'role', 'cell')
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

        outer = scrolling_page(self)
        self.header = VerdictHeader()
        self.header.hide()
        outer.addWidget(self.header)
        self.state = PageState()                            # ready (with the intro), running, error
        outer.addWidget(self.state)
        buttons = QHBoxLayout()                             # under the text: the long question fits the 720 px window
        buttons.setSpacing(theme.SPACE[2])
        self.start = button(texts.START, 'primary', on_click=self.start_check, icon='stethoscope')
        self.cancel = button(texts.CANCEL, on_click=self.cancel_check)
        self.cancel.hide()
        buttons.addWidget(self.start)
        buttons.addWidget(self.cancel)
        buttons.addStretch(1)
        outer.addLayout(buttons)

        # ----- what to do (after a check) -----
        self.advice_heading = label(texts.WHAT_TO_DO, 'section')
        self.advice_heading.setIndent(0)
        self.advice = label(wrap=True, selectable=True)
        outer.addWidget(self.advice_heading)
        outer.addWidget(self.advice)
        self.advice_heading.hide()
        self.advice.hide()
        fixes = QHBoxLayout()                               # M11: the matching safe fix after a verdict
        self.fix_buttons = {logic.DNS: fix_button(ctx, 'set_dns'), logic.ROUTER: fix_button(ctx, 'renew_ip')}
        self.fix_buttons[logic.INTERNET] = self.fix_buttons[logic.ROUTER]
        for widget in (self.fix_buttons[logic.DNS], self.fix_buttons[logic.ROUTER]):
            fixes.addWidget(widget)
            widget.hide()
        fixes.addStretch(1)
        outer.addLayout(fixes)
        self.message = label('', 'small', wrap=True)        # "Check cancelled…"
        self.message.hide()
        outer.addWidget(self.message)

        # ----- the checklist -----
        outer.addSpacing(theme.SPACE[3])
        grid = QGridLayout()
        grid.setHorizontalSpacing(theme.SPACE[4])
        grid.setVerticalSpacing(theme.SPACE[1])
        grid.setColumnMinimumWidth(0, STATUS_WIDTH)
        grid.setColumnMinimumWidth(1, 120)
        grid.setColumnStretch(2, 1)
        for column, text in enumerate(texts.CHECKLIST_HEAD.values()):
            grid.addWidget(label(text, 'head'), 0, column)
        grid.addWidget(rule(strong=True), 1, 0, 1, 3)
        self.rows: dict[str, _StepRow] = {}
        for number, key in enumerate(logic.STEPS):
            self.rows[key] = _StepRow(grid, 2 + number * 3, key)
        outer.addLayout(grid)
        outer.addStretch(1)
        self.rows[logic.WIFI].set_visible(False)                  # only on Wi-Fi
        self.state.empty(texts.READY_TITLE, texts.INTRO)

    # ----- running -----

    def start_check(self):
        if self.job is not None and self.job.active:
            return
        self.message.hide()
        self.header.hide()
        self.advice_heading.hide()
        self.advice.hide()
        self._offer_fix(None)
        for row in self.rows.values():
            row.waiting()
        self.rows[logic.WIFI].set_visible(False)
        self.start.setEnabled(False)
        self.cancel.show()
        self.state.loading(texts.RUNNING_TITLE, texts.STEP_MESSAGES['link'], 0)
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
        self.state.loading(texts.RUNNING_TITLE, job.message or self.state.sentence.text(), job.progress)

    def _on_check(self, check: logic.Check):
        row = self.rows[check.key]
        if check.key == logic.WIFI and row.name.isHidden():
            row.set_visible(True)
        row.show(check)

    def _finished(self, result):
        job = self.job
        self.cancel.hide()
        self.start.setEnabled(True)
        self.start.setText(' ' + texts.AGAIN)
        self.start.setAccessibleName(texts.AGAIN)
        if job.state == DONE and result is not None:
            self.show_result(result)
            return
        for row in self.rows.values():                          # the step that was running did not finish
            if not row.state.isHidden() and row.state.text() == texts.CHECKING:
                row.show(logic.Check(row.key, logic.SKIPPED))
        if job.state == CANCELLED:
            self.state.empty(texts.READY_TITLE, texts.INTRO)
            self.message.setText(texts.CANCELLED)
            self.message.show()
        else:
            self.state.error(*split_verdict(texts.FAILED.format(detail=job.error)))

    # ----- showing the verdict -----

    def show_result(self, result: logic.Result):
        self.result = result
        verdict = result.verdict
        self.state.clear()
        self.header.set_verdict(verdict.status, *split_verdict(verdict.text))
        self.header.show()
        self.advice.setText(result.advice)
        self.advice_heading.show()
        self.advice.show()
        self.setAccessibleDescription(f'{self.header.accessibleName()} {result.advice}')
        self.rows[logic.WIFI].set_visible(any(c.key == logic.WIFI for c in result.checks))
        for check in result.checks:
            self.rows[check.key].show(check)
        self._offer_fix(result)

    def _offer_fix(self, result):
        """M11: after a verdict that points at DNS, offer Switch DNS; at the router or the internet, Renew IP."""
        cause = None
        if result is not None and result.verdict.status in (Status.WARNING, Status.CRITICAL):
            cause = next((c.key for c in result.checks if c.verdict is not None
                          and c.verdict.status == result.verdict.status), None)
        shown = self.fix_buttons.get(cause)
        for widget in set(self.fix_buttons.values()):
            widget.setVisible(widget is shown)
