"""The Storage explorer page: pick a drive or folder → Scan (a background job with Cancel and progress) → the verdict
first, then (for a whole drive) one report row with how full the drive is against its healthy range, then a table of
what is in the place being shown, biggest first (size, % of this folder, items). Open (or a double-click) goes one
level deeper, Up goes back; "Show in Explorer / Finder" reveals the selection.

Page states (DESIGN.md "Page states"): empty ("Nothing scanned yet" + its own primary button), loading (title + thin
progress bar + "Scanned … so far" + Cancel; on a re-scan the old result stays below), result, error (critical verdict
+ "Try again"). Cancel is not an error: a muted line says nothing was kept.

READ-ONLY: there is no delete, move or rename anywhere on this page. The scan is kept in memory for this session only;
the last chosen folder is the only thing saved (``storage_folder`` in the settings). Colours come only from the style
sheet roles and, for the usage bar, from ``theme.COLOURS`` read while painting (nothing is cached, so a light/dark
switch needs no slot here).
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QHeaderView,
                               QLabel, QProgressBar, QSizePolicy, QStyledItemDelegate, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core import theme
from core.jobs import CANCELLED, DONE
from core.verdict import Status, word as status_word
from core.widgets import (TABLE_MIN_HEIGHT, LimitedNote, RangeStrip, StatusBadge, VerdictHeader, button, label, rule,
                          scrolling_page, tabular, tidy_table)

from . import logic, texts

TOOL = 'storage'
SETTING = 'storage_folder'          # the last folder chosen with "Choose a folder…"
COLUMNS = ('name', 'type', 'size', 'percent', 'items')
NUMBER_COLUMNS = (2, 3, 4)                   # size, % and items use tabular figures
RIGHT_COLUMNS = (2, 4)                       # size and items line up on the right; the % sits over its bar
ROW_ROLE = Qt.ItemDataRole.UserRole          # the logic.Row on the name cell
SHARE_ROLE = Qt.ItemDataRole.UserRole + 1    # the % of the folder, for the bar
KIND_ROLE = Qt.ItemDataRole.UserRole + 1     # picker entries: 'folder' for the chosen folder
NAME_ROLE = Qt.ItemDataRole.UserRole + 2     # picker entries: the drive's short name ('C:')
BAR_HEIGHT = 3                               # px
PROGRESS_WIDTH = 420                         # px: the loading bar's widest
PICKER_WIDTH = 360                           # px: the picker's widest
COMPACT_BELOW = 700                          # px of page width: below it, the narrow arrangement
REPORT_COLUMNS = ('status', 'check', 'result', 'range', 'where')


class BarDelegate(QStyledItemDelegate):
    """The '% of this folder' cell: the number, with a thin neutral bar along the bottom (status is the badge's job,
    so the bar is never a status colour). The colour is read from the theme at every paint."""

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        share = index.data(SHARE_ROLE)
        if share is None:
            return
        rect = option.rect.adjusted(8, 0, -8, -3)
        width = max(1, round(rect.width() * min(100.0, share) / 100)) if share > 0 else 0
        if width:
            painter.fillRect(rect.left(), rect.bottom() - BAR_HEIGHT + 1, width, BAR_HEIGHT,
                             theme.colour('rule_strong'))


class PathLabel(QLabel):
    """The path of the folder being shown, in Plex Mono, cut in the middle with '…' when the row is too narrow (the
    whole path is the tooltip and ``full_text()``)."""

    def __init__(self):
        super().__init__()
        self.setProperty('role', 'data')
        self._full = ''
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)

    def set_path(self, path: str) -> None:
        self._full = path
        self.setToolTip(path)
        self.setAccessibleName(path)
        self._elide()

    def full_text(self) -> str:
        return self._full

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def _elide(self):
        self.setText(self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideMiddle, max(0, self.width())))


class DriveReport(QWidget):
    """One report row for a whole scanned drive: Status | Check | Result | Healthy range | Where it sits (the range
    strip). Narrower than ``NARROW`` px, the Healthy range column goes (the strip's tooltip still says it) and the
    strip moves under the row."""

    NARROW = 600

    def __init__(self, parent=None):
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(theme.SPACE[3])
        self.grid.setVerticalSpacing(theme.SPACE[2])
        self.heads = {key: label(texts.REPORT_HEADERS[key], 'head', wrap=True) for key in REPORT_COLUMNS}
        self.top_rule = rule(strong=True)
        self.bottom_rule = rule()
        self.badge = StatusBadge(Status.GOOD)
        self.check = label('', 'cell', wrap=True)
        self.result = tabular(label('', 'cell', wrap=True))
        self.range = tabular(label('', 'small', wrap=True))
        for cell in (self.check, self.result, self.range):
            cell.setMinimumHeight(theme.SIZE['badge'])
            cell.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.reason = label('', 'small', wrap=True)
        self.reason.hide()
        self.strip = RangeStrip(0, 100, 0, logic.WARNING_FULL, '0 %', texts.DRIVE_SCALE_HIGH,
                                texts.DRIVE_HEALTHY.format(limit=logic.WARNING_FULL))
        self.wide: bool | None = None
        self._arrange(True)

    def set_drive(self, disk, percent: int, status: Status, base: int) -> None:
        reason = texts.DRIVE_REASON if status != Status.GOOD else ''
        self.badge.set_status(status, reason)
        self.check.setText(texts.DRIVE_CHECK.format(drive=disk.name))
        self.result.setText(texts.DRIVE_USED.format(used=logic.format_bytes(disk.total - disk.free, base),
                                                    total=logic.format_bytes(disk.total, base)))
        self.range.setText(texts.DRIVE_HEALTHY.format(limit=logic.WARNING_FULL))
        self.reason.setText(reason)
        self.reason.setVisible(bool(reason))
        self.strip.set_value(percent, status, texts.DRIVE_VALUE.format(percent=percent))
        self.setAccessibleName(f'{status_word(status)}. {self.check.text()}: {self.result.text()}. {reason}'.strip())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        wide = event.size().width() >= self.NARROW
        if wide != self.wide:
            self._arrange(wide)

    def _arrange(self, wide: bool) -> None:
        grid = self.grid
        cells = (*self.heads.values(), self.top_rule, self.bottom_rule, self.badge, self.check, self.result,
                 self.range, self.reason, self.strip)
        for widget in cells:
            grid.removeWidget(widget)
        top = Qt.AlignmentFlag.AlignTop
        left_top = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        keys = REPORT_COLUMNS if wide else REPORT_COLUMNS[:3]
        for column, key in enumerate(keys):
            grid.addWidget(self.heads[key], 0, column)
        span = len(keys)
        grid.addWidget(self.top_rule, 1, 0, 1, span)
        grid.addWidget(self.badge, 2, 0, left_top)
        grid.addWidget(self.check, 2, 1, top)
        grid.addWidget(self.result, 2, 2, top)
        if wide:
            grid.addWidget(self.range, 2, 3, top)
            grid.addWidget(self.strip, 2, 4, 2, 1, left_top)
            grid.addWidget(self.reason, 3, 1, 1, 3)
            grid.addWidget(self.bottom_rule, 4, 0, 1, span)
        else:
            grid.addWidget(self.reason, 3, 1, 1, 2)
            grid.addWidget(self.strip, 4, 1, 1, 2, left_top)
            grid.addWidget(self.bottom_rule, 5, 0, 1, span)
        for widget in (self.heads['range'], self.heads['where'], self.range):
            widget.setVisible(wide)
        for column, stretch in enumerate((0, 3, 3, 2, 0) if wide else (0, 1, 1, 0, 0)):
            grid.setColumnStretch(column, stretch)
        self.wide = wide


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
        self.error = ''                              # why the last scan failed ('' when it did not)
        self._disk_at_start = None
        self._rows: list[logic.Row] = []
        self._loaded = False
        self._base = getattr(ctx.platform, 'size_base', 1024)
        self._manager = texts.MANAGERS.get(getattr(ctx.platform, 'name', ''), texts.MANAGERS['other'])

        outer = scrolling_page(self)

        # ----- the place to scan -----
        controls = QHBoxLayout()
        controls.setSpacing(theme.SPACE[2])
        self.pick_label = label(texts.PICK_LABEL, 'dim')
        controls.addWidget(self.pick_label)
        self.picker = QComboBox()
        self.picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.picker.setMinimumContentsLength(8)
        self.picker.setMaximumWidth(PICKER_WIDTH)
        self.picker.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.picker.setAccessibleName(texts.PICK_LABEL)
        self.picker.currentIndexChanged.connect(self._place_changed)
        self.choose_button = button(texts.CHOOSE_FOLDER, on_click=self.choose_folder)
        self.scan_button = button(texts.SCAN, 'primary', icon='folder-tree', on_click=self.start)
        controls.addWidget(self.picker, 1)
        controls.addWidget(self.choose_button)
        controls.addStretch(0)
        controls.addWidget(self.scan_button)
        outer.addLayout(controls)

        # ----- loading: title, thin bar, how far, Cancel (no spinner) -----
        self.loading = QWidget()
        col = QVBoxLayout(self.loading)
        col.setContentsMargins(0, theme.SPACE[3], 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.SCANNING, 'title'))
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setTextVisible(False)
        self.progress.setMaximumWidth(PROGRESS_WIDTH)
        self.progress.setAccessibleName(texts.SCANNING)
        col.addWidget(self.progress)
        self.message = tabular(label('', 'small'))
        col.addWidget(self.message)
        self.cancel_button = button(texts.CANCEL, on_click=self.cancel)
        col.addWidget(self.cancel_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.loading.hide()
        outer.addWidget(self.loading)

        # ----- a muted line (the scan was cancelled) -----
        self.notice = label('', 'dim', wrap=True)
        self.notice.hide()
        outer.addWidget(self.notice)

        # ----- empty: nothing scanned yet -----
        self.empty_block = QWidget()
        col = QVBoxLayout(self.empty_block)
        col.setContentsMargins(0, theme.SPACE[3], 0, 0)
        col.setSpacing(theme.SPACE[2])
        self.empty_title = label(texts.EMPTY_TITLE, 'title')
        col.addWidget(self.empty_title)
        col.addWidget(label(texts.EMPTY_TEXT, wrap=True))
        col.addSpacing(theme.SPACE[1])
        self.empty_scan = button(texts.SCAN, 'primary', icon='folder-tree', on_click=self.start)
        col.addWidget(self.empty_scan, 0, Qt.AlignmentFlag.AlignLeft)
        outer.addWidget(self.empty_block)

        # ----- the result (or the error) -----
        self.result = QWidget()
        col = QVBoxLayout(self.result)
        col.setContentsMargins(0, theme.SPACE[3], 0, 0)
        col.setSpacing(theme.SPACE[4])
        self.header = VerdictHeader()
        col.addWidget(self.header)
        self.body = QWidget()
        inner = QVBoxLayout(self.body)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(theme.SPACE[3])
        self.report = DriveReport()
        self.report.hide()
        inner.addWidget(self.report)

        self.places = QHBoxLayout()                     # Up, where, Open, Show in (a narrow page: two lines)
        self.places.setSpacing(theme.SPACE[2])
        self.places_below = QHBoxLayout()
        self.places_below.setSpacing(theme.SPACE[2])
        self.up_button = button(texts.UP, on_click=self.go_up)
        self.path = PathLabel()
        self.open_button = button(texts.OPEN, on_click=self.open_selected)
        self.reveal_button = button(texts.SHOW_IN.format(manager=self._manager), on_click=self.reveal_selected)
        self.places.addWidget(self.up_button)
        self.places.addSpacing(theme.SPACE[1])
        self.places.addWidget(label(texts.PLACE, 'dim'))
        self.places.addWidget(self.path, 1)
        self.places.addWidget(self.open_button)
        self.places.addWidget(self.reveal_button)
        self.places_below.addStretch(1)
        inner.addLayout(self.places)
        inner.addLayout(self.places_below)
        self.compact: bool | None = None
        for widget in (self.up_button, self.open_button, self.reveal_button):
            widget.setEnabled(False)
        self.problem = label(role='error', wrap=True, selectable=True)
        self.problem.hide()
        inner.addWidget(self.problem)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([texts.HEADERS[key] for key in COLUMNS])
        tidy_table(self.table)
        for column in RIGHT_COLUMNS:
            self.table.horizontalHeaderItem(column).setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSortingEnabled(False)             # always biggest first
        self.table.setWordWrap(False)                   # a long name is cut with '…' (whole name in the tooltip)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setMinimumHeight(TABLE_MIN_HEIGHT)
        self.table.setItemDelegateForColumn(COLUMNS.index('percent'), BarDelegate(self.table))
        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.itemActivated.connect(self._activated)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        inner.addWidget(self.table, 1)
        self.empty = label(texts.EMPTY_FOLDER, 'dim', wrap=True)
        self.empty.hide()
        inner.addWidget(self.empty)
        self.limited = LimitedNote()
        self.limited.hide()
        inner.addWidget(self.limited)
        inner.addStretch(0)                             # a short table: the note stays right under it
        col.addWidget(self.body, 1)
        col.addStretch(0)                               # the error state: the verdict stays at the top
        self.result.hide()
        outer.addWidget(self.result, 1)
        outer.addStretch(0)                             # holds the blocks at the top while there is no table
        self._arrange(False)
        self._refresh()

    # ----- a narrow window -----

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = event.size().width() < COMPACT_BELOW
        if compact != self.compact:
            self._arrange(compact)

    def _arrange(self, compact: bool) -> None:
        """A narrow page (the window near its 720 x 480 minimum) drops the picker's label (the picker keeps it as its
        accessible name), puts Open / Show in on a second line and hides the Type column (a folder still shows its item
        count), so nothing is cut off."""
        self.pick_label.setVisible(not compact)
        self.table.setColumnHidden(COLUMNS.index('type'), compact)
        for widget in (self.open_button, self.reveal_button):
            self.places.removeWidget(widget)
            self.places_below.removeWidget(widget)
        if compact:
            self.places_below.insertWidget(0, self.open_button)
            self.places_below.insertWidget(1, self.reveal_button)
        else:
            self.places.addWidget(self.open_button)
            self.places.addWidget(self.reveal_button)
        self.compact = compact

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
            self.picker.setItemData(self.picker.count() - 1, disk.name, NAME_ROLE)
        saved = self.ctx.settings.get(SETTING, '')
        if saved and os.path.isdir(saved):
            self._set_folder(saved)
        self._refresh()

    def choose_folder(self):
        start = self.ctx.settings.get(SETTING, '') or ''
        path = self._pick_folder(start)
        if path:
            self._set_folder(os.path.normpath(path))
            self.ctx.settings.set(SETTING, os.path.normpath(path))
            self._refresh()

    def _pick_folder(self, start: str) -> str:
        """The folder the owner picks in the system's dialog ('' when cancelled)."""
        return QFileDialog.getExistingDirectory(self, texts.CHOOSE_TITLE, start)

    def _set_folder(self, path: str):
        """Put one chosen folder at the end of the list (a second choice replaces it) and select it."""
        last = self.picker.count() - 1
        if last >= 0 and self.picker.itemData(last, KIND_ROLE) == 'folder':
            self.picker.removeItem(last)
        self.picker.addItem(texts.CHOSEN_FOLDER.format(path=path), path)
        index = self.picker.count() - 1
        self.picker.setItemData(index, 'folder', KIND_ROLE)
        self.picker.setCurrentIndex(index)

    def _place_changed(self, _index=None):
        """The empty page's button names what it will scan: 'Scan drive C:' or 'Scan this folder'."""
        index = self.picker.currentIndex()
        if index < 0:
            text = texts.SCAN
        elif self.picker.itemData(index, KIND_ROLE) == 'folder':
            text = texts.SCAN_FOLDER
        else:
            text = texts.SCAN_PLACE.format(place=self.picker.itemData(index, NAME_ROLE) or '')
        _set_text(self.empty_scan, text)

    # ----- which state the page is in -----

    def _refresh(self):
        """Show the one state the page is in: empty, loading (over the old result on a re-scan), result or error.
        One primary button at a time: the empty page has its own, the others use the one in the controls row."""
        scanning = self._busy()
        has_result = self.current is not None or bool(self.error)
        empty = not scanning and not has_result
        self.loading.setVisible(scanning)
        self.empty_block.setVisible(empty)
        self.result.setVisible(has_result and not (scanning and self.scan is None))
        self.body.setVisible(self.current is not None and not self.error)
        self.scan_button.setVisible(not empty)
        _set_text(self.scan_button, texts.TRY_AGAIN if self.error and not scanning else texts.SCAN)
        ready = self.picker.count() > 0 and not scanning
        self.scan_button.setEnabled(ready)
        self.empty_scan.setEnabled(ready)
        self.picker.setEnabled(not scanning)
        self.choose_button.setEnabled(not scanning)
        self._place_changed()

    # ----- scanning -----

    def _busy(self) -> bool:
        return self.job is not None and self.job.active

    def start(self):
        path = self.picker.currentData()
        if not path or self._busy():
            return
        disk = logic.disk_for(path, self.disks)
        expected = (disk.total - disk.free) if disk is not None and logic.is_drive_root(path, disk) else None
        self.error = ''
        if self.scan is None:
            self.current = None                             # nothing to keep under the loading block
        self.problem.hide()
        self.notice.hide()
        self.progress.setRange(0, 0)                        # busy until a real percentage arrives
        self.message.setText('')
        self.job = self.ctx.jobs.submit(texts.SCANNING, TOOL, lambda job: self._work(job, path, expected), start=False)
        self.job.changed.connect(self._progress)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(self._failed)
        self._disk_at_start = disk
        self.job.start()
        self._refresh()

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
            self.message.setText(job.message)

    def _finished(self, result):
        job = self.job
        if job is not None and job.state == CANCELLED:
            self.notice.setText(texts.CANCELLED_NOTE)
            self.notice.show()
        elif job is not None and job.state == DONE and result is not None:
            self.scan = result
            self.disk = self._disk_at_start
            self.show_node(result.root)
        self._refresh()

    def _failed(self, message: str):
        """The error state: what went wrong and what to do; the Scan button says "Try again"."""
        self.error = message or texts.FAILED_TITLE
        self.scan = self.current = None
        self.header.set_verdict(Status.CRITICAL, texts.FAILED_TITLE, texts.FAILED_HELP.format(detail=_sentence(message)))
        self.setAccessibleDescription(f'{texts.FAILED_TITLE} {message}'.strip())
        self._refresh()

    # ----- showing one place -----

    def show_node(self, node: logic.Node):
        """Show the folders and files directly in ``node``: verdict, the drive row (at the drive's top), table."""
        self.current = node
        self.problem.hide()
        at_drive = node is self.scan.root and logic.is_drive_root(self.scan.path, self.disk)
        status, first, second = logic.verdict_parts(node, self.disk, self._base, at_drive=at_drive)
        self.header.set_verdict(status, first, second, logic.details_for(self.scan, node, self.disk, self._base))
        fill = logic.drive_fill(self.disk) if at_drive else None
        if fill is not None:
            self.report.set_drive(self.disk, *fill, self._base)
        self.report.setVisible(fill is not None)
        note = logic.limited_note(self.scan)
        self.limited.set_text(note)
        self.limited.setVisible(bool(note))
        self.setAccessibleDescription(f'{status_word(status)}. {first} {second} {note}'.strip())
        self.path.set_path(node.path())
        self.up_button.setEnabled(node.parent is not None)
        self.reveal_button.setEnabled(True)
        self._fill(node)

    def _fill(self, node: logic.Node):
        self._rows = logic.rows_of(node)
        table = self.table
        numbers = theme.ui_font('table', tabular=True)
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
                if column in NUMBER_COLUMNS:
                    item.setFont(numbers)
                if column in RIGHT_COLUMNS:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if column == 0:
                    item.setData(ROW_ROLE, number)
                if column == 3:
                    item.setData(SHARE_ROLE, row.percent)
                table.setItem(number, column, item)
        for column in range(1, len(COLUMNS)):
            table.resizeColumnToContents(column)
        rows = table.verticalHeader().length()          # a short list: no empty table under it
        table.setMaximumHeight(max(TABLE_MIN_HEIGHT, table.horizontalHeader().sizeHint().height() + rows
                                   + 2 * table.frameWidth() + 2))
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


def _set_text(widget, text: str) -> None:
    """New words on a button made with an icon (``core.widgets.button`` puts a space before them)."""
    widget.setText(' ' + text)


def _sentence(message: str) -> str:
    """The failure detail as a sentence that ends with a full stop (the help sentence follows it)."""
    text = (message or '').strip()
    return text if not text or text.endswith(('.', '!', '?', '…')) else text + '.'
