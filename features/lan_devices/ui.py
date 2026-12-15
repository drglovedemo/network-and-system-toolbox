"""The Home devices page: the verdict at the top left (before the first scan: what the scan does) with Scan at the top
right (and Cancel while it runs), what the list can't show under the verdict, and a table of devices. Nothing happens
until Scan is clicked; the scan is a background job (``ctx.jobs``), so the window never freezes and Cancel works at any
moment. Nothing is saved (hardware addresses are only shown). Colours come only from the style sheet and the shared
widgets (DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

import re

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QProgressBar, QSizePolicy, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core import theme
from core.jobs import DONE
from core.verdict import Status
from core.widgets import TABLE_MIN_HEIGHT, VerdictHeader, button, label, scrolling_page, tabular, tidy_table

from . import logic, texts

TOOL = 'lan_devices'
COLUMNS = ('name', 'address', 'hardware', 'note')
MAX_NAME_WIDTH = 320                    # px: a long name is cut (its tooltip has it whole)
SORT_ROLE = Qt.ItemDataRole.UserRole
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


class _Relay(QObject):
    """Carries the scan's progress from the job's thread to the page (Qt queues it onto the window's thread)."""
    progress = Signal(float, str)


class _Item(QTableWidgetItem):
    """A cell that sorts by its own key (addresses by number: 10.0.0.9 before 10.0.0.10)."""

    def __lt__(self, other):
        mine, theirs = self.data(SORT_ROLE), other.data(SORT_ROLE)
        if mine is not None and theirs is not None:
            return mine < theirs
        return super().__lt__(other)


class LanDevicesPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.result: logic.Result | None = None
        self.relay = _Relay(self)
        self.relay.progress.connect(self._on_progress)

        outer = scrolling_page(self)            # a short window scrolls the page instead of cutting the verdict off
        top = QHBoxLayout()
        top.setSpacing(theme.SPACE[5])
        states = QVBoxLayout()
        states.setSpacing(0)

        # Empty: what the scan does, before anything is sent
        self.empty = QWidget()
        col = QVBoxLayout(self.empty)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.EMPTY_TITLE, 'title', wrap=True))
        self.intro = label(texts.INTRO, wrap=True)
        col.addWidget(self.intro)
        states.addWidget(self.empty)

        # Loading: how far the scan is
        self.loading = QWidget()
        col = QVBoxLayout(self.loading)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.WORKING, 'title', wrap=True))
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setMaximumWidth(theme.SIZE['range'] * 2)
        col.addWidget(self.progress)
        self.message = tabular(label(role='small', wrap=True))
        col.addWidget(self.message)
        self.loading.hide()
        states.addWidget(self.loading)

        # Result (or a failure: critical shape + what went wrong); what the list can't show is its summary
        self.header = VerdictHeader()
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)  # a long verdict wraps whole
        self.verdict = self.header.sentence
        self.note = self.header.summary
        self.header.hide()
        states.addWidget(self.header)
        top.addLayout(states, 1)

        actions = QHBoxLayout()
        actions.setSpacing(theme.SPACE[2])
        self.cancel_button = button(texts.CANCEL, on_click=self._cancel)
        self.cancel_button.hide()
        self.scan_button = button(texts.SCAN, 'primary', on_click=self.start_scan, icon='router')
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.scan_button)
        top.addLayout(actions)
        top.setAlignment(actions, Qt.AlignmentFlag.AlignTop)
        outer.addLayout(top)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([texts.HEADERS[key] for key in COLUMNS])
        tidy_table(self.table)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)        # unsorted: the rows come in address order
        self.table.setMinimumHeight(TABLE_MIN_HEIGHT)
        self.table.hide()
        outer.addSpacing(theme.SPACE[2])
        outer.addWidget(self.table, 1)
        self.filler = QWidget()                             # takes the room while there is no table
        outer.addWidget(self.filler, 1)

    # ----- starting work -----

    def start_scan(self):
        if self.job is not None and self.job.active:
            return
        self._busy(True)

        def work(job):
            def progress(percent, text):
                job.report(percent, text)
                self.relay.progress.emit(float(percent), text)
            return logic.run(self.ctx.platform, check=job.token.check, progress=progress)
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
        self.scan_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.progress.setValue(0)
        self.loading.setVisible(busy)
        self.message.setText(texts.STAGE_NETWORK if busy else '')
        shown = self.header.status is not None              # a result (or a failure) is on the page
        self.empty.setVisible(not busy and not shown)
        self.header.setVisible(not busy and shown)
        self._show_table(not busy and self.table.rowCount() > 0)

    def _show_table(self, shown: bool):
        self.table.setVisible(shown)
        self.filler.setVisible(not shown)

    # ----- window thread -----

    def _on_progress(self, percent: float, text: str):
        if self.job is not None and self.job.active:
            self.progress.setValue(max(0, min(100, round(percent))))
            self.message.setText(text)

    def _finished(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.show_result(result)

    def show_failure(self, detail: str):
        """The scan failed: critical shape + what went wrong; Scan offers to try again."""
        self._busy(False)
        sentence, summary = split_verdict(texts.FAILED.format(detail=detail))
        self.header.set_verdict(Status.CRITICAL, sentence, summary)
        self._show_header()
        self.scan_button.setText(' ' + texts.TRY_AGAIN)

    def _show_header(self):
        self.empty.hide()
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())

    def show_result(self, result: logic.Result):
        self.result = result
        sentence, rest = split_verdict(result.verdict.text)
        summary = ' '.join(part for part in (rest, result.note) if part)
        self.header.set_verdict(result.verdict.status, sentence, summary)
        self._show_header()
        self.scan_button.setText(' ' + texts.SCAN)
        self._fill(result.rows)

    def _fill(self, rows):
        table = self.table
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        data_font = theme.ui_font('table', tabular=True, mono=True)
        for number, row in enumerate(rows):
            cells = ((row.name, None), (row.address, row.sort), (row.hardware, None), (row.note, None))
            for column, (value, key) in enumerate(cells):
                item = _Item(value)
                if key is not None:
                    item.setData(SORT_ROLE, key)
                if column in (1, 2):
                    item.setFont(data_font)
                item.setToolTip(value)
                table.setItem(number, column, item)
        table.setSortingEnabled(True)
        for column in range(len(COLUMNS)):
            table.resizeColumnToContents(column)
        table.setColumnWidth(0, min(table.columnWidth(0), MAX_NAME_WIDTH))
        self._show_table(bool(rows))
