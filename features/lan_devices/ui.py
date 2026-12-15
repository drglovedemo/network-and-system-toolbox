"""The Home devices page: a Scan button (with Cancel and progress), the verdict at the top, a note on what the list can't
show and a table of devices. Nothing happens until Scan is clicked; the scan is a background job (``ctx.jobs``), so the
window never freezes and Cancel works at any moment. Nothing is saved.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QProgressBar, QTableWidget,
                               QTableWidgetItem, QWidget)

from core.jobs import DONE
from core.verdict import Status, label as status_label
from core.widgets import TABLE_MIN_HEIGHT, scrolling_page, button, label, line, restyle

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
        outer.addWidget(label(texts.INTRO, 'dim', wrap=True))

        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.scan_button = button(texts.SCAN, 'primary', on_click=self.start_scan)
        self.cancel_button = button(texts.CANCEL, on_click=self._cancel)
        self.cancel_button.hide()
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(160)
        self.progress.hide()
        self.message = label(role='dim')
        controls.addWidget(self.scan_button)
        controls.addWidget(self.cancel_button)
        controls.addWidget(self.progress)
        controls.addWidget(self.message, 1)
        outer.addLayout(controls)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.status = label(status_label(Status.GOOD), 'verdict')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.verdict = label(role='verdict', wrap=True, selectable=True)
        head.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(self.verdict, 1)
        outer.addLayout(head)
        self.problem = label(role='error', wrap=True, selectable=True)
        self.problem.hide()
        outer.addWidget(self.problem)
        self.note = label(role='dim', wrap=True, selectable=True)
        outer.addWidget(self.note)
        self.status.hide()
        self.verdict.hide()
        self.note.hide()
        outer.addWidget(line())

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([texts.HEADERS[key] for key in COLUMNS])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)
        self.table.setSortingEnabled(True)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)        # unsorted: the rows come in address order
        self.table.setMinimumHeight(TABLE_MIN_HEIGHT)
        outer.addWidget(self.table, 1)

    # ----- starting work -----

    def start_scan(self):
        if self.job is not None and self.job.active:
            return
        self.problem.hide()
        self._busy(True)

        def work(job):
            def progress(percent, text):
                job.report(percent, text)
                self.relay.progress.emit(float(percent), text)
            return logic.run(self.ctx.platform, check=job.token.check, progress=progress)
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
        self.scan_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.progress.setValue(0)
        self.progress.setVisible(busy)
        self.message.setText(texts.WORKING if busy else '')

    # ----- window thread -----

    def _on_progress(self, percent: float, text: str):
        if self.job is not None and self.job.active:
            self.progress.setValue(max(0, min(100, round(percent))))
            self.message.setText(text)

    def _finished(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.show_result(result)

    def show_problem(self, message: str):
        self._busy(False)
        self.problem.setText(message)
        self.problem.show()

    def show_result(self, result: logic.Result):
        self.problem.hide()
        self.result = result
        self.status.setText(status_label(result.verdict.status))
        restyle(self.status, 'verdict', result.verdict.status.value)
        self.status.show()
        self.verdict.setText(result.verdict.text)
        self.verdict.show()
        self.note.setText(result.note)
        self.note.setVisible(bool(result.note))
        self.setAccessibleDescription(f'{status_label(result.verdict.status)}. {result.verdict.text} {result.note}')
        self._fill(result.rows)

    def _fill(self, rows):
        table = self.table
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        for number, row in enumerate(rows):
            cells = ((row.name, None), (row.address, row.sort), (row.hardware, None), (row.note, None))
            for column, (value, key) in enumerate(cells):
                item = _Item(value)
                if key is not None:
                    item.setData(SORT_ROLE, key)
                item.setToolTip(value)
                table.setItem(number, column, item)
        table.setSortingEnabled(True)
        for column in range(len(COLUMNS)):
            table.resizeColumnToContents(column)
        table.setColumnWidth(0, min(table.columnWidth(0), MAX_NAME_WIDTH))
