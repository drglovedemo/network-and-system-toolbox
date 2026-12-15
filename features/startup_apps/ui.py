"""The Startup apps page: a "Check again" button, a filter, the verdict (with a "Limited" badge and a plain note when the
system hides some items), a table of what starts with the computer and a table of what runs in the background. Reading
runs as a background job (``ctx.jobs``), started when the page is first shown. Nothing is changed or saved.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLineEdit, QProgressBar, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core.jobs import DONE
from core.theme import PALETTE
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, button, label, line, restyle

from . import logic, texts

TOOL = 'startup_apps'
START_COLUMNS = ('name', 'publisher', 'starts', 'state', 'program')
RUN_COLUMNS = ('name', 'cpu', 'memory')
MAX_NAME_WIDTH = 260                        # px: a long name is cut rather than pushing the other columns away


class _Item(QTableWidgetItem):
    """A cell that shows text but sorts by a number (memory shows "1.4 GB", processor use "2.5 %")."""

    def __init__(self, text: str, sort_value):
        super().__init__(text)
        self.sort_value = sort_value

    def __lt__(self, other):
        mine, theirs = self.sort_value, getattr(other, 'sort_value', None)
        if mine is None or theirs is None:
            return mine is None and theirs is not None
        return mine < theirs


def _table(columns, headers) -> QTableWidget:
    table = QTableWidget(0, len(columns))
    table.setHorizontalHeaderLabels([headers[key] for key in columns])
    table.verticalHeader().hide()
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setShowGrid(False)
    table.setSortingEnabled(True)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    header = table.horizontalHeader()
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setStretchLastSection(True)
    header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)    # unsorted: the rows come already in the right order
    return table


class StartupAppsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.snapshot: logic.Snapshot | None = None
        self._loaded = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(12)
        outer.addWidget(label(texts.INTRO, 'dim', wrap=True))

        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.refresh_button = button(texts.CHECK_AGAIN, 'primary', on_click=self.refresh)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(texts.FILTER_PLACEHOLDER)
        self.filter.setAccessibleName(texts.FILTER_PLACEHOLDER)
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self._fill_starts)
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
        limited = QHBoxLayout()                 # what could not be read: its own "Limited" badge and plain reason
        limited.setSpacing(14)
        self.limited_badge = StatusBadge(Status.LIMITED)
        self.limited = label(role='dim', wrap=True, selectable=True)
        limited.addWidget(self.limited_badge, 0, Qt.AlignmentFlag.AlignTop)
        limited.addWidget(self.limited, 1)
        outer.addLayout(limited)
        self.note = label(role='dim', wrap=True, selectable=True)
        outer.addWidget(self.note)
        self.status.hide()
        self.verdict.hide()
        self.limited_badge.hide()
        self.limited.hide()
        self.note.hide()
        outer.addWidget(line())

        outer.addWidget(label(texts.STARTS_HEADING, 'section'))
        self.starts = _table(START_COLUMNS, texts.START_HEADERS)
        outer.addWidget(self.starts, 3)
        self.empty = label(role='dim', wrap=True)
        self.empty.hide()
        outer.addWidget(self.empty)

        outer.addWidget(label(texts.RUNNING_HEADING, 'section'))
        self.running_text = label(role='dim', wrap=True, selectable=True)
        outer.addWidget(self.running_text)
        self.running = _table(RUN_COLUMNS, texts.RUN_HEADERS)
        outer.addWidget(self.running, 2)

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
        self.limited.setText(snapshot.limited)
        self.limited.setVisible(bool(snapshot.limited))
        self.limited_badge.setVisible(bool(snapshot.limited))
        self.limited_badge.set_status(Status.LIMITED, snapshot.limited)
        self.note.setText(snapshot.info)
        self.note.setVisible(bool(snapshot.info))
        self.setAccessibleDescription(f'{status_label(snapshot.verdict.status)}. {snapshot.verdict.text} '
                                      f'{status_label(Status.LIMITED) + ". " if snapshot.limited else ""}'
                                      f'{snapshot.limited} {snapshot.info}')
        self.running_text.setText(snapshot.running_text)
        self._fill_starts()
        self._fill_running()

    def _fill_starts(self, *_):
        """Show the startup rows that match the filter (rebuilt each time: a few dozen rows)."""
        rows = logic.filtered(self.snapshot.starts, self.filter.text()) if self.snapshot else []
        table, dim = self.starts, QColor(PALETTE['dim'])
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        for number, row in enumerate(rows):
            cells = (row.name, row.publisher, texts.KINDS[row.kind], texts.STATES[row.state], row.program)
            for column, value in enumerate(cells):
                item = _Item(value, value.lower())
                item.setToolTip(row.command if column == len(cells) - 1 and row.command else value)
                if column == len(cells) - 1 or row.state == 'off':      # the path is dim; so is a turned-off item
                    item.setForeground(dim)
                table.setItem(number, column, item)
        table.setSortingEnabled(True)
        for column in range(len(START_COLUMNS) - 1):
            table.resizeColumnToContents(column)
        table.setColumnWidth(0, min(table.columnWidth(0), MAX_NAME_WIDTH))
        self.empty.setText(texts.NO_MATCH)
        self.empty.setVisible(bool(self.snapshot and self.snapshot.starts and not rows))

    def _fill_running(self):
        rows = self.snapshot.running if self.snapshot else ()
        table = self.running
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        for number, row in enumerate(rows):
            name = texts.COPIES.format(program=row.name, count=row.copies) if row.copies > 1 else row.name
            cpu = '' if row.cpu is None else texts.CPU.format(percent=f'{row.cpu:.1f}')
            memory = '' if row.memory is None else logic.format_bytes(row.memory)
            for column, (text, key) in enumerate(((name, row.name.lower()), (cpu, row.cpu), (memory, row.memory))):
                item = _Item(text, key)
                item.setToolTip(text)
                table.setItem(number, column, item)
        table.setSortingEnabled(True)
        for column in range(len(RUN_COLUMNS)):
            table.resizeColumnToContents(column)
        table.setColumnWidth(0, min(table.columnWidth(0), MAX_NAME_WIDTH))
