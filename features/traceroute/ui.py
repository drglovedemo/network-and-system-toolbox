"""The Traceroute page: a site, a Trace button (with Cancel and progress), the verdict at the top and the table of
hops, which fills in while the trace runs. The trace is a background job (``ctx.jobs``), so the window never freezes
and Cancel works at any hop.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit, QProgressBar, QScrollArea, QVBoxLayout, QWidget

from core.jobs import DONE
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, button, label, line, restyle

from . import logic, texts

TOOL = 'traceroute'


class _Relay(QObject):
    """Carries each finished hop and each hop that starts from the job's thread to the page (Qt queues them onto the
    window's thread)."""
    hop = Signal(object)
    started = Signal(int)


class TraceroutePage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.relay = _Relay(self)
        self.relay.hop.connect(self._on_hop)
        self.relay.started.connect(self._on_started)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(12)

        form = QHBoxLayout()
        form.setSpacing(10)
        self.name = QLineEdit('example.com')
        self.name.setPlaceholderText(texts.NAME_PLACEHOLDER)
        self.name.setAccessibleName(texts.NAME_LABEL)
        self.name.returnPressed.connect(self.start_trace)
        self.trace_button = button(texts.TRACE, 'primary', on_click=self.start_trace)
        self.cancel_button = button(texts.CANCEL, on_click=self._cancel)
        self.cancel_button.hide()
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)                        # "busy": nobody knows how many hops there will be
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(160)
        self.progress.hide()
        self.message = label(role='dim')
        form.addWidget(label(texts.NAME_LABEL, 'dim'))
        form.addWidget(self.name, 1)
        form.addWidget(self.trace_button)
        form.addWidget(self.cancel_button)
        form.addWidget(self.progress)
        form.addWidget(self.message)
        outer.addLayout(form)

        self.intro = label(texts.INTRO, 'dim', wrap=True)
        outer.addWidget(self.intro)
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
        self.grid.setVerticalSpacing(5)
        self.grid.setColumnStretch(3, 1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self._row_widgets: list[QWidget] = []
        self._rows_shown = 0

    # ----- starting work -----

    def start_trace(self):
        if self.job is not None and self.job.active:
            return
        name = logic.clean_name(self.name.text())
        if not name:
            self.show_problem(texts.EMPTY_NAME)
            return
        self.problem.hide()
        self.intro.hide()
        self.status.hide()
        self.verdict.hide()
        self._clear_rows()
        self._busy(True, texts.WORKING)

        def work(job):
            return logic.run(name, self.ctx.platform, check=job.token.check, on_hop=self.relay.hop.emit,
                             progress=self.relay.started.emit)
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

    def _busy(self, busy: bool, message: str = ''):
        self.name.setEnabled(not busy)
        self.trace_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.progress.setVisible(busy)
        self.message.setText(message if busy else '')

    # ----- window thread -----

    def _on_started(self, number: int):
        self.message.setText(texts.HOP_WORKING.format(number=number))

    def _on_hop(self, hop):
        self._show_row(logic.row_of(hop))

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
        self._clear_rows()
        for row in result.rows:
            self._show_row(row)

    def _clear_rows(self):
        for widget in self._row_widgets:
            self.grid.removeWidget(widget)
            widget.deleteLater()
        self._row_widgets = []
        self._rows_shown = 0

    def _show_row(self, row: logic.Row):
        if self._rows_shown == 0:
            for column, text in enumerate((texts.HEADER_HOP, texts.HEADER_ADDRESS, texts.HEADER_DELAY, '')):
                header = label(text, 'dim')
                self.grid.addWidget(header, 0, column, Qt.AlignmentFlag.AlignTop)
                self._row_widgets.append(header)
        place = self._rows_shown + 1
        top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        quiet = 'dim' if row.address == texts.NO_ADDRESS else None
        number = label(str(row.number), 'dim')
        address = label(row.address, quiet, selectable=True)
        delay = label(row.delay, quiet)
        cell = QWidget()
        inside = QHBoxLayout(cell)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(10)
        if row.status != Status.GOOD:
            inside.addWidget(StatusBadge(row.status, row.note))
        inside.addWidget(label(row.note, 'dim', wrap=True), 1)
        self.grid.addWidget(number, place, 0, top)
        self.grid.addWidget(address, place, 1, top)
        self.grid.addWidget(delay, place, 2, top)
        self.grid.addWidget(cell, place, 3)
        self._row_widgets += [number, address, delay, cell]
        self.grid.setRowStretch(place + 1, 1)
        self.grid.setRowStretch(place, 0)
        self._rows_shown += 1
