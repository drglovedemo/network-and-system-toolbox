"""The Startup apps page: the verdict at the top (with the page's one button, "Refresh"), then "Starts with your
computer" (a filter, the table, and a "Limited:" note under it when the system hides some items) and "Running in the
background" (a line of totals and a table). Reading runs as a background job (``ctx.jobs``), started when the page is
first shown. Nothing is changed or saved.

States: loading (first read: a title and a thin bar), result, error (critical verdict, the button says "Try again"). A
later Refresh keeps the result and shows only the thin bar. Colours come only from the style sheet and, for the muted
cells (the program path, turned-off rows), from ``theme.COLOURS`` read at paint time by ``_CellLook``.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QLineEdit, QProgressBar, QSizePolicy,
                               QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import theme
from core.jobs import DONE
from core.verdict import Status, word as status_word
from core.widgets import LimitedNote, VerdictHeader, button, label, scrolling_page, tidy_table

from . import logic, texts

TOOL = 'startup_apps'
START_COLUMNS = ('name', 'publisher', 'starts', 'state', 'program')
RUN_COLUMNS = ('name', 'cpu', 'memory')
PROGRAM_COLUMN = START_COLUMNS.index('program')
NUMBER_COLUMNS = (RUN_COLUMNS.index('cpu'), RUN_COLUMNS.index('memory'))
MAX_NAME_WIDTH = 260                        # px: a long name is cut rather than pushing the other columns away
FILTER_WIDTH = 360
PROGRESS_WIDTH = 420
MUTED_ROLE = Qt.ItemDataRole.UserRole + 1   # a cell drawn in the muted ink (the path, a turned-off item)
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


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


class _CellLook(QStyledItemDelegate):
    """Muted cells take the muted ink of the ACTIVE mode, looked up every time a cell is painted (never kept), so a
    light/dark switch needs nothing here. Paths are in Plex Mono; numbers use tabular figures."""

    def __init__(self, mono=(), numbers=(), parent=None):
        super().__init__(parent)
        self.mono, self.numbers = set(mono), set(numbers)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.data(MUTED_ROLE):
            option.palette.setColor(QPalette.ColorRole.Text, QColor.fromString(theme.COLOURS['ink_muted']))
        if index.column() in self.mono:
            option.font = theme.ui_font('table', mono=True)
            option.textElideMode = Qt.TextElideMode.ElideMiddle         # keep the program's name at the end
        elif index.column() in self.numbers:
            option.font = theme.ui_font('table', tabular=True)


class _Table(QTableWidget):
    """A report table as tall as its rows, so the page scrolls as one instead of a table scrolling inside it."""

    def __init__(self, columns, headers, mono=(), numbers=(), stretch=None):
        super().__init__(0, len(columns))
        self.setHorizontalHeaderLabels([headers[key] for key in columns])
        for column in numbers:
            self.horizontalHeaderItem(column).setTextAlignment(RIGHT)
        tidy_table(self)
        self.setWordWrap(False)
        self.setItemDelegate(_CellLook(mono, numbers, self))
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSortingEnabled(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        header = self.horizontalHeader()
        if stretch is None:
            header.setStretchLastSection(True)
        else:                                   # numbers stay together at the right, the name takes the room
            header.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)   # unsorted: the rows come already in order
        header.sectionResized.connect(lambda *_: self.fit())

    def fit(self):
        """Height = header + rows (+ the side-scroll bar when the columns are wider than the page)."""
        height = self.horizontalHeader().height() + sum(self.rowHeight(r) for r in range(self.rowCount()))
        if self.horizontalHeader().length() > self.viewport().width() + 1:
            height += self.horizontalScrollBar().sizeHint().height()
        self.setFixedHeight(height + 2 * self.frameWidth())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()


class StartupAppsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.snapshot: logic.Snapshot | None = None
        self.failed = False
        self._loaded = False

        body = scrolling_page(self)
        self.working = label(texts.WORKING, 'title', wrap=True)          # loading: the first read, nothing shown yet
        body.addWidget(self.working)
        self.header = VerdictHeader()
        # Its own policy caps it at the height of its one-line layout, so in a narrow window the wrapped verdict was
        # squeezed; Preferred lets it take the height its words need (the stretch below takes the spare room).
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.refresh_button = button(texts.REFRESH, 'primary', on_click=self.refresh)
        self.header.add_action(self.refresh_button)
        body.addWidget(self.header)
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setMaximumWidth(PROGRESS_WIDTH)
        self.progress.setAccessibleName(texts.WORKING)
        body.addWidget(self.progress)

        self.content = QWidget()
        col = QVBoxLayout(self.content)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[3])
        self.starts_heading = label(texts.STARTS_HEADING, 'section')
        col.addWidget(self.starts_heading)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(texts.FILTER_PLACEHOLDER)
        self.filter.setAccessibleName(texts.FILTER_PLACEHOLDER)
        self.filter.setClearButtonEnabled(True)
        self.filter.setMaximumWidth(FILTER_WIDTH)
        self.filter.textChanged.connect(self._fill_starts)
        col.addWidget(self.filter)
        self.starts = _Table(START_COLUMNS, texts.START_HEADERS, mono=(PROGRAM_COLUMN,))
        col.addWidget(self.starts)
        self.empty = label(texts.NO_MATCH, 'dim', wrap=True)                # a filter that matches nothing
        col.addWidget(self.empty)
        self.limited = LimitedNote()                                        # what the system would not show
        for index in range(2):                  # shape and "Limited:" beside the FIRST line of a long reason
            self.limited.layout().itemAt(index).setAlignment(Qt.AlignmentFlag.AlignTop)
        col.addWidget(self.limited)
        self.running_heading = label(texts.RUNNING_HEADING, 'section')
        col.addWidget(self.running_heading)
        self.running_text = label(role='dim', wrap=True, selectable=True)
        col.addWidget(self.running_text)
        self.running = _Table(RUN_COLUMNS, texts.RUN_HEADERS, numbers=NUMBER_COLUMNS, stretch=0)
        col.addWidget(self.running)
        body.addWidget(self.content)
        body.addStretch(1)
        self._show_state()

    # ----- reading -----

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded:                    # nothing slow before the window is up: the first reading starts here
            self._loaded = True
            self.refresh()

    def refresh(self):
        if self.job is not None and self.job.active:
            return
        self.failed = False
        self.refresh_button.setText(texts.REFRESH)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, lambda job: logic.read(self.ctx.platform), start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(self.show_problem)
        self._show_state()
        self.job.start()

    def stop(self):
        """Called by the window when it closes."""
        if self.job is not None:
            self.job.cancel()

    def busy(self) -> bool:
        return self.job is not None and self.job.active

    def _show_state(self):
        """Loading (nothing to show yet), error, or a result; a later Refresh keeps the result and adds the bar."""
        result = self.snapshot is not None and not self.failed
        first = not result and not self.failed
        self.working.setVisible(first)
        self.header.setVisible(not first)
        self.progress.setVisible(self.busy() or first)
        self.content.setVisible(result)
        self.refresh_button.setEnabled(not self.busy())

    # ----- window thread -----

    def _finished(self, snapshot):
        if self.job is not None and self.job.state == DONE and snapshot is not None:
            self.show_snapshot(snapshot)
        else:
            self._show_state()

    def show_problem(self, message: str):
        """The read failed: a critical verdict that says what to do, and the button offers to try again."""
        self.failed = True
        detail = (message or '').strip().rstrip('.') or texts.FAILED
        self.header.set_verdict(Status.CRITICAL, texts.FAILED, texts.FAILED_DETAIL.format(detail=detail))
        self.refresh_button.setText(texts.TRY_AGAIN)
        self.setAccessibleDescription(self.header.accessibleName())
        self._show_state()

    def show_snapshot(self, snapshot: logic.Snapshot):
        self.failed = False
        self.snapshot = snapshot
        self.refresh_button.setText(texts.REFRESH)
        self.header.set_verdict(snapshot.verdict.status, snapshot.verdict.text, snapshot.info)
        self.limited.set_text(snapshot.limited)
        self.limited.setVisible(bool(snapshot.limited))
        has_starts = bool(snapshot.starts)                  # none: the verdict already says so, no empty table
        for widget in (self.starts_heading, self.filter, self.starts):
            widget.setVisible(has_starts)
        self.running_text.setText(snapshot.running_text)
        self.running.setVisible(bool(snapshot.running))
        limited = f' {status_word(Status.LIMITED)}. {snapshot.limited}' if snapshot.limited else ''
        self.setAccessibleDescription(self.header.accessibleName() + limited)
        self._fill_starts()
        self._fill_running()
        self._show_state()

    def _fill_starts(self, *_):
        """Show the startup rows that match the filter (rebuilt each time: a few dozen rows)."""
        rows = logic.filtered(self.snapshot.starts, self.filter.text()) if self.snapshot else []
        table = self.starts
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        for number, row in enumerate(rows):
            cells = (row.name, row.publisher, texts.KINDS[row.kind], texts.STATES[row.state], row.program)
            for column, value in enumerate(cells):
                item = _Item(value, value.lower())
                item.setToolTip(row.command if column == PROGRAM_COLUMN and row.command else value)
                item.setData(MUTED_ROLE, column == PROGRAM_COLUMN or row.state == 'off')  # the path; an item that is off
                table.setItem(number, column, item)
        table.setSortingEnabled(True)
        table.setColumnHidden(START_COLUMNS.index('publisher'),             # a Mac names no publishers
                              not any(row.publisher for row in self.snapshot.starts) if self.snapshot else False)
        for column in range(len(START_COLUMNS) - 1):
            table.resizeColumnToContents(column)
        table.setColumnWidth(0, min(table.columnWidth(0), MAX_NAME_WIDTH))
        table.fit()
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
                if column in NUMBER_COLUMNS:
                    item.setTextAlignment(RIGHT)
                table.setItem(number, column, item)
        table.setSortingEnabled(True)
        for column in NUMBER_COLUMNS:
            table.resizeColumnToContents(column)
        table.fit()
