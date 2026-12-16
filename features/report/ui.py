"""The Health report page: what the file contains, the "Hide IP addresses and device names" switch (on by default) and
one primary button, Export health report. Writing runs as a background job (``ctx.jobs``) with progress and Cancel, so the
window never freezes. When it is done the page says where the file is, offers Open the report and Show in folder, and
lists the sections with their status. Nothing is sent anywhere.

States: idle (intro + switch + button), running (title + thin bar + the part being read), done (verdict, file name,
buttons, section table), error (what went wrong + Try again).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.jobs import CANCELLED, DONE
from core.verdict import Status
from core.widgets import PageState, ReportTable, VerdictHeader, button, label, scrolling_page, split_verdict

from . import logic, texts

TOOL = 'report'


class Check(QCheckBox):
    """A checkbox drawn from the tokens (the app has no other): an 18 px box with the control outline, filled with the
    accent and a tick when on; the words beside it in ink. Colours are read while painting, so a light/dark switch
    needs nothing. Keyboard focus (Tab) = the 2 px ring outside the box, like the buttons."""
    BOX, GAP = 18, theme.SPACE[2]

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        width = QFontMetrics(self.font()).horizontalAdvance(self.text())
        return QSize(self.BOX + self.GAP + width + 4, theme.SIZE['control'])

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, _event):
        c = theme.COLOURS
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(1, (self.height() - self.BOX) / 2, self.BOX - 2, self.BOX - 2)
        enabled = self.isEnabled()
        edge = c['outline_hover'] if self.underMouse() and enabled else c['outline']
        if self.isChecked():
            fill = QColor(c['accent'] if enabled else c['ink_faint'])
            painter.setPen(QPen(fill, 1.5))
            painter.setBrush(fill)
        else:
            painter.setPen(QPen(QColor(edge if enabled else c['rule_strong']), 1.5))
            painter.setBrush(QColor(c['sheet']))
        painter.drawRoundedRect(box, 4, 4)
        if self.isChecked():
            tick = QPainterPath()
            tick.moveTo(box.left() + box.width() * 0.25, box.top() + box.height() * 0.53)
            tick.lineTo(box.left() + box.width() * 0.43, box.top() + box.height() * 0.70)
            tick.lineTo(box.left() + box.width() * 0.76, box.top() + box.height() * 0.32)
            painter.setPen(QPen(QColor(c['on_accent']), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                                Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(tick)
        if self.hasFocus() and self.focusPolicy() == Qt.FocusPolicy.TabFocus:
            ring = theme.FOCUS_RING
            painter.setPen(QPen(QColor(c[ring['colour']]), ring['width']))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            out = ring['gap'] + ring['width'] / 2
            painter.drawRoundedRect(box.adjusted(-out, -out, out, out), ring['radius'], ring['radius'])
        painter.setPen(QColor(c['ink'] if enabled else c['ink_faint']))
        painter.setFont(self.font())
        painter.drawText(QRectF(self.BOX + self.GAP, 0, self.width() - self.BOX - self.GAP, self.height()),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        painter.end()


class ReportPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.path = None                        # the file written last
        self.report: logic.Report | None = None
        self.rows: dict = {}

        outer = scrolling_page(self)
        self.title = label(texts.TITLE, 'title')
        outer.addWidget(self.title)
        self.header = VerdictHeader()                       # after an export: the verdict of the whole report
        self.header.hide()
        outer.addWidget(self.header)
        self.state = PageState()
        outer.addWidget(self.state)

        self.intro = label(texts.INTRO, wrap=True)
        outer.addWidget(self.intro)
        self.hide_box = Check(texts.HIDE)
        self.hide_box.setChecked(True)                       # safe by default
        self.hide_box.setAccessibleName(texts.HIDE)
        self.hide_box.toggled.connect(self._hide_hint)
        outer.addWidget(self.hide_box)
        self.hint = label('', 'small', wrap=True)
        outer.addWidget(self.hint)
        self._hide_hint(True)
        # The button sits under the switch it depends on (not top right as on the other tools): the long Spanish
        # button text would otherwise squeeze the verdict beside it, and the choice comes before the action.
        buttons = QHBoxLayout()
        buttons.setSpacing(theme.SPACE[2])
        self.export_button = button(texts.EXPORT, 'primary', on_click=self.export, icon='copy')
        self.cancel_button = button(texts.CANCEL, on_click=self.cancel)
        self.cancel_button.hide()
        buttons.addWidget(self.export_button)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch(1)
        outer.addLayout(buttons)
        self.message = label('', 'small', wrap=True)          # canceled / could not open: shown whatever else is
        self.message.hide()
        outer.addWidget(self.message)

        # ----- after an export -----
        self.done = QWidget()
        done = QVBoxLayout(self.done)
        done.setContentsMargins(0, theme.SPACE[3], 0, 0)
        done.setSpacing(theme.SPACE[2])
        self.saved = label('', 'cell', wrap=True, selectable=True)
        done.addWidget(self.saved)
        row = QHBoxLayout()
        row.setSpacing(theme.SPACE[2])
        self.open_button = button(texts.OPEN_REPORT, on_click=self.open_report)
        self.folder_button = button(texts.SHOW_IN_FOLDER, on_click=self.show_in_folder)
        row.addWidget(self.open_button)
        row.addWidget(self.folder_button)
        row.addStretch(1)
        done.addLayout(row)
        heading = label(texts.IN_THE_FILE, 'section')
        done.addSpacing(theme.SPACE[2])
        done.addWidget(heading)
        self.table = ReportTable(texts.SECTION_HEADERS.values())
        done.addWidget(self.table)
        self.done.hide()
        outer.addWidget(self.done)
        outer.addStretch(1)

    def _hide_hint(self, hidden: bool):
        self.hint.setText(texts.HIDE_ON if hidden else texts.HIDE_OFF)

    # ----- exporting -----

    def export(self):
        if self.job is not None and self.job.active:
            return
        self.message.hide()
        self.export_button.setEnabled(False)
        self.hide_box.setEnabled(False)
        self.cancel_button.show()
        self.header.hide()
        self.done.hide()
        self.intro.hide()
        self.state.loading(texts.WORKING, '', None)
        system, settings = self.ctx.platform, self.ctx.settings
        hide = self.hide_box.isChecked()

        def work(job):
            from core.history import History
            report = logic.gather(system, History(), settings, hide, job=job)
            job.token.check()
            job.report(98.0, texts.WORKING)
            return report, logic.export(report, system)

        job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        job.changed.connect(self._progress)
        job.finished.connect(self._finished)
        self.job = job
        job.start()

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    def stop(self):
        """Called by the window when it closes."""
        self.cancel()

    def _progress(self):
        job = self.job
        if job is not None and job.active:
            self.state.loading(texts.WORKING, job.message if job.message != texts.WORKING else '', job.progress)

    def _finished(self, outcome):
        job = self.job
        self.cancel_button.hide()
        self.export_button.setEnabled(True)
        self.hide_box.setEnabled(True)
        self.state.clear()
        self.intro.show()
        if job.state == DONE and outcome is not None:
            self.show_done(*outcome)
        elif job.state == CANCELLED:
            self._show_last()
            self.message.setText(texts.CANCELLED_NOTE)
            self.message.show()
            self.done.setVisible(self.report is not None)
        else:
            self.state.error(texts.ERROR_TITLE, texts.ERROR_WHAT.format(detail=job.error))      # Export is the retry

    def _show_last(self):
        if self.report is not None:
            self.show_done(self.report, self.path)

    # ----- the result -----

    def show_done(self, report: logic.Report, path):
        self.report, self.path = report, path
        headline, rest = split_verdict(report.verdict.text)
        self.header.set_verdict(report.verdict.status, headline, rest or report.summary,
                                texts.HIDDEN_SHOWN_ON if report.hide else texts.HIDDEN_SHOWN_OFF)
        self.header.show()
        self.saved.setText(texts.SAVED.format(name=path.name))
        self.table.clear()
        self.rows = {}
        for section in report.sections:
            status = section.status if section.measured else Status.LIMITED
            self.rows[section.key] = self.table.add_row(status, section.title, section.headline or texts.NOT_MEASURED,
                                                        '', (), None, '' if section.measured else texts.NOT_MEASURED)
        self.done.show()
        self.setAccessibleDescription(self.header.accessibleName())

    def open_report(self):
        if self.path is None:
            return
        if self.ctx.platform.open_file(self.path) is not None:
            self.message.setText(texts.OPEN_FAILED)
            self.message.show()

    def show_in_folder(self):
        if self.path is None:
            return
        if self.ctx.platform.reveal(self.path) is not None:
            self.message.setText(texts.OPEN_FAILED)
            self.message.show()
