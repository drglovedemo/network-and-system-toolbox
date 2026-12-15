"""The Public IP page: the verdict at the top left (or, before the first check, what the check will contact: always
shown before anything is sent), the Check button at the top right (with Cancel) and a report table of three rows: the
public IP, whether a VPN looks on, and where the DNS questions go. The check is a background job (``ctx.jobs``) that
runs only when the button is clicked; nothing is saved. Colours come only from the style sheet and the shared widgets
(DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.jobs import DONE
from core.verdict import Status
from core.widgets import PageState, ReportTable, VerdictHeader, button, scrolling_page, split_verdict, tabular

from . import logic, texts

TOOL = 'public_ip'


class PublicIpPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None

        outer = scrolling_page(self)
        top = QHBoxLayout()
        top.setSpacing(theme.SPACE[5])
        states = QVBoxLayout()
        states.setSpacing(0)
        self.state = PageState()                            # empty (what will be contacted), loading, error
        states.addWidget(self.state)
        self.header = VerdictHeader()
        self.verdict = self.header.sentence
        self.header.hide()
        states.addWidget(self.header)
        top.addLayout(states, 1)

        actions = QHBoxLayout()
        actions.setSpacing(theme.SPACE[2])
        self.cancel_button = button(texts.CANCEL, on_click=self._cancel)
        self.cancel_button.hide()
        self.check_button = button(texts.CHECK, 'primary', on_click=self.start_check, icon='globe-lock')
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.check_button)
        top.addLayout(actions)
        top.setAlignment(actions, Qt.AlignmentFlag.AlignTop)
        outer.addLayout(top)

        self.outer = outer
        self.report = self._new_report()
        self.report.hide()
        outer.addSpacing(theme.SPACE[3])
        outer.addWidget(self.report)
        outer.addStretch(1)
        self._show_empty()

    @staticmethod
    def _new_report() -> ReportTable:
        table = ReportTable((texts.HEAD_STATUS, texts.HEAD_CHECK, texts.HEAD_RESULT, '', ''))
        # The page decides the width, not the table's columns: core ReportTable hides columns by its own width, and a
        # minimum width that follows those columns can flip it back and forth for ever (reported to the groundwork).
        table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        return table

    def _show_empty(self):
        self.state.empty(texts.EMPTY_TITLE, texts.INTRO)

    # ----- starting work -----

    def start_check(self):
        if self.job is not None and self.job.active:
            return
        self._busy(True)

        def work(job):
            return logic.run(self.ctx.platform, check=job.token.check)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(self.show_failure)
        self.job.start()

    def _cancel(self):
        if self.job is not None:
            self.job.cancel()

    def stop(self):
        """Called by the window when it closes."""
        self._cancel()

    def _busy(self, busy: bool):
        self.check_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        shown = self.header.status is not None              # a result is on the page
        if busy:
            self.state.loading(texts.WORKING)
        elif self.state.kind == 'loading':
            self.state.clear() if shown else self._show_empty()     # cancelled: back to what was there
        self.header.setVisible(not busy and shown)
        self.report.setVisible(not busy and shown)

    # ----- window thread -----

    def _finished(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.show_result(result)

    def show_failure(self, detail: str):
        """The check failed: critical shape + what went wrong; the button offers to try again."""
        self._busy(False)
        self.header.hide()
        self.report.hide()
        self.state.error(*split_verdict(texts.FAILED.format(detail=detail)))
        self.check_button.setText(' ' + texts.TRY_AGAIN)
        self.setAccessibleDescription(self.state.accessibleName())

    def show_result(self, result: logic.Result):
        self.state.clear()
        self.header.set_verdict(result.verdict.status, *split_verdict(result.verdict.text))
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())
        self.check_button.setText(' ' + texts.CHECK)
        old, self.report = self.report, self._new_report()  # a fresh table: the old rows go at once, none linger
        self.outer.replaceWidget(old, self.report)
        old.hide()
        old.deleteLater()
        for row in result.rows:
            good = row.verdict.status == Status.GOOD
            shown = self.report.add_row(row.verdict.status, row.name, row.value,
                                        reasons=('' if good else row.verdict.text, row.detail),
                                        badge_reason='' if good else row.verdict.text)
            if row.key == 'ip':
                tabular(shown.result, mono=True)            # an address: in the data face
        self.report.show()
