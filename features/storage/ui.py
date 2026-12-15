"""The Storage explorer page: pick a drive or folder → Scan (a background job with Cancel and progress) → the verdict
first, the numbers under it, then a table of what is in the place being shown, biggest first (size, % of this folder,
items). Open (or a double-click) goes one level deeper, Up goes back; "Show in Explorer / Finder" reveals the selection.
READ-ONLY: there is no delete, move or rename anywhere on this page. The scan is kept in memory for this session only;
the last chosen folder is the only thing saved (``storage_folder`` in the settings).
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QProgressBar,
                               QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core.jobs import CANCELLED, DONE
from core.theme import PALETTE
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, button, label, line, restyle

from . import logic, texts

TOOL = 'storage'
SETTING = 'storage_folder'          # the last folder chosen with "Choose a folder…"
COLUMNS = ('name', 'type', 'size', 'percent', 'items')
ROW_ROLE = Qt.ItemDataRole.UserRole          # the logic.Row on the name cell
SHARE_ROLE = Qt.ItemDataRole.UserRole + 1    # the % of the folder, for the bar
BAR_HEIGHT = 3                               # px


class BarDelegate(QStyledItemDelegate):
    """The '% of this folder' cell: the number, with a thin neutral grey bar along the bottom (status is the badge's
    job, so the bar is never coloured)."""

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        share = index.data(SHARE_ROLE)
        if share is None:
            return
        rect = option.rect.adjusted(8, 0, -8, -3)
        width = max(1, round(rect.width() * min(100.0, share) / 100)) if share > 0 else 0
        if width:
            painter.fillRect(rect.left(), rect.bottom() - BAR_HEIGHT + 1, width, BAR_HEIGHT, QColor(PALETTE['meter']))


class StoragePage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.scan: logic.Scan | None = None
        self.current: logic.Node | None = None       # the folder being shown
        self.disk = None                             # the drive the scanned place is on (as it was at the scan)
        self.disks: list = []
        self._disk_at_start = None
        self._rows: list[logic.Row] = []
        self._loaded = False
        self._base = getattr(ctx.platform, 'size_base', 1024)
        self._manager = texts.MANAGERS.get(getattr(ctx.platform, 'name', ''), texts.MANAGERS['other'])

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(10)
        outer.addWidget(label(texts.INTRO, 'dim', wrap=True))

        controls = QHBoxLayout()
        controls.setSpacing(10)
        controls.addWidget(label(texts.PICK_LABEL, 'dim'))
        self.picker = QComboBox()
        self.picker.setMinimumWidth(260)
        self.picker.setAccessibleName(texts.PICK_LABEL)
        self.choose_button = button(texts.CHOOSE_FOLDER, on_click=self.choose_folder)
        self.scan_button = button(texts.SCAN, 'primary', on_click=self.start)
        self.scan_button.setEnabled(False)              # until the drives are listed
        self.cancel_button = button(texts.CANCEL, on_click=self.cancel)
        self.cancel_button.hide()
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(140)
        self.progress.hide()
        for widget in (self.picker, self.choose_button, self.scan_button, self.cancel_button, self.progress):
            controls.addWidget(widget)
        controls.addStretch(1)
        outer.addLayout(controls)
        self.working = label(role='dim')
        self.working.hide()
        outer.addWidget(self.working)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.status = label(status_label(Status.GOOD), 'verdict')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.verdict = label(role='verdict', wrap=True, selectable=True)
        head.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(self.verdict, 1)
        outer.addLayout(head)
        self.status.hide()
        self.verdict.hide()
        self.details = label(role='dim', wrap=True, selectable=True)
        self.details.hide()
        outer.addWidget(self.details)
        notes = QHBoxLayout()
        notes.setSpacing(10)
        self.limited = StatusBadge(Status.LIMITED, texts.LIMITED_REASON)
        self.note = label(role='dim', wrap=True, selectable=True)
        notes.addWidget(self.limited, 0, Qt.AlignmentFlag.AlignTop)
        notes.addWidget(self.note, 1)
        outer.addLayout(notes)
        self.limited.hide()
        self.note.hide()
        self.problem = label(role='error', wrap=True, selectable=True)
        self.problem.hide()
        outer.addWidget(self.problem)
        self.hint = label(texts.NOT_YET, 'dim', wrap=True)
        outer.addWidget(self.hint)
        outer.addWidget(line())

        places = QHBoxLayout()
        places.setSpacing(10)
        self.up_button = button(texts.UP, on_click=self.go_up)
        self.where = label(role='dim', selectable=True)
        self.open_button = button(texts.OPEN, on_click=self.open_selected)
        self.reveal_button = button(texts.SHOW_IN.format(manager=self._manager), on_click=self.reveal_selected)
        places.addWidget(self.up_button)
        places.addWidget(self.where, 1)
        places.addWidget(self.open_button)
        places.addWidget(self.reveal_button)
        outer.addLayout(places)
        for widget in (self.up_button, self.open_button, self.reveal_button):
            widget.setEnabled(False)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([texts.HEADERS[key] for key in COLUMNS])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setShowGrid(False)
        self.table.setSortingEnabled(False)             # always biggest first
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setItemDelegateForColumn(COLUMNS.index('percent'), BarDelegate(self.table))
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.itemActivated.connect(self._activated)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        outer.addWidget(self.table, 1)
        self.empty = label(texts.EMPTY_FOLDER, 'dim', wrap=True)
        self.empty.hide()
        outer.addWidget(self.empty)

    # ----- choosing the place -----

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded:                    # nothing slow before the window is up: the drives are listed here
            self._loaded = True
            job = self.ctx.jobs.submit(texts.SCANNING, TOOL, lambda job: self.ctx.platform.disks(), start=False)
            job.finished.connect(self._drives_listed)
            job.start()

    def _drives_listed(self, disks):
        self.disks = list(disks or [])
        self.picker.clear()
        for disk in sorted(self.disks, key=lambda d: (not d.system, d.name.lower())):
            percent = round(100 * (disk.total - disk.free) / disk.total) if disk.total else 0
            self.picker.addItem(texts.DRIVE_ENTRY.format(name=disk.name, total=logic.format_bytes(disk.total, self._base),
                                                         percent=percent), disk.mount)
        saved = self.ctx.settings.get(SETTING, '')
        if saved and os.path.isdir(saved):
            self._set_folder(saved)
        self.scan_button.setEnabled(self.picker.count() > 0 and not self._busy())

    def choose_folder(self):
        start = self.ctx.settings.get(SETTING, '') or ''
        path = self._pick_folder(start)
        if path:
            self._set_folder(os.path.normpath(path))
            self.ctx.settings.set(SETTING, os.path.normpath(path))
            self.scan_button.setEnabled(not self._busy())

    def _pick_folder(self, start: str) -> str:
        """The folder the owner picks in the system's dialog ('' when cancelled)."""
        return QFileDialog.getExistingDirectory(self, texts.CHOOSE_TITLE, start)

    def _set_folder(self, path: str):
        """Put one chosen folder at the end of the list (a second choice replaces it) and select it."""
        last = self.picker.count() - 1
        if last >= 0 and self.picker.itemData(last, Qt.ItemDataRole.UserRole + 1) == 'folder':
            self.picker.removeItem(last)
        self.picker.addItem(texts.CHOSEN_FOLDER.format(path=path), path)
        index = self.picker.count() - 1
        self.picker.setItemData(index, 'folder', Qt.ItemDataRole.UserRole + 1)
        self.picker.setCurrentIndex(index)

    # ----- scanning -----

    def _busy(self) -> bool:
        return self.job is not None and self.job.active

    def start(self):
        path = self.picker.currentData()
        if not path or self._busy():
            return
        disk = logic.disk_for(path, self.disks)
        expected = (disk.total - disk.free) if disk is not None and logic.is_drive_root(path, disk) else None
        self.problem.hide()
        self.scan_button.setEnabled(False)
        self.choose_button.setEnabled(False)
        self.picker.setEnabled(False)
        self.cancel_button.show()
        self.progress.setRange(0, 0)
        self.progress.show()
        self.working.setText(texts.SCANNING)
        self.working.show()
        self.job = self.ctx.jobs.submit(texts.SCANNING, TOOL, lambda job: self._work(job, path, expected), start=False)
        self.job.changed.connect(self._progress)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(self._failed)
        self._disk_at_start = disk
        self.job.start()

    def _work(self, job, path: str, expected):
        """Runs on the job's thread: the scan, reporting progress (a real percentage when the whole drive is scanned,
        since the drive says how much is used; otherwise just 'busy')."""
        def report(folders: int, size: int):
            percent = min(99.0, 100.0 * size / expected) if expected else None
            job.report(percent, texts.PROGRESS.format(folders, size=logic.format_bytes(size, self._base)))
        platform = self.ctx.platform
        return logic.scan(path, job.token, report, same_drive=platform.same_drive_devices(path),
                          skip=platform.duplicate_paths(path))

    def cancel(self):
        if self._busy():
            self.job.cancel()

    def stop(self):
        """Called by the window when it closes."""
        self.cancel()

    # ----- window thread -----

    def _progress(self):
        job = self.job
        if job is None:
            return
        if job.progress is None:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(int(job.progress))
        if job.message:
            self.working.setText(job.message)

    def _end_scanning(self):
        self.progress.hide()
        self.cancel_button.hide()
        self.working.hide()
        self.picker.setEnabled(True)
        self.choose_button.setEnabled(True)
        self.scan_button.setEnabled(self.picker.count() > 0)

    def _finished(self, result):
        self._end_scanning()
        job = self.job
        if job is not None and job.state == CANCELLED:
            self.problem.setText(texts.CANCELLED_NOTE)
            self.problem.show()
        elif job is not None and job.state == DONE and result is not None:
            self.scan = result
            self.disk = self._disk_at_start
            self.hint.hide()
            self.show_node(result.root)

    def _failed(self, message: str):
        self._end_scanning()
        self.problem.setText(texts.FAILED.format(detail=message))
        self.problem.show()

    # ----- showing one place -----

    def show_node(self, node: logic.Node):
        """Show the folders and files directly in ``node``: verdict, numbers, table."""
        self.current = node
        self.problem.hide()
        at_drive = node is self.scan.root and logic.is_drive_root(self.scan.path, self.disk)
        verdict = logic.verdict_for(node, self.disk, self._base, at_drive=at_drive)
        self.status.setText(status_label(verdict.status))
        restyle(self.status, 'verdict', verdict.status.value)
        self.status.show()
        self.verdict.setText(verdict.text)
        self.verdict.show()
        self.details.setText(logic.details_for(self.scan, node, self.disk, self._base))
        self.details.show()
        note = logic.limited_note(self.scan)
        self.note.setText(note)
        self.note.setVisible(bool(note))
        self.limited.setVisible(bool(self.scan.unreadable))
        self.setAccessibleDescription(f'{status_label(verdict.status)}. {verdict.text} {note}'.strip())
        self.where.setText(texts.PLACE.format(path=node.path()))
        self.up_button.setEnabled(node.parent is not None)
        self.reveal_button.setEnabled(True)
        self._fill(node)

    def _fill(self, node: logic.Node):
        self._rows = logic.rows_of(node)
        table = self.table
        table.setRowCount(len(self._rows))
        for number, row in enumerate(self._rows):
            if row.kind == logic.OTHERS:
                name = texts.SMALLER_FILES.format(row.items)
                kind, items = '', ''
            else:
                name = f'{row.name} {texts.NOT_READ}' if row.unreadable else row.name
                kind = texts.FOLDER_TYPE if row.kind == logic.FOLDER else texts.FILE_TYPE
                items = logic.format_count(row.items) if row.kind == logic.FOLDER else ''
            cells = (name, kind, logic.format_bytes(row.size, self._base), logic.format_percent(row.percent), items)
            for column, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                if column in (2, 4):                      # numbers line up on the right; the % sits over its bar
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if column == 0:
                    item.setData(ROW_ROLE, number)
                if column == 3:
                    item.setData(SHARE_ROLE, row.percent)
                table.setItem(number, column, item)
        for column in range(1, len(COLUMNS)):
            table.resizeColumnToContents(column)
        table.clearSelection()
        self.empty.setVisible(not self._rows)
        self._selection_changed()

    def _selected(self) -> logic.Row | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return self._rows[rows[0].row()] if rows and rows[0].row() < len(self._rows) else None

    def _selection_changed(self):
        row = self._selected()
        self.open_button.setEnabled(row is not None and logic.can_open(row))

    # ----- going deeper, going up, showing in the file manager -----

    def _activated(self, item):
        number = item.row()
        if 0 <= number < len(self._rows):
            self.open_row(self._rows[number])

    def open_row(self, row: logic.Row):
        if self.scan is not None and logic.can_open(row):
            self.show_node(row.node)

    def open_selected(self):
        row = self._selected()
        if row is not None:
            self.open_row(row)

    def go_up(self):
        if self.current is not None and self.current.parent is not None:
            came_from = self.current
            self.show_node(self.current.parent)
            for number, row in enumerate(self._rows):          # the folder just left stays selected
                if row.node is came_from:
                    self.table.selectRow(number)
                    break

    def reveal_selected(self):
        """Show the selected row (else the folder being shown) in Explorer / Finder, through the platform layer."""
        if self.current is None:
            return
        row = self._selected()
        path = logic.path_of(self.current, row) if row is not None else self.current.path()
        result = self.ctx.platform.reveal(path)
        if result is None:
            self.problem.hide()
        else:
            reason = texts.REVEAL_REASONS.get(result.reason, texts.REVEAL_REASONS['not_supported'])
            self.problem.setText(texts.REVEAL_FAILED.format(reason=reason))
            self.problem.show()
