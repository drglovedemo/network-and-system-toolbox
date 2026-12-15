"""The DNS page: the verdict at the top left (before the first question: what DNS is and what the page does), then a
name, which DNS server to ask, and two buttons: Look up (addresses and the time it took) and Compare DNS servers (your
computer's own and a few public ones). The answers form a report table where each time sits on its range strip
(healthy under ``SLOW_MS``, the scale ends at ``VERY_SLOW_MS``: the tool's own limits). Slow work runs as a background
job (``ctx.jobs``), so the window never freezes; Cancel stops it. Colours come only from the style sheet and the shared
widgets (DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLineEdit, QProgressBar, QSizePolicy, QVBoxLayout,
                               QWidget)

from core import theme
from core.jobs import DONE
from core.verdict import Status
from core.widgets import RangeStrip, StatusBadge, VerdictHeader, button, label, rule, scrolling_page, tabular

from . import logic, texts

TOOL = 'dns'
NARROW = 640                # px of page width: below this the range strips step aside (the time stays in words)
_SENTENCE_END = re.compile(r'(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡“(])')
LONG_VERDICT = 64           # characters: a longer first sentence is cut at its colon ("…: the details")


def split_verdict(text: str) -> tuple[str, str]:
    """The first sentence is the verdict line; the rest (more sentences, or the details in brackets) goes under it as
    the summary. A long first sentence is cut at its colon. Nothing inside brackets counts."""
    def outside(words: str, at: int) -> bool:
        return words[:at].count('(') == words[:at].count(')')
    first, rest = text, ''
    for end in _SENTENCE_END.finditer(text):
        if outside(text, end.start()):
            first, rest = text[:end.start()], text[end.end():]
            break
    if len(first) > LONG_VERDICT:
        at = first.find(': ')
        while at != -1 and not outside(first, at):
            at = first.find(': ', at + 1)
        if at != -1:
            tail = first[at + 2:]
            rest = ' '.join(part for part in (tail[:1].upper() + tail[1:], rest) if part)
            first = first[:at] + '.'
    return first, rest


class DnsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.servers = logic.servers_for(ctx.platform)

        outer = scrolling_page(self)

        # Empty: what DNS is and what this page does
        self.empty = QWidget()
        col = QVBoxLayout(self.empty)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.EMPTY_TITLE, 'title', wrap=True))
        self.intro = label(texts.INTRO, wrap=True)
        col.addWidget(self.intro)
        outer.addWidget(self.empty)

        # Loading
        self.loading = QWidget()
        col = QVBoxLayout(self.loading)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.WORKING, 'title'))
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setMaximumWidth(theme.SIZE['range'] * 2)
        col.addWidget(self.progress)
        self.loading.hide()
        outer.addWidget(self.loading)

        # Result (or a failure: critical shape + what went wrong)
        self.header = VerdictHeader()
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)  # a long verdict wraps whole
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

        # The report: Status | Asked | Time | Healthy range | Addresses
        self.report = QWidget()
        self.grid = QGridLayout(self.report)
        self.grid.setContentsMargins(0, theme.SPACE[4], 0, 0)
        self.grid.setHorizontalSpacing(theme.SPACE[5])
        self.grid.setVerticalSpacing(theme.SPACE[2])
        self.grid.setColumnStretch(1, 2)
        self.grid.setColumnStretch(4, 1)
        self.report.hide()
        outer.addWidget(self.report)
        outer.addStretch(1)
        self._row_widgets: list[QWidget] = []
        self._strips: list[QWidget] = []
        self._fit()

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
        self.loading.setVisible(busy)
        shown = self.header.status is not None              # a result (or a failure) is on the page
        self.empty.setVisible(not busy and not shown)
        self.header.setVisible(not busy and shown)
        self.report.setVisible(not busy and bool(self._row_widgets))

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
        sentence, summary = split_verdict(texts.FAILED.format(detail=detail))
        self.header.set_verdict(Status.CRITICAL, sentence, summary)
        self.report.hide()
        self._show_header()
        self.look_up_button.setText(' ' + texts.TRY_AGAIN)

    def _show_header(self):
        self.empty.hide()
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())

    def show_result(self, result: logic.Result):
        self.problem.hide()
        sentence, summary = split_verdict(result.verdict.text)
        self.header.set_verdict(result.verdict.status, sentence, summary)
        self._show_header()
        self.look_up_button.setText(' ' + texts.LOOK_UP)
        for widget in self._row_widgets:
            self.grid.removeWidget(widget)
            widget.hide()
            widget.deleteLater()
        self._row_widgets, self._strips = [], []
        if not result.rows:
            self.report.hide()
            return
        by_kind = all(row.key in texts.ADDRESS_KIND for row in result.rows)
        heads = (texts.HEAD_STATUS, texts.HEAD_KIND if by_kind else texts.HEAD_SERVER, texts.HEAD_TIME,
                 texts.HEAD_RANGE, texts.HEAD_ADDRESSES)
        for column, text in enumerate(heads):
            head = label(text, 'head')
            self._add(head, 0, column)
            if column == 3:
                self._strips.append(head)
        self._add(rule(strong=True), 1, 0, 1, len(heads))
        top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        place = 2
        for row in result.rows:
            status = row.verdict.status
            good = status == Status.GOOD
            badge = StatusBadge(status, '' if good else row.verdict.text)
            name = QWidget()
            inside = QVBoxLayout(name)
            inside.setContentsMargins(0, 0, 0, 0)
            inside.setSpacing(2)
            inside.addWidget(label(row.name, 'cell', wrap=True))
            if not good or row.verdict.text != texts.OK:    # "Same answer as…" also helps when all is well
                inside.addWidget(label(row.verdict.text, 'small', wrap=True))
            inside.addStretch(1)
            value = tabular(label(row.value, 'cell', wrap=True))
            value.setAlignment(top)
            strip = QWidget()                               # no answer: no time to place on the scale
            if row.ms is not None:
                strip = RangeStrip(0, logic.VERY_SLOW_MS, 0, logic.SLOW_MS, texts.MS.format(ms=0),
                                   texts.MS.format(ms=logic.VERY_SLOW_MS),
                                   healthy_text=texts.HEALTHY_MS.format(ms=logic.SLOW_MS))
                strip.set_value(row.ms, logic.time_status(row.ms), row.value)
            answers = label(row.answers, 'data', selectable=True)
            tabular(answers, mono=True)
            self._add(badge, place, 0, align=top)
            self._add(name, place, 1)                       # wrapping text: no alignment, or Qt cuts its height
            self._add(value, place, 2)
            self._add(strip, place, 3, align=top)
            self._add(answers, place, 4, align=top)
            self._add(rule(), place + 1, 0, 1, len(heads))
            self._strips.append(strip)
            place += 2
        self._fit()
        self.report.show()

    def _add(self, widget, row, column, rows=1, columns=1, align=None):
        if align is None:
            self.grid.addWidget(widget, row, column, rows, columns)
        else:
            self.grid.addWidget(widget, row, column, rows, columns, align)
        self._row_widgets.append(widget)

    def _fit(self):
        """A narrow window: the strips step aside so the table fits (the time and its badge still say it all)."""
        wide = self.width() >= NARROW
        for widget in self._strips:
            widget.setVisible(wide)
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
