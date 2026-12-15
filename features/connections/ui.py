"""The Connections page: a Refresh button, a filter, the verdict (with a "Limited" badge and its plain reason when the
system hides some programs) and a table of programs with their connections and open ports. Reading runs as a background
job (``ctx.jobs``); the first reading starts when the page is first shown. Nothing is changed or saved.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLineEdit, QProgressBar, QTableWidget,
                               QTableWidgetItem, QWidget)

from core.jobs import DONE
from core.verdict import Status, label as status_label
from core.widgets import TABLE_MIN_HEIGHT, scrolling_page, button, label, line, restyle

from . import logic, texts

TOOL = 'connections'
COLUMNS = ('program', 'type', 'port', 'state', 'details')
MAX_PROGRAM_WIDTH = 340                     # px: a long program name is cut rather than pushing the other columns away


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
        outer.addWidget(label(texts.INTRO, 'dim', wrap=True))

        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.refresh_button = button(texts.REFRESH, 'primary', on_click=self.refresh)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(texts.FILTER_PLACEHOLDER)
        self.filter.setAccessibleName(texts.FILTER_PLACEHOLDER)
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self._fill)
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(120)
        self.progress.hide()
        controls.addWidget(self.refresh_button)
        controls.addWidget(self.filter, 1)
        controls.addWidget(self.progress)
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
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)        # unsorted: the rows come already in the right order
        self.table.setMinimumHeight(TABLE_MIN_HEIGHT)
        outer.addWidget(self.table, 1)
        self.empty = label(role='dim', wrap=True)
        self.empty.hide()
        outer.addWidget(self.empty)

    # ----- reading -----

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded:                    # nothing slow before the window is up: the first reading starts here
            self._loaded = True
            self.refresh()

    def refresh(self):
        if self.job is not None and self.job.active:
            return
        self.problem.hide()
        self.refresh_button.setEnabled(False)
        self.progress.show()
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, lambda job: logic.read(self.ctx.platform), start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(lambda message: self.show_problem(texts.FAILED.format(detail=message)))
        self.job.start()

    def stop(self):
        """Called by the window when it closes."""
        if self.job is not None:
            self.job.cancel()

    # ----- window thread -----

    def _finished(self, snapshot):
        self.refresh_button.setEnabled(True)
        self.progress.hide()
        if self.job is not None and self.job.state == DONE and snapshot is not None:
            self.show_snapshot(snapshot)

    def show_problem(self, message: str):
        self.refresh_button.setEnabled(True)
        self.progress.hide()
        self.problem.setText(message)
        self.problem.show()

    def show_snapshot(self, snapshot: logic.Snapshot):
        self.problem.hide()
        self.snapshot = snapshot
        self.status.setText(status_label(snapshot.verdict.status))
        restyle(self.status, 'verdict', snapshot.verdict.status.value)
        self.status.show()
        self.verdict.setText(snapshot.verdict.text)
        self.verdict.show()
        self.note.setText(snapshot.note)
        self.note.setVisible(bool(snapshot.note))
        self.setAccessibleDescription(f'{status_label(snapshot.verdict.status)}. {snapshot.verdict.text} {snapshot.note}')
        self._fill()

    def _fill(self, *_):
        """Show the rows that match the filter (the table is rebuilt: a few hundred rows at most)."""
        rows = logic.filtered(self.snapshot.rows, self.filter.text()) if self.snapshot else []
        table = self.table
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        for number, row in enumerate(rows):
            program = texts.COPIES.format(program=row.program, count=row.copies) if row.copies > 1 else row.program
            cells = (program, row.protocol, row.port, texts.STATES[row.state], row.details)
            for column, value in enumerate(cells):
                item = QTableWidgetItem()
                item.setData(Qt.ItemDataRole.DisplayRole, value)          # a number stays a number: it sorts as one
                item.setToolTip(str(value))                               # the whole text, when the cell shows less
                table.setItem(number, column, item)
        table.setSortingEnabled(True)
        for column in range(len(COLUMNS)):
            table.resizeColumnToContents(column)
        table.setColumnWidth(0, min(table.columnWidth(0), MAX_PROGRAM_WIDTH))
        shown_none = bool(self.snapshot and self.snapshot.rows and not rows)
        self.empty.setText(texts.NO_MATCH)
        self.empty.setVisible(shown_none)
