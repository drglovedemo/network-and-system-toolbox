"""The Traceroute page: the verdict at the top left (before the first trace: what the tool does), a site and the Trace
button (with Cancel), then the table of hops, which fills in while the trace runs. The trace is a background job
(``ctx.jobs``), so the window never freezes and Cancel works at any hop. Colours come only from the style sheet, the
shared widgets and a delegate that reads the theme while painting (DESIGN.md: never cache a colour).
"""
from __future__ import annotations

import re

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLineEdit, QProgressBar, QSizePolicy,
                               QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import theme
from core.jobs import DONE
from core.verdict import Status
from core.widgets import (TABLE_MIN_HEIGHT, StatusBadge, VerdictHeader, button, label, scrolling_page, tabular,
                          tidy_table)

from . import logic, texts

TOOL = 'traceroute'
NARROW = 600               # px of table width: below this the address and delay columns are cut (tooltips have them)
COLUMNS = (texts.HEADER_HOP, texts.HEADER_ADDRESS, texts.HEADER_DELAY, '')
QUIET_ROLE = Qt.ItemDataRole.UserRole + 1          # a hop that did not answer: its words are drawn muted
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
    """Carries each finished hop and each hop that starts from the job's thread to the page (Qt queues them onto the
    window's thread)."""
    hop = Signal(object)
    started = Signal(int)


