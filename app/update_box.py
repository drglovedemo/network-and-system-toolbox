"""A single Settings row for an explicit check, then an explicit installation."""
from PySide6.QtWidgets import QApplication, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget
from PySide6.QtCore import Qt, QTimer

from core import paths
from core.install import size_text
from core.jobs import CANCELLED, DONE
from core.platform import bundle
from core.updates import releases, stage, texts
from core.widgets import button, label
from . import texts as app_texts


STUCK_MS = 15_000


class UpdateBox(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.job = self.release = None
        self.layout_spec = bundle.native()
        self.portable = False
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.status = label(role='dim', wrap=True, selectable=True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.status)
        row = QHBoxLayout()
        self.action = button(texts.CHECK, on_click=self._click)
        self.cancel_button = button(app_texts.CANCEL, on_click=self._cancel)
        self.bar = QProgressBar()
        self.bar.setProperty('role', 'progress')
        self.bar.setTextVisible(False)
        row.addWidget(self.action, 0, Qt.AlignmentFlag.AlignLeft)
        row.addWidget(self.cancel_button)
        row.addWidget(self.bar, 1)
        box.addLayout(row)
        self._idle()
        layout = self.layout_spec
        if layout is None:
            self.status.setText(texts.UNSUPPORTED)
            self.action.hide()
        elif layout.running_folder() != paths.installation(layout):
            if layout == bundle.WIN:
                self.portable = True
                self.action.setText(texts.INSTALL_HERE)
                self.status.setText(texts.PORTABLE.format(folder=paths.installation(layout)))
            else:
                self.status.setText(texts.DRAG)
                self.action.hide()
        else:
            self.status.hide()

    def _idle(self):
        self.action.setEnabled(True)
        self.bar.hide()
        self.cancel_button.hide()

    def _click(self):
        self.status.show()
        if self.ctx.jobs.active():
            self.status.setText(texts.BUSY)
            return
        self.installing = self.portable or self.release is not None
        self.action.setEnabled(False)
        self.cancel_button.show()
        self.bar.show()
        layout, release = self.layout_spec, self.release
        if self.installing:
            self._submit(lambda job: stage.handoff(job, layout, release))
        else:
            self._submit(lambda job: releases.check(job, layout))

    def _submit(self, work):
        self.job = self.ctx.jobs.submit(texts.TITLE, 'updates', work, start=False)
        self.job.changed.connect(self._progress)
        self.job.finished.connect(self._finished)
        self.job.start()

    def _cancel(self):
        self.job.cancel()

    def _exit_for_update(self):
        """The helper is waiting for this process to end. Closing the window is not enough in tray mode (it would only
        hide to the tray), so go through the tray's real quit first: it stops the watch and takes the icon away."""
        tray = getattr(self.ctx, 'tray', None)
        try:
            if tray is not None:
                tray.quit()
            QApplication.closeAllWindows()
            QApplication.quit()
        finally:
            QTimer.singleShot(STUCK_MS, self._still_running)     # never fails quietly if something keeps the app alive

    def _still_running(self):
        self.status.setText(texts.WONT_CLOSE)
        self.status.show()

    def _progress(self):
        progress = self.job.progress
        self.bar.setRange(0, 0 if progress is None else 100)
        if progress is not None:
            self.bar.setValue(round(progress))
        if self.job.message:
            self.status.setText(self.job.message)

    def _finished(self, result):
        if self.job.state != DONE:
            self.status.setText(texts.CANCELLED if self.job.state == CANCELLED else self.job.error)
        elif self.installing:
            if result is True:
                self._exit_for_update()
                return
            if self.ctx.jobs.active():
                self.status.setText(texts.BUSY)
            else:
                self.cancel_button.hide()
                self._submit(lambda job: stage.confirm(result))
                return
        elif result is None:
            self.status.setText(texts.CURRENT)
        else:
            self.release = result
            self.action.setText(texts.INSTALL)
            self.status.setText(texts.AVAILABLE.format(version=result.tag, size=size_text(result.size)))
        self._idle()
