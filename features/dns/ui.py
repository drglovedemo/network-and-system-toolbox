"""The DNS page: the verdict at the top left (before the first question: what DNS is and what the page does), then a
name, which DNS server to ask, and two buttons: Look up (addresses and the time it took) and Compare DNS servers (your
computer's own and a few public ones). The answers form a report table where each time sits on its range strip
(healthy under ``SLOW_MS``, the scale ends at ``VERY_SLOW_MS``: the tool's own limits). Slow work runs as a background
job (``ctx.jobs``), so the window never freezes; Cancel stops it. Colours come only from the style sheet and the shared
widgets (DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLineEdit, QSizePolicy, QWidget

from core import theme
from core.jobs import DONE
from core.verdict import Scale, Status
from core.widgets import PageState, ReportTable, VerdictHeader, button, label, scrolling_page, split_verdict, tabular

from . import logic, texts

TOOL = 'dns'
NARROW = 640                # px of page width: below this the buttons go under the name box


class DnsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.servers = logic.servers_for(ctx.platform)

        self.outer = outer = scrolling_page(self)
        self.state = PageState()                            # empty (what DNS is), loading, error
        outer.addWidget(self.state)
        self.header = VerdictHeader()
        self.verdict = self.header.sentence
        self.header.hide()
        outer.addWidget(self.header)

        # The question (the buttons move under the name box when the window is narrow)
        self.form = QGridLayout()
        self.form.setContentsMargins(0, theme.SPACE[2], 0, 0)
        self.form.setHorizontalSpacing(theme.SPACE[2])
        self.form.setVerticalSpacing(theme.SPACE[2])
        self.name = QLineEdit('example.com')
        self.name.setPlaceholderText(texts.NAME_PLACEHOLDER)
        self.name.setAccessibleName(texts.NAME_LABEL)
        self.name.returnPressed.connect(self.look_up)
        tabular(self.name, mono=True)
        self.server = QComboBox()
        self.server.setAccessibleName(texts.SERVER_LABEL)
        for server in self.servers:
            self.server.addItem(logic.server_name(server), server)
        self.server.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.server.setMinimumContentsLength(12)
        self.look_up_button = button(texts.LOOK_UP, 'primary', on_click=self.look_up, icon='signpost')
        self.compare_button = button(texts.COMPARE, on_click=self.compare)
        self.cancel_button = button(texts.CANCEL, on_click=self._cancel)
        self.cancel_button.hide()
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(theme.SPACE[2])
        for widget in (self.look_up_button, self.compare_button, self.cancel_button):
            self.buttons.addWidget(widget)
        self.buttons.addStretch(1)
        self.form.addWidget(label(texts.NAME_LABEL, 'dim'), 0, 0)
        self.form.addWidget(self.name, 0, 1)
        self.form.addWidget(label(texts.SERVER_LABEL, 'dim'), 0, 2)
        self.form.addWidget(self.server, 0, 3)
        self.form.setColumnStretch(1, 2)
        self.form.setColumnStretch(3, 1)
        self._wide_form = None
        outer.addLayout(self.form)
        self.problem = label(role='error', wrap=True)       # the typed name can't be asked about
        self.problem.hide()
        outer.addWidget(self.problem)

        outer.addSpacing(theme.SPACE[3])
        self.report = self._new_report(texts.HEAD_SERVER)
        self.report.hide()
        outer.addWidget(self.report)
        outer.addStretch(1)
        self.state.empty(texts.EMPTY_TITLE, texts.INTRO)
        self._fit()

    def _new_report(self, asked: str) -> ReportTable:
        table = ReportTable((texts.HEAD_STATUS, asked, texts.HEAD_TIME, texts.HEAD_RANGE, texts.HEAD_WHERE))
        # The page decides the width, not the table's columns: core ReportTable hides columns by its own width, and a
        # minimum width that follows those columns can flip it back and forth for ever (reported to the groundwork).
        table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        return table

    # ----- starting work -----

    def _typed_name(self) -> str | None:
        text = self.name.text()
        name = logic.clean_name(text)
        if not name:
            self.show_problem(texts.EMPTY_NAME)
            return None
        return name

    def _busy(self, busy: bool):
        for widget in (self.look_up_button, self.compare_button, self.name, self.server):
            widget.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        shown = self.header.status is not None              # a result is on the page
        if busy:
            self.state.loading(texts.WORKING)
        elif self.state.kind == 'loading':
            if shown:
                self.state.clear()
            else:                                           # cancelled before any result: back to the start
                self.state.empty(texts.EMPTY_TITLE, texts.INTRO)
        self.header.setVisible(not busy and shown)
        self.report.setVisible(not busy and shown and bool(self.report.rows))

    def look_up(self):
        name = self._typed_name()
        if name is None or (self.job is not None and self.job.active):
            return
        server = self.server.currentData()
        self._start(lambda job: logic.lookup(name, server))

    def compare(self):
        name = self._typed_name()
        if name is None or (self.job is not None and self.job.active):
            return

        def work(job):
            return logic.compare(name, self.servers, check=job.token.check,
                                 progress=lambda done, total: job.report(100.0 * done / total, texts.WORKING))
        self._start(work)

    def _start(self, work):
        self.problem.hide()
        self._busy(True)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(self.show_failure)
        self.job.start()

    def _cancel(self):
        if self.job is not None:
            self.job.cancel()

    # ----- window thread -----

    def _finished(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.show_result(result)

    def stop(self):
        """Called by the window when it closes."""
        self._cancel()

    def show_problem(self, message: str):
        """The typed name can't be asked about: said right under the name box."""
        self.problem.setText(message)
        self.problem.show()

    def show_failure(self, detail: str):
        """The lookup itself failed: critical shape + what went wrong; Look up offers to try again."""
        self._busy(False)
        self.header.hide()
        self.report.hide()
        self.state.error(*split_verdict(texts.FAILED.format(detail=detail)))
        self.look_up_button.setText(' ' + texts.TRY_AGAIN)
        self.setAccessibleDescription(self.state.accessibleName())

    def show_result(self, result: logic.Result):
        self.problem.hide()
        self.state.clear()
        self.header.set_verdict(result.verdict.status, *split_verdict(result.verdict.text))
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())
        self.look_up_button.setText(' ' + texts.LOOK_UP)
        by_kind = bool(result.rows) and all(row.key in texts.ADDRESS_KIND for row in result.rows)
        old, self.report = self.report, self._new_report(texts.HEAD_KIND if by_kind else texts.HEAD_SERVER)
        self.outer.replaceWidget(old, self.report)
        old.hide()
        old.deleteLater()
        healthy = texts.HEALTHY_MS.format(ms=logic.SLOW_MS)
        for row in result.rows:
            good = row.verdict.status == Status.GOOD
            scale = None
            if row.ms is not None:                          # no answer: no time to place on the scale
                scale = Scale(0, logic.VERY_SLOW_MS, 0, logic.SLOW_MS, texts.MS.format(ms=0),
                              texts.MS.format(ms=logic.VERY_SLOW_MS), row.ms, row.value, ' ms')
            addresses = texts.ADDRESSES_LINE.format(addresses=', '.join(row.answers.split('\n'))) \
                if row.answers != texts.NOT_READ else ''
            reason = '' if row.verdict.text == texts.OK else row.verdict.text
            shown = self.report.add_row(row.verdict.status, row.name, row.value, healthy if scale else '',
                                        reasons=(reason, addresses), scale=scale,
                                        badge_reason='' if good else row.verdict.text)
            if shown.strip is not None:                     # the tick shows the time alone, not the whole row
                shown.strip.set_value(row.ms, logic.time_status(row.ms), row.value)
        self.report.setVisible(bool(result.rows))

    def _fit(self):
        """A narrow window: the buttons go under the name box."""
        wide = self.width() >= NARROW
        if wide != self._wide_form:
            self._wide_form = wide
            self.form.removeItem(self.buttons)
            if wide:
                self.form.addLayout(self.buttons, 0, 4)
            else:
                self.form.addLayout(self.buttons, 1, 0, 1, 4)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()
