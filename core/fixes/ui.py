"""The safe fixes on screen (M11): the confirmation dialog, the fixes panel with Recent fixes and Undo, and a single
fix button (the wizard). Every fix opens ``FixDialog``:

    reading (a job) → preview: what it does, Network / Now / After, undo and admin notes, [Cancel] [Confirm] →
    working (a job; the step in words) → the outcome with Close.

Cancel is the default button (Enter and Esc never confirm); while a fix runs the dialog can't be closed. Pressing
Confirm is the ONLY place that calls ``engine.confirm`` (a test checks this). Colours come only from the style sheet and
the shared widgets (DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QDialog, QGridLayout, QHBoxLayout, QLineEdit, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from .. import theme
from ..jobs import DONE as JOB_DONE
from ..platform import Unavailable
from ..verdict import Status
from ..widgets import Icon, button, label, rule, tabular
from . import engine, journal, texts, words

TOOL = 'fixes'
SHOWN = 6                       # entries in Recent fixes


class _NoEnter(QObject):
    """Enter in an address box does nothing (in a dialog it would press the default button, Cancel)."""

    def eventFilter(self, _obj, event):
        return event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)


class FixDialog(QDialog):
    """One fix from preview to outcome. ``kind``: engine.FLUSH_DNS / SET_DNS / RENEW_IP; ``entry``: a journal entry
    to undo instead. ``changed`` is emitted when the journal changed (refresh the Recent fixes list)."""
    changed = Signal()

    def __init__(self, ctx, kind: str = engine.SET_DNS, entry=None, parent=None, book=None):
        super().__init__(parent)
        self.ctx, self.kind, self.entry = ctx, kind, entry
        self.book = book or journal.Journal()
        self.backend = engine.backend_of(ctx.platform)
        self.seen: engine.Look | None = None
        self.plan: engine.Plan | None = None
        self.outcome: engine.Outcome | None = None
        self.job = None
        self.working = False
        key = 'undo' if entry is not None else kind
        self.setWindowTitle(texts.TITLE[key])
        self.setModal(True)
        self.setMinimumWidth(560)

        col = QVBoxLayout(self)
        col.setContentsMargins(theme.SPACE[5], theme.SPACE[5], theme.SPACE[5], theme.SPACE[5])
        col.setSpacing(theme.SPACE[3])
        self.heading = label(texts.TITLE[key], 'title', wrap=True)
        col.addWidget(self.heading)
        self.explain = label(texts.WHAT.get(kind, ''), wrap=True)
        col.addWidget(self.explain)

        # choosing a DNS server (Switch DNS only)
        self.chooser = QWidget()
        pick = QVBoxLayout(self.chooser)
        pick.setContentsMargins(0, 0, 0, 0)
        pick.setSpacing(theme.SPACE[2])
        pick.addWidget(label(texts.CHOOSE, 'head'))
        grid = QGridLayout()
        grid.setSpacing(theme.SPACE[2])
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.choices: dict[str, QPushButton] = {}
        for number, choice in enumerate(engine.CHOICES):
            option = button(f'{texts.CHOICE[choice]}\n{texts.CHOICE_NOTE[choice]}')
            option.setProperty('choice', True)
            option.setCheckable(True)
            option.setAutoDefault(False)
            option.setAccessibleName(f'{texts.CHOICE[choice]}. {texts.CHOICE_NOTE[choice]}')
            self.group.addButton(option)
            self.choices[choice] = option
            grid.addWidget(option, number // 2, number % 2)
        self.group.buttonToggled.connect(lambda *_: self._choose())
        pick.addLayout(grid)
        self.custom = QWidget()
        typed = QGridLayout(self.custom)
        typed.setContentsMargins(0, theme.SPACE[1], 0, 0)
        typed.setHorizontalSpacing(theme.SPACE[3])
        typed.setVerticalSpacing(theme.SPACE[1])
        self.primary, self.secondary = QLineEdit(), QLineEdit()
        self._no_enter = _NoEnter(self)
        for column, (box, text) in enumerate(((self.primary, texts.PRIMARY), (self.secondary, texts.SECONDARY))):
            box.setAccessibleName(text)
            box.setPlaceholderText('9.9.9.9' if column == 0 else '149.112.112.112')
            box.setMaxLength(45)
            tabular(box, mono=True)
            box.textChanged.connect(self._choose)
            box.installEventFilter(self._no_enter)
            typed.addWidget(label(text, 'dim'), 0, column)
            typed.addWidget(box, 1, column)
        self.problem = label('', 'error', wrap=True)
        self.problem.hide()
        typed.addWidget(self.problem, 2, 0, 1, 2)
        pick.addWidget(self.custom)
        self.custom.hide()
        self.chooser.hide()
        col.addWidget(self.chooser)

        # the preview: network, now, after
        self.preview = QWidget()
        self.rows = QGridLayout(self.preview)
        self.rows.setContentsMargins(0, theme.SPACE[1], 0, 0)
        self.rows.setHorizontalSpacing(theme.SPACE[4])
        self.rows.setVerticalSpacing(theme.SPACE[2])
        self.rows.setColumnStretch(1, 1)
        self.preview.hide()
        col.addWidget(self.preview)
        self.notes = QWidget()
        self.note_lines = QVBoxLayout(self.notes)
        self.note_lines.setContentsMargins(0, 0, 0, 0)
        self.note_lines.setSpacing(theme.SPACE[2])
        self.notes.hide()
        col.addWidget(self.notes)

        # working, and the outcome
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.step = label(texts.READING, 'small', wrap=True)
        col.addWidget(self.progress)
        col.addWidget(self.step)
        self.outcome_box = QWidget()
        line = QHBoxLayout(self.outcome_box)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(theme.SPACE[3])
        self.result_icon = Icon(theme.STATUS['good']['icon'], 'status.good', theme.SIZE['icon_verdict'])
        line.addWidget(self.result_icon, 0, Qt.AlignmentFlag.AlignTop)
        words_col = QVBoxLayout()
        words_col.setSpacing(theme.SPACE[1])
        self.result_head = label('', 'section', wrap=True)
        self.result_detail = label('', wrap=True, selectable=True)
        words_col.addWidget(self.result_head)
        words_col.addWidget(self.result_detail)
        line.addLayout(words_col, 1)
        self.outcome_box.hide()
        col.addWidget(self.outcome_box)
        col.addStretch(1)

        # the buttons: Cancel is the default; Confirm never is
        buttons = QHBoxLayout()
        buttons.setSpacing(theme.SPACE[2])
        buttons.addStretch(1)
        self.cancel_button = button(texts.CANCEL, on_click=self.reject)
        self.confirm_button = button(texts.CONFIRM[key], 'primary', on_click=self._confirmed)
        self.close_button = button(texts.CLOSE, on_click=self.accept)
        self.confirm_button.setAutoDefault(False)
        self.confirm_button.setEnabled(False)
        self.close_button.hide()
        for widget in (self.cancel_button, self.confirm_button, self.close_button):
            buttons.addWidget(widget)
        col.addLayout(buttons)
        self.cancel_button.setDefault(True)
        self.cancel_button.setFocus()

        self._read()

    # ----- reading the current state (a job) -----

    def _read(self):
        backend, kind, entry, book = self.backend, self.kind, self.entry, self.book

        def work(_job):
            if entry is not None:
                return engine.plan_undo(backend, entry, book)
            return engine.look(backend, kind)
        self._run(work, self._seen)

    def _run(self, work, done):
        job = self.ctx.jobs.submit(texts.JOB, TOOL, work, start=False)
        job.finished.connect(lambda result, job=job: done(result if job.state == JOB_DONE else job))
        job.changed.connect(lambda job=job: self._progress(job))
        self.job = job
        job.start()

    def _progress(self, job):
        if self.working and job.message:
            self.step.setText(job.message)

    def _seen(self, result):
        self.progress.hide()
        self.step.hide()
        if isinstance(result, Unavailable):
            if result.reason == engine.NOTHING_TO_UNDO:
                self.changed.emit()                         # the journal now says "undone"
            self._show_outcome(*words.unavailable(result))
            return
        if not isinstance(result, (engine.Look, engine.Plan)):  # the reading job itself failed
            self._show_outcome(Status.CRITICAL, texts.RESULT_HEAD['failed'], getattr(result, 'error', ''))
            return
        if isinstance(result, engine.Plan):                 # an undo: nothing to choose
            self.plan = result
            self.explain.setText(words.what(result))
            self._show_plan()
            return
        self.seen = result
        if result.kind == engine.SET_DNS:
            self.chooser.show()
            current = result.current
            first = next((c for c in engine.RESOLVERS if engine.plan_dns(result, c).after != current), 'cloudflare')
            self.choices[first].setChecked(True)            # → _choose
        else:
            self.plan = engine.plan_of(result)
            self._show_plan()

    # ----- choosing (Switch DNS) -----

    def chosen(self) -> str:
        return next((c for c, option in self.choices.items() if option.isChecked()), '')

    def _choose(self):
        if self.seen is None or self.working or self.outcome is not None:
            return
        choice = self.chosen()
        self.custom.setVisible(choice == engine.CUSTOM)
        self.problem.hide()
        try:
            self.plan = engine.plan_dns(self.seen, choice, self.primary.text(), self.secondary.text())
        except engine.BadAddress as error:
            self.plan = None
            if error.reason != 'empty' or error.which == 'secondary':
                self.problem.setText(texts.BAD_ADDRESS[error.reason].format(text=error.text))
                self.problem.show()
        except KeyError:
            self.plan = None
        self._show_plan()

    # ----- the preview -----

    def _clear(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()

    def _show_plan(self):
        self._clear(self.rows)
        self._clear(self.note_lines)
        plan = self.plan
        if plan is None:
            self.preview.hide()
            self.notes.hide()
            self.confirm_button.setEnabled(False)
            return
        for row, (name, value) in enumerate(words.preview(plan)):
            self.rows.addWidget(label(name, 'head'), row, 0, Qt.AlignmentFlag.AlignTop)
            self.rows.addWidget(label(value, wrap=True, selectable=True), row, 1)
        for kind, sentence in words.notes(plan):
            if kind == 'warning':
                line = QHBoxLayout()
                line.setSpacing(theme.SPACE[2])
                holder = QWidget()
                holder.setLayout(line)
                line.setContentsMargins(0, 0, 0, 0)
                line.addWidget(Icon(theme.STATUS['warning']['icon'], 'status.warning'), 0, Qt.AlignmentFlag.AlignTop)
                line.addWidget(label(sentence, wrap=True), 1)
                self.note_lines.addWidget(holder)
            else:
                self.note_lines.addWidget(label(sentence, 'small', wrap=True))
        self.preview.show()
        self.notes.show()
        self.confirm_button.setEnabled(not plan.unchanged)
        self.adjustSize()

    # ----- confirming and running (a job) -----

    def _confirmed(self):
        """The owner pressed Confirm: the only place a Ticket is made."""
        plan = self.plan
        if plan is None or plan.unchanged or self.working or self.outcome is not None:
            return
        ticket = engine.confirm(plan)
        backend, book = self.backend, self.book
        self.working = True
        self.chooser.setEnabled(False)
        self.confirm_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.progress.show()
        step = 'working' if plan.admin == 'none' else f'admin_{plan.admin}'
        self.step.setText(texts.STEP[step])
        self.step.show()

        def work(job):
            return engine.apply(backend, plan, ticket, book,
                                progress=lambda name: job.report(None, texts.STEP.get(name, texts.STEP['working'])))
        self._run(work, self._finished)

    def _finished(self, result):
        self.working = False
        self.progress.hide()
        self.step.hide()
        self.chooser.hide()
        self.changed.emit()
        if isinstance(result, engine.Outcome):
            self.outcome = result
            self._show_outcome(*words.outcome(result))
        else:                                               # the job itself failed: say so, the app keeps going
            self.outcome = engine.Outcome(self.kind, engine.FAILED)
            self._show_outcome(Status.CRITICAL, texts.RESULT_HEAD['failed'], getattr(result, 'error', ''))

    def _show_outcome(self, status: Status, headline: str, detail: str):
        self.result_icon.set_icon(theme.STATUS[status.value]['icon'], f'status.{status.value}')
        self.result_head.setText(headline)
        self.result_detail.setText(detail)
        self.result_detail.setVisible(bool(detail))
        for part in (self.chooser, self.preview, self.notes):    # what was planned is history now
            part.hide()
        self.outcome_box.show()
        self.setAccessibleDescription(f'{headline} {detail}'.strip())
        self.cancel_button.hide()
        self.confirm_button.hide()
        self.close_button.show()
        self.close_button.setDefault(True)
        self.close_button.setFocus()
        self.adjustSize()

    # ----- never closed while a fix runs -----

    def reject(self):
        if not self.working:
            super().reject()

    def closeEvent(self, event):
        if self.working:
            event.ignore()
        else:
            super().closeEvent(event)


def open_fix(ctx, kind: str, parent=None, entry=None, on_change=None) -> FixDialog:
    """Open the dialog for one fix (or for undoing ``entry``) without blocking the window."""
    dialog = FixDialog(ctx, kind, entry, parent)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
    if on_change is not None:
        dialog.changed.connect(on_change)
    dialog.open()
    return dialog


def fix_button(ctx, kind: str, parent=None, on_change=None) -> QPushButton:
    """A secondary button that opens one fix (used by the wizard after a verdict)."""
    widget = button(texts.BUTTON[kind])
    widget.clicked.connect(lambda: open_fix(ctx, kind, widget.window(), on_change=on_change))
    return widget


class FixesPanel(QWidget):
    """'Fixes': one button per fix, then Recent fixes (newest first) with Undo where undoing makes sense."""

    def __init__(self, ctx, kinds=engine.KINDS, parent=None, book=None):
        super().__init__(parent)
        self.ctx = ctx
        self.book = book or journal.Journal()
        self.dialog: FixDialog | None = None
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.PANEL_HEADING, 'section'))
        col.addWidget(label(texts.PANEL_TEXT, 'dim', wrap=True))
        self.button_grid = QGridLayout()                    # one row, or one button per row when narrow
        self.button_grid.setSpacing(theme.SPACE[2])
        self.buttons: dict[str, QPushButton] = {}
        for kind in kinds:
            self.buttons[kind] = button(texts.BUTTON[kind], on_click=lambda _=False, k=kind: self.open(k))
        self._wide = None
        col.addLayout(self.button_grid)
        col.addSpacing(theme.SPACE[2])
        self.recent_heading = label(texts.RECENT, 'result')
        col.addWidget(self.recent_heading)
        self.list = QGridLayout()
        self.list.setHorizontalSpacing(theme.SPACE[4])
        self.list.setVerticalSpacing(theme.SPACE[1])
        self.list.setColumnStretch(1, 1)
        self.list.setColumnStretch(2, 1)
        col.addLayout(self.list)
        self.undo_buttons: dict[str, QPushButton] = {}
        self._place_buttons()
        self.refresh()

    def _place_buttons(self):
        needed = sum(b.sizeHint().width() for b in self.buttons.values()) + theme.SPACE[2] * len(self.buttons)
        wide = self.width() >= needed
        if wide == self._wide:
            return
        self._wide = wide
        for number, widget in enumerate(self.buttons.values()):
            self.button_grid.removeWidget(widget)
            if wide:
                self.button_grid.addWidget(widget, 0, number)
            else:
                self.button_grid.addWidget(widget, number, 0, Qt.AlignmentFlag.AlignLeft)
        self.button_grid.setColumnStretch(len(self.buttons) if wide else 1, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_buttons()

    def open(self, kind: str, entry=None) -> FixDialog:
        self.dialog = open_fix(self.ctx, kind, self.window(), entry, on_change=self.refresh)
        return self.dialog

    def undo(self, entry) -> FixDialog:
        return self.open(engine.SET_DNS, entry)

    def refresh(self):
        while self.list.count():
            item = self.list.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()
        self.undo_buttons = {}
        entries = self.book.entries()[:SHOWN]
        if not entries:
            self.list.addWidget(label(texts.NO_FIXES, 'small'), 0, 0, 1, 4)
            return
        for column, key in enumerate(('when', 'fix', 'result')):
            self.list.addWidget(label(texts.HEAD[key], 'head'), 0, column)
        self.list.addWidget(rule(strong=True), 1, 0, 1, 4)
        for row, entry in enumerate(entries, start=2):
            self.list.setRowMinimumHeight(row, theme.SIZE['control'])
            when, done, status, result = words.entry_line(entry)
            self.list.addWidget(tabular(label(when, 'small')), row, 0, Qt.AlignmentFlag.AlignVCenter)
            self.list.addWidget(label(done, 'cell', wrap=True), row, 1, Qt.AlignmentFlag.AlignVCenter)
            state = QWidget()
            line = QHBoxLayout(state)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(theme.SPACE[1])
            line.addWidget(Icon(theme.STATUS[status.value]['icon'], f'status.{status.value}'))
            line.addWidget(label(result, 'cell', wrap=True), 1)
            state.setAccessibleName(result)
            self.list.addWidget(state, row, 2, Qt.AlignmentFlag.AlignVCenter)
            if engine.can_undo(entry):
                undo = button(texts.UNDO, on_click=lambda _=False, e=entry: self.undo(e))
                undo.setAccessibleName(f'{texts.UNDO}: {done}')
                self.undo_buttons[entry.id] = undo
                self.list.addWidget(undo, row, 3)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
