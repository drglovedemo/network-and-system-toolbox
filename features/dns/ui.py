"""The DNS page: a name, which DNS server to ask, and two buttons: Look up (addresses and the time it took) and
Compare DNS servers (your computer's own and a few public ones). Slow work runs as a background job
(``ctx.jobs``), so the window never freezes; Cancel stops a comparison.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget

from core.jobs import DONE
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, button, label, line, restyle

from . import logic, texts

TOOL = 'dns'


class DnsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.servers = logic.servers_for(ctx.platform)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(12)

        form = QHBoxLayout()
        form.setSpacing(10)
        self.name = QLineEdit('example.com')
        self.name.setPlaceholderText(texts.NAME_PLACEHOLDER)
        self.name.setAccessibleName(texts.NAME_LABEL)
        self.name.returnPressed.connect(self.look_up)
        self.server = QComboBox()
        self.server.setAccessibleName(texts.SERVER_LABEL)
        for server in self.servers:
            self.server.addItem(logic.server_name(server), server)
        self.look_up_button = button(texts.LOOK_UP, 'primary', on_click=self.look_up)
        self.compare_button = button(texts.COMPARE, on_click=self.compare)
        self.cancel_button = button(texts.CANCEL, on_click=self._cancel)
        self.cancel_button.hide()
        form.addWidget(label(texts.NAME_LABEL, 'dim'))
        form.addWidget(self.name, 1)
        form.addWidget(label(texts.SERVER_LABEL, 'dim'))
        form.addWidget(self.server)
        form.addWidget(self.look_up_button)
        form.addWidget(self.compare_button)
        form.addWidget(self.cancel_button)
        outer.addLayout(form)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.status = label(status_label(Status.GOOD), 'verdict')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.verdict = label(role='verdict', wrap=True)
        head.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(self.verdict, 1)
        outer.addLayout(head)
        self.problem = label(role='error', wrap=True)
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
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(2, 1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self._row_widgets: list[QWidget] = []

    # ----- starting work -----

    def _typed_name(self) -> str | None:
        text = self.name.text()
        name = logic.clean_name(text)
        if not name:
            self.show_problem(texts.EMPTY_NAME)
            return None
        return name

    def _busy(self, busy: bool):
        for widget in (self.look_up_button, self.compare_button, self.name, self.server):
            widget.setEnabled(not busy)
        self.cancel_button.setVisible(busy)

    def look_up(self):
        name = self._typed_name()
        if name is None or (self.job is not None and self.job.active):
            return
        server = self.server.currentData()
        self._start(lambda job: logic.lookup(name, server))

    def compare(self):
        name = self._typed_name()
        if name is None or (self.job is not None and self.job.active):
            return

        def work(job):
            return logic.compare(name, self.servers, check=job.token.check,
                                 progress=lambda done, total: job.report(100.0 * done / total, texts.WORKING))
        self._start(work)

    def _start(self, work):
        self.problem.hide()
        self._busy(True)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(lambda message: self.show_problem(texts.FAILED.format(detail=message)))
        self.job.start()

    def _cancel(self):
        if self.job is not None:
            self.job.cancel()

    # ----- window thread -----

    def _finished(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.show_result(result)

    def stop(self):
        """Called by the window when it closes."""
        self._cancel()

    def show_problem(self, message: str):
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
        for number, row in enumerate(result.rows):
            name = label(row.name, wrap=True)
            value = label(row.value, role='dim')
            answers = label(row.answers, wrap=True, selectable=True)
            badge = StatusBadge(row.verdict.status, '' if row.verdict.status == Status.GOOD else row.verdict.text)
            reason = label(row.verdict.text, 'dim', wrap=True)
            reason.setVisible(row.verdict.status != Status.GOOD)
            first = 2 * number
            self.grid.addWidget(name, first, 0, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(value, first, 1, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(answers, first, 2, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(badge, first, 3, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            self.grid.addWidget(reason, first + 1, 0, 1, 4)
            self._row_widgets += [name, value, answers, badge, reason]
        self.grid.setRowStretch(2 * len(result.rows), 1)
