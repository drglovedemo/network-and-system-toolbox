"""The Disk health page: Check again (+ Cancel and a busy bar), the verdict for all drives at the top left, then one
block per drive: its name, kind and badge, what it means in one sentence, and the numbers dim below. The check runs as
a background job (``ctx.jobs``) when the page is first shown and on Check again; each check is saved in the history.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QScrollArea, QVBoxLayout, QWidget

from core.jobs import DONE
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, button, label, line, restyle

from . import logic, texts

TOOL = 'disk_health'


class DiskHealthPage(QWidget):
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
        self.check_button = button(texts.CHECK, 'primary', on_click=self.check)
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)                        # "busy": how long the drives take is not known
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(160)
        self.progress.hide()
        self.message = label(role='dim')
        controls.addWidget(self.check_button)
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

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        self.grid = QGridLayout(body)
        self.grid.setContentsMargins(0, 4, 0, 0)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(1, 1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self._row_widgets: list[QWidget] = []
        self._stretch_row = 0

    # ----- reading -----

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded:                    # nothing slow before the window is up: the first check starts here
            self._loaded = True
            self.check()

    def check(self):
        if self.job is not None and self.job.active:
            return
        self.problem.hide()
        self._busy(True)
        system, settings = self.ctx.platform, self.ctx.settings

        def work(job):
            days = float(settings.get('history_days', 365)) if settings is not None else 365.0
            return logic.read(system, keep_days=days, cancel=job.token)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(lambda message: self.show_problem(texts.FAILED.format(detail=message)))
        self.job.start()

    def stop(self):
        """Called by the window when it closes."""
        if self.job is not None:
            self.job.cancel()

    def _busy(self, busy: bool):
        self.check_button.setEnabled(not busy)
        self.progress.setVisible(busy)
        self.message.setText(texts.WORKING if busy else '')

    # ----- window thread -----

    def _finished(self, snapshot):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and snapshot is not None:
            self.show_snapshot(snapshot)

    def show_problem(self, message: str):
        self._busy(False)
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
        note = ' '.join(p for p in (snapshot.checked, snapshot.not_saved) if p)
        self.note.setText(note)
        self.note.setVisible(bool(note))
        self.setAccessibleDescription(f'{status_label(snapshot.verdict.status)}. {snapshot.verdict.text}')
        for widget in self._row_widgets:
            self.grid.removeWidget(widget)
            widget.deleteLater()
        self._row_widgets = []
        top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        row = 0
        for drive in snapshot.drives:
            name = label(drive.name, selectable=True)
            kind = label(drive.description, 'dim', selectable=True)
            badge = StatusBadge(drive.verdict.status, '' if drive.verdict.status == Status.GOOD else drive.verdict.text)
            self.grid.addWidget(name, row, 0, top)
            self.grid.addWidget(kind, row, 1, top)
            self.grid.addWidget(badge, row, 2, top)
            added = [name, kind, badge]
            sentences = [f.text for f in drive.findings] or [drive.verdict.text]
            for text in sentences:
                row += 1
                finding = label(text, wrap=True, selectable=True)
                self.grid.addWidget(finding, row, 0, 1, 3)
                added.append(finding)
            for extra in (drive.numbers, drive.saved):
                if extra:
                    row += 1
                    dim = label(extra, 'dim', wrap=True, selectable=True)
                    self.grid.addWidget(dim, row, 0, 1, 3)
                    added.append(dim)
            row += 1
            gap = line()
            self.grid.addWidget(gap, row, 0, 1, 3)
            added.append(gap)
            row += 1
            self._row_widgets += added
        self.grid.setRowStretch(self._stretch_row, 0)
        self.grid.setRowStretch(row, 1)                     # the blocks stay at the top
        self._stretch_row = row
