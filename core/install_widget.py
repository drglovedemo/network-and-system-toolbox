"""The Install control for a helper program: one button that says what it will download and how big it is, then a
progress bar with Cancel while it runs, then a plain result. Used by the setup window, Settings and the Speed test
page. The download only starts when the owner clicks, and runs as a background job (``core.install``)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from . import install, texts
from .jobs import CANCELLED, DONE
from .programs import ProgramState
from .verdict import Status
from .widgets import StatusBadge, button, label, restyle


class InstallBox(QWidget):
    installed = Signal(object)          # the installed file's path

    def __init__(self, ctx, state: ProgramState, parent=None):
        super().__init__(parent)
        self.ctx, self.state, self.job = ctx, state, None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.size = install.size_text(state.download.size) if state.download else ''
        self.install = button(texts.INSTALL_BUTTON.format(size=self.size), 'primary', on_click=self.start)
        self.cancel = button(texts.CANCEL_INSTALL, on_click=self.stop)
        self.cancel.hide()
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(220)
        self.progress.hide()
        row.addWidget(self.install)
        row.addWidget(self.cancel)
        row.addWidget(self.progress)
        row.addStretch(1)
        layout.addLayout(row)
        self.message = label(wrap=True)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.message.hide()
        layout.addWidget(self.message)

    @property
    def running(self) -> bool:
        return self.job is not None and self.job.active

    def start(self):
        if self.running:
            return
        program, system_name = self.state.program, self.state.system_name
        self.install.setEnabled(False)
        self.cancel.show()
        self.progress.setRange(0, 0)
        self.progress.show()
        self._say(texts.INSTALL_DOWNLOADING.format(program=program.id, size=self.size), 'dim')
        job = self.ctx.jobs.submit(texts.INSTALL_JOB.format(program=program.id), 'install',
                                   lambda job: install.install(program, system_name, job), start=False)
        job.changed.connect(self._changed)
        job.finished.connect(self._finished)
        self.job = job
        job.start()

    def stop(self):
        if self.running:
            self.job.cancel()

    def _changed(self):
        job = self.job
        if job is None:
            return
        if job.progress is None:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(round(job.progress))
        if job.message and job.active:
            self._say(job.message, 'dim')

    def _finished(self, path):
        job = self.job
        self.progress.hide()
        self.cancel.hide()
        if job.state == DONE and path is not None:
            self.install.hide()
            self._say(texts.INSTALL_DONE.format(program=self.state.program.id), 'dim')
            self.installed.emit(path)
            return
        self.install.setEnabled(True)
        if job.state == CANCELLED:
            self._say(texts.INSTALL_CANCELLED, 'dim')
        else:
            reason = job.error or texts.JOB_FAILED
            self._say(texts.INSTALL_FAILED.format(program=self.state.program.id, reason=reason), 'error')

    def _say(self, text: str, role: str):
        self.message.setText(text)
        restyle(self.message, 'role', role)
        self.message.show()


def programs_grid(ctx, states, found_at: str, not_found: str, description_role: str | None = None) -> QGridLayout:
    """One block per helper program: its name, what it is for and where it comes from, a badge (found / not found)
    and, for a missing program the app can install, the Install control. Installing updates the block at once.
    ``found_at`` has a ``{path}`` field."""
    grid = QGridLayout()
    grid.setHorizontalSpacing(16)
    grid.setVerticalSpacing(4)
    for number, state in enumerate(states):
        top = 3 * number
        found = found_at.format(path=state.path) if state.found else not_found
        badge = StatusBadge(Status.GOOD if state.found else Status.LIMITED, found)
        where = label(found, 'dim', wrap=True, selectable=True)
        grid.addWidget(label(state.program.id), top, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(label(f'{state.purpose} {state.where_from}', description_role, wrap=True), top, 1)
        grid.addWidget(badge, top, 2, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(where, top + 1, 1)
        if state.installable_here:
            box = InstallBox(ctx, state)

            def done(path, badge=badge, where=where, box=box):
                text = found_at.format(path=path)
                badge.set_status(Status.GOOD, text)
                where.setText(text)

            box.installed.connect(done)
            grid.addWidget(box, top + 2, 1)
    grid.setColumnStretch(1, 1)
    return grid
