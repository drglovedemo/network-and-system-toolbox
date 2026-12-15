"""The Connections page: the verdict at the top left with the Refresh button at the top right, a filter, and a table of
programs with their connections and open ports. When the system hides some programs, the verdict is Limited and the
inline Limited note under the table says why. Reading runs as a background job (``ctx.jobs``); the first reading starts
when the page is first shown. Nothing is changed or saved. Colours come only from the style sheet and the shared
widgets (DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QLineEdit, QProgressBar, QSizePolicy, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core import theme
from core.jobs import DONE
from core.verdict import Status
from core.widgets import (TABLE_MIN_HEIGHT, LimitedNote, VerdictHeader, button, label, scrolling_page, tidy_table)

from . import logic, texts

TOOL = 'connections'
COLUMNS = ('program', 'type', 'port', 'state', 'details')
MAX_PROGRAM_WIDTH = 340                     # px: a long program name is cut rather than pushing the other columns away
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


class ConnectionsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.snapshot: logic.Snapshot | None = None
        self._loaded = False

        outer = scrolling_page(self)            # a short window scrolls the page instead of cutting the verdict off
        top = QHBoxLayout()
        top.setSpacing(theme.SPACE[5])
        states = QVBoxLayout()
        states.setSpacing(0)

        # Loading (the first reading starts as soon as the page shows)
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
        states.addWidget(self.loading)

        # Result (or a failure: critical shape + what went wrong)
        self.header = VerdictHeader()
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)  # a long verdict wraps whole
        self.verdict = self.header.sentence
        self.header.hide()
        states.addWidget(self.header)
        top.addLayout(states, 1)
        self.refresh_button = button(texts.REFRESH, 'primary', on_click=self.refresh, icon='cable')
        top.addWidget(self.refresh_button, 0, Qt.AlignmentFlag.AlignTop)
        outer.addLayout(top)

        self.filter = QLineEdit()
        self.filter.setPlaceholderText(texts.FILTER_PLACEHOLDER)
        self.filter.setAccessibleName(texts.FILTER_PLACEHOLDER)
        self.filter.setClearButtonEnabled(True)
        self.filter.setMaximumWidth(theme.SIZE['range'] * 2 + theme.SPACE[6])
        self.filter.textChanged.connect(self._fill)
        self.empty = label(role='dim', wrap=True)           # the filter hides every row
        self.empty.hide()
        filter_row = QHBoxLayout()
        filter_row.setContentsMargins(0, theme.SPACE[2], 0, 0)
        filter_row.setSpacing(theme.SPACE[3])
        filter_row.addWidget(self.filter, 2)
        filter_row.addWidget(self.empty, 1)
        filter_row.addStretch(1)
        outer.addLayout(filter_row)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([texts.HEADERS[key] for key in COLUMNS])
        tidy_table(self.table)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)        # unsorted: the rows come already in the right order
        self.table.setMinimumHeight(TABLE_MIN_HEIGHT)
        outer.addWidget(self.table, 1)
        self.filler = QWidget()                             # takes the room until the first reading is in
        outer.addWidget(self.filler, 1)
        self.note = LimitedNote()                           # why the list is not complete (the app never asks for admin)
        self.note.hide()
        outer.addWidget(self.note)
        self._show_list(False)

    # ----- reading -----

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded:                    # nothing slow before the window is up: the first reading starts here
            self._loaded = True
            self.refresh()

    def refresh(self):
        if self.job is not None and self.job.active:
            return
        self._busy(True)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, lambda job: logic.read(self.ctx.platform), start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(self.show_failure)
        self.job.start()

    def stop(self):
        """Called by the window when it closes."""
        if self.job is not None:
            self.job.cancel()

    def _show_list(self, shown: bool):
        for widget in (self.filter, self.table):
            widget.setVisible(shown)
        self.filler.setVisible(not shown)

    def _busy(self, busy: bool):
        self.refresh_button.setEnabled(not busy)
        self.loading.setVisible(busy)
        self.header.setVisible(not busy and self.header.status is not None)

    # ----- window thread -----

    def _finished(self, snapshot):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and snapshot is not None:
            self.show_snapshot(snapshot)

    def show_failure(self, detail: str):
        """The reading failed: critical shape + what went wrong; Refresh offers to try again."""
        self._busy(False)
        sentence, summary = split_verdict(texts.FAILED.format(detail=detail))
        self.header.set_verdict(Status.CRITICAL, sentence, summary)
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())
        self.refresh_button.setText(' ' + texts.TRY_AGAIN)
        self._show_list(self.snapshot is not None)

    def show_snapshot(self, snapshot: logic.Snapshot):
        self.snapshot = snapshot
        self.loading.hide()
        sentence, summary = split_verdict(snapshot.verdict.text)
        self.header.set_verdict(snapshot.verdict.status, sentence, summary)
        self.header.show()
        self.refresh_button.setText(' ' + texts.REFRESH)
        self.note.set_text(snapshot.note)
        self.note.setVisible(bool(snapshot.note))
        self.setAccessibleDescription(f'{self.header.accessibleName()} {snapshot.note}'.strip())
        self._show_list(True)
        self._fill()

    def _fill(self, *_):
        """Show the rows that match the filter (the table is rebuilt: a few hundred rows at most)."""
        rows = logic.filtered(self.snapshot.rows, self.filter.text()) if self.snapshot else []
        table = self.table
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        number_font = theme.ui_font('table', tabular=True)
        for number, row in enumerate(rows):
            program = texts.COPIES.format(program=row.program, count=row.copies) if row.copies > 1 else row.program
            cells = (program, row.protocol, row.port, texts.STATES[row.state], row.details)
            for column, value in enumerate(cells):
                item = QTableWidgetItem()
                item.setData(Qt.ItemDataRole.DisplayRole, value)          # a number stays a number: it sorts as one
                item.setToolTip(str(value))                               # the whole text, when the cell shows less
                if column in (2, 4):
                    item.setFont(number_font)
                table.setItem(number, column, item)
        table.setSortingEnabled(True)
        for column in range(len(COLUMNS)):
            table.resizeColumnToContents(column)
        table.setColumnWidth(0, min(table.columnWidth(0), MAX_PROGRAM_WIDTH))
        shown_none = bool(self.snapshot and self.snapshot.rows and not rows)
        self.empty.setText(texts.NO_MATCH)
        self.empty.setVisible(shown_none)
