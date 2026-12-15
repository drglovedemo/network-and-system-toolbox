"""The Public IP page: the verdict at the top left (or, before the first check, what the check will contact: always
shown before anything is sent), the Check button at the top right (with Cancel) and a report table of three rows: the
public IP, whether a VPN looks on, and where the DNS questions go. The check is a background job (``ctx.jobs``) that
runs only when the button is clicked; nothing is saved. Colours come only from the style sheet and the shared widgets
(DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.jobs import DONE
from core.verdict import Status
from core.widgets import StatusBadge, VerdictHeader, button, label, rule, scrolling_page, tabular

from . import logic, texts

TOOL = 'public_ip'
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

        # Empty: what the check contacts, before anything is sent
        self.empty = QWidget()
        col = QVBoxLayout(self.empty)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.EMPTY_TITLE, 'title', wrap=True))
        self.intro = label(texts.INTRO, wrap=True)
        col.addWidget(self.intro)
        states.addWidget(self.empty)

        # Loading
        self.loading = QWidget()
        col = QVBoxLayout(self.loading)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.WORKING, 'title'))
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)                        # "busy": the length of the wait is not known
        self.progress.setTextVisible(False)
        self.progress.setMaximumWidth(theme.SIZE['range'] * 2)
        col.addWidget(self.progress)
        self.loading.hide()
        states.addWidget(self.loading)

        # Result (or a failure: critical shape + what went wrong)
        self.header = VerdictHeader()
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)  # a long verdict wraps whole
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

        # The report: Status | Check | Result | Details
        self.report = QWidget()
        self.grid = QGridLayout(self.report)
        self.grid.setContentsMargins(0, theme.SPACE[3], 0, 0)
        self.grid.setHorizontalSpacing(theme.SPACE[5])
        self.grid.setVerticalSpacing(theme.SPACE[2])
        self.grid.setColumnStretch(1, 1)
        self.grid.setColumnStretch(3, 2)
        self.report.hide()
        outer.addWidget(self.report)
        outer.addStretch(1)
        self._row_widgets: list[QWidget] = []

    # ----- starting work -----

    def start_check(self):
        if self.job is not None and self.job.active:
            return
        self._busy(True)

        def work(job):
            return logic.run(self.ctx.platform, check=job.token.check)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(lambda message: self.show_problem(texts.FAILED.format(detail=message)))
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
        self.loading.setVisible(busy)
        shown = self.header.status is not None              # a result (or a failure) is on the page
        self.empty.setVisible(not busy and not shown)       # cancelled before any result: back to the start
        self.header.setVisible(not busy and shown)
        self.report.setVisible(not busy and bool(self._row_widgets))

    # ----- window thread -----

    def _finished(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.show_result(result)

    def show_problem(self, message: str):
        """The check failed: critical shape + what went wrong; the button offers to try again."""
        self._busy(False)
        sentence, summary = split_verdict(message)
        self.header.set_verdict(Status.CRITICAL, sentence, summary)
        self.report.hide()
        self._show_header()
        self.check_button.setText(' ' + texts.TRY_AGAIN)

    def _show_header(self):
        self.empty.hide()
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())

    def show_result(self, result: logic.Result):
        sentence, summary = split_verdict(result.verdict.text)
        self.header.set_verdict(result.verdict.status, sentence, summary)
        self._show_header()
        self.check_button.setText(' ' + texts.CHECK)
        for widget in self._row_widgets:
            self.grid.removeWidget(widget)
            widget.hide()
            widget.deleteLater()
        self._row_widgets = []
        top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        heads = (texts.HEAD_STATUS, texts.HEAD_CHECK, texts.HEAD_RESULT, texts.HEAD_DETAILS)
        for column, text in enumerate(heads):
            self._add(label(text, 'head'), 0, column)
        self._add(rule(strong=True), 1, 0, 1, len(heads))
        place = 2
        for row in result.rows:
            good = row.verdict.status == Status.GOOD
            badge = StatusBadge(row.verdict.status, '' if good else row.verdict.text)
            name = QWidget()
            inside = QVBoxLayout(name)
            inside.setContentsMargins(0, 0, 0, 0)
            inside.setSpacing(2)
            inside.addWidget(label(row.name, 'cell'))
            if not good:
                inside.addWidget(label(row.verdict.text, 'small', wrap=True))
            inside.addStretch(1)
            value = label(row.value, 'data' if row.key == 'ip' else 'cell', selectable=True)
            tabular(value)
            detail = label(row.detail, 'small', wrap=True, selectable=True)
            detail.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            self._add(badge, place, 0, align=top)
            self._add(name, place, 1)                       # wrapping text: no alignment, or Qt cuts its height
            self._add(value, place, 2, align=top)
            self._add(detail, place, 3)
            self._add(rule(), place + 1, 0, 1, len(heads))
            place += 2
        self.report.show()

    def _add(self, widget, row, column, rows=1, columns=1, align=None):
        if align is None:
            self.grid.addWidget(widget, row, column, rows, columns)
        else:
            self.grid.addWidget(widget, row, column, rows, columns, align)
        self._row_widgets.append(widget)