class _QuietRows(QStyledItemDelegate):
    """Draws the cells of a hop that did not answer in the muted ink, read from the theme at paint time."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.data(QUIET_ROLE):
            option.palette.setColor(QPalette.ColorRole.Text, QColor(theme.COLOURS['ink_muted']))


class TraceroutePage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.relay = _Relay(self)
        self.relay.hop.connect(self._on_hop)
        self.relay.started.connect(self._on_started)

        outer = scrolling_page(self)

        # Empty: what the tool does
        self.empty = QWidget()
        col = QVBoxLayout(self.empty)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.EMPTY_TITLE, 'title', wrap=True))
        self.intro = label(texts.INTRO, wrap=True)
        col.addWidget(self.intro)
        outer.addWidget(self.empty)

        # Loading: the hops fill in below while it runs
        self.loading = QWidget()
        col = QVBoxLayout(self.loading)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.WORKING, 'title'))
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)                        # "busy": nobody knows how many hops there will be
        self.progress.setTextVisible(False)
        self.progress.setMaximumWidth(theme.SIZE['range'] * 2)
        col.addWidget(self.progress)
        self.message = tabular(label(role='small'))
        col.addWidget(self.message)
        self.loading.hide()
        outer.addWidget(self.loading)

        # Result (or a failure: critical shape + what went wrong)
        self.header = VerdictHeader()
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)  # a long verdict wraps whole
        self.verdict = self.header.sentence
        self.header.hide()
        outer.addWidget(self.header)

        # The site
        form = QHBoxLayout()
        form.setContentsMargins(0, theme.SPACE[2], 0, 0)
        form.setSpacing(theme.SPACE[2])
        self.name = QLineEdit('example.com')
        self.name.setPlaceholderText(texts.NAME_PLACEHOLDER)
        self.name.setAccessibleName(texts.NAME_LABEL)
        self.name.returnPressed.connect(self.start_trace)
        tabular(self.name, mono=True)
        self.trace_button = button(texts.TRACE, 'primary', on_click=self.start_trace, icon='route')
        self.cancel_button = button(texts.CANCEL, on_click=self._cancel)
        self.cancel_button.hide()
        form.addWidget(label(texts.NAME_LABEL, 'dim'))
        form.addWidget(self.name, 1)
        form.addWidget(self.trace_button)
        form.addWidget(self.cancel_button)
        outer.addLayout(form)
        self.problem = label(role='error', wrap=True, selectable=True)     # the typed site can't be traced
        self.problem.hide()
        outer.addWidget(self.problem)

        # The hops
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        tidy_table(self.table)
        self.table.setItemDelegate(_QuietRows(self.table))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setMinimumHeight(TABLE_MIN_HEIGHT)
        self.table.hide()
        outer.addSpacing(theme.SPACE[2])
        outer.addWidget(self.table, 1)
        self.filler = QWidget()                             # takes the room while there is no table
        outer.addWidget(self.filler, 1)
        self._rows_shown = 0

    # ----- starting work -----

    def start_trace(self):
        if self.job is not None and self.job.active:
            return
        name = logic.clean_name(self.name.text())
        if not name:
            self.show_problem(texts.EMPTY_NAME)
            return
        self.problem.hide()
        self.header.status = None                           # the old verdict goes: the new path fills in below
        self._clear_rows()
        self._busy(True, texts.WORKING)

        def work(job):
            return logic.run(name, self.ctx.platform, check=job.token.check, on_hop=self.relay.hop.emit,
                             progress=self.relay.started.emit)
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

    def _busy(self, busy: bool, message: str = ''):
        self.name.setEnabled(not busy)
        self.trace_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.loading.setVisible(busy)
        self.message.setText(message if busy else '')
        shown = self.header.status is not None              # a result (or a failure) is on the page
        self.empty.setVisible(not busy and not shown and self._rows_shown == 0)
        self.header.setVisible(not busy and shown)

    # ----- window thread -----

    def _on_started(self, number: int):
        self.message.setText(texts.HOP_WORKING.format(number=number))

    def _on_hop(self, hop):
        self._show_row(logic.row_of(hop))

    def _finished(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.show_result(result)

    def show_problem(self, message: str):
        """The typed site can't be traced: said right under the site box."""
        self.problem.setText(message)
        self.problem.show()

    def show_failure(self, detail: str):
        """The trace itself failed: critical shape + what went wrong; Trace offers to try again."""
        self._busy(False)
        sentence, summary = split_verdict(texts.FAILED.format(detail=detail))
        self.header.set_verdict(Status.CRITICAL, sentence, summary)
        self._show_header()
        self.trace_button.setText(' ' + texts.TRY_AGAIN)

    def _show_header(self):
        self.empty.hide()
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())

    def show_result(self, result: logic.Result):
        self.problem.hide()
        sentence, summary = split_verdict(result.verdict.text)
        self.header.set_verdict(result.verdict.status, sentence, summary)
        self._show_header()
        self.trace_button.setText(' ' + texts.TRACE)
        self._clear_rows()
        for row in result.rows:
            self._show_row(row)

    def _clear_rows(self):
        self.table.setRowCount(0)
        self.table.hide()
        self.filler.show()
        self._rows_shown = 0

    def _show_row(self, row: logic.Row):
        place = self._rows_shown
        table = self.table
        table.setRowCount(place + 1)
        quiet = row.address == texts.NO_ADDRESS
        data_font = theme.ui_font('table', tabular=True, mono=True)
        for column, value in enumerate((str(row.number), row.address, row.delay)):
            item = QTableWidgetItem(value)
            item.setData(QUIET_ROLE, quiet)
            item.setToolTip(value)
            if column == 1:
                item.setFont(data_font)
            elif column in (0, 2):
                item.setFont(theme.ui_font('table', tabular=True))
            table.setItem(place, column, item)
        note = QTableWidgetItem(row.note)
        note.setData(QUIET_ROLE, quiet or row.status == Status.GOOD and row.note == texts.NOTES['silent'])
        table.setItem(place, 3, note)
        if row.status != Status.GOOD:                       # the hop to look at: badge + words in a cell of its own
            note.setText('')
            cell = QWidget()
            inside = QHBoxLayout(cell)
            inside.setContentsMargins(theme.SPACE[2], 0, 0, 0)
            inside.setSpacing(theme.SPACE[2])
            inside.addWidget(StatusBadge(row.status, row.note))
            inside.addWidget(label(row.note, 'cell'), 1)
            table.setCellWidget(place, 3, cell)
        self._fit_columns()
        table.show()
        self.filler.hide()
        self._rows_shown += 1

    def _fit_columns(self):
        table = self.table
        for column in range(3):
            table.resizeColumnToContents(column)
        if table.width() < NARROW:
            for column, most in ((1, 130), (2, 110)):
                table.setColumnWidth(column, min(table.columnWidth(column), most))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._rows_shown:
            self._fit_columns()
