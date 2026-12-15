"""The Home devices page: the verdict at the top left (before the first scan: what the scan does) with Scan at the top
right (and Cancel while it runs), what the list can't show under the verdict, and a table of devices. Nothing happens
until Scan is clicked; the scan is a background job (``ctx.jobs``), so the window never freezes and Cancel works at any
moment. Nothing is saved (hardware addresses are only shown). Colours come only from the style sheet and the shared
widgets (DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QHBoxLayout, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from core import theme
from core.jobs import DONE
from core.widgets import TABLE_MIN_HEIGHT, PageState, VerdictHeader, button, scrolling_page, split_verdict, tidy_table

from . import logic, texts

TOOL = 'lan_devices'
COLUMNS = ('name', 'address', 'hardware', 'note')
MAX_NAME_WIDTH = 320                    # px: a long name is cut (its tooltip has it whole)
SORT_ROLE = Qt.ItemDataRole.UserRole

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

        self.state = PageState()                            # empty (what the scan does), loading, error
        states.addWidget(self.state)

        # The result; what the list can't show is its summary
        self.header = VerdictHeader()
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
        self.state.empty(texts.EMPTY_TITLE, texts.INTRO)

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
        shown = self.header.status is not None              # a result is on the page
        if busy:
            self.state.loading(texts.WORKING, texts.STAGE_NETWORK, 0)
        elif self.state.kind == 'loading':
            if shown:
                self.state.clear()
            else:                                           # cancelled before any result: back to the start
                self.state.empty(texts.EMPTY_TITLE, texts.INTRO)
        self.header.setVisible(not busy and shown)
        self._show_table(not busy and self.table.rowCount() > 0)

    def _show_table(self, shown: bool):
        self.table.setVisible(shown)
        self.filler.setVisible(not shown)

    # ----- window thread -----

    def _on_progress(self, percent: float, text: str):
        if self.job is not None and self.job.active and self.state.kind == 'loading':
            self.state.loading(texts.WORKING, text, percent)

    def _finished(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.show_result(result)

    def show_failure(self, detail: str):
        """The scan failed: critical shape + what went wrong; Scan offers to try again."""
        self._busy(False)
        self.header.hide()
        self._show_table(False)
        self.state.error(*split_verdict(texts.FAILED.format(detail=detail)))
        self.scan_button.setText(' ' + texts.TRY_AGAIN)
        self.setAccessibleDescription(self.state.accessibleName())

    def show_result(self, result: logic.Result):
        self.result = result
        sentence, rest = split_verdict(result.verdict.text)
        summary = ' '.join(part for part in (rest, result.note) if part)
        self.state.clear()
        self.header.set_verdict(result.verdict.status, sentence, summary)
        self.header.show()
        self.setAccessibleDescription(self.header.accessibleName())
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
