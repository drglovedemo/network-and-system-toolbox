"""The Public IP page: what the check will contact (always shown), a Check button (with Cancel), the verdict and three
rows: the public IP, whether a VPN looks on, and where the DNS questions go. The check is a background job
(``ctx.jobs``) that runs only when the button is clicked; nothing is saved.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QScrollArea, QVBoxLayout, QWidget

from core.jobs import DONE
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, button, label, line, restyle

from . import logic, texts

TOOL = 'public_ip'


class PublicIpPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(12)

        self.intro = label(texts.INTRO, 'dim', wrap=True)
        outer.addWidget(self.intro)
        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.check_button = button(texts.CHECK, 'primary', on_click=self.start_check)
        self.cancel_button = button(texts.CANCEL, on_click=self._cancel)
        self.cancel_button.hide()
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)                        # "busy": the length of the wait is not known
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(160)
        self.progress.hide()
        self.message = label(role='dim')
        controls.addWidget(self.check_button)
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
        self.status.hide()
        self.verdict.hide()
        outer.addWidget(line())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        self.grid = QGridLayout(body)
        self.grid.setContentsMargins(0, 4, 0, 0)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(8)
        self.grid.setColumnStretch(2, 1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self._row_widgets: list[QWidget] = []

    # ----- starting work -----

    def start_check(self):
        if self.job is not None and self.job.active:
            return
        self.problem.hide()
        self._busy(True)

        def work(job):
            return logic.run(self.ctx.platform, check=job.token.check)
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
        self.check_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.progress.setVisible(busy)
        self.message.setText(texts.WORKING if busy else '')

    # ----- window thread -----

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
        self.status.setText(status_label(result.verdict.status))
        restyle(self.status, 'verdict', result.verdict.status.value)
        self.status.show()
        self.verdict.setText(result.verdict.text)
        self.verdict.show()
        self.setAccessibleDescription(f'{status_label(result.verdict.status)}. {result.verdict.text}')
        for widget in self._row_widgets:
            self.grid.removeWidget(widget)
            widget.deleteLater()
        self._row_widgets = []
        top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        for number, row in enumerate(result.rows):
            name = label(row.name)
            value = label(row.value, selectable=True)
            detail = label(row.detail, 'dim', wrap=True, selectable=True)
            badge = StatusBadge(row.verdict.status, '' if row.verdict.status == Status.GOOD else row.verdict.text)
            reason = label(row.verdict.text, 'dim', wrap=True)
            reason.setVisible(row.verdict.status != Status.GOOD)
            first = 2 * number
            self.grid.addWidget(name, first, 0, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(value, first, 1, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(detail, first, 2, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(badge, first, 3, top)
            self.grid.addWidget(reason, first + 1, 0, 1, 4)
            self._row_widgets += [name, value, detail, badge, reason]
        self.grid.setRowStretch(2 * len(result.rows), 1)
