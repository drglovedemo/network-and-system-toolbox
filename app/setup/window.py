"""The setup window. Step 1: language (each choice written in its own language). Step 2: the helper programs this
computer uses, found or not, and where each comes from. Done saves ``setup_done``.

Opens before the main window on first start (so the window is built in the chosen language) and from Settings →
Run setup again. Nothing here is slow: finding programs only looks for files.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QButtonGroup, QDialog, QGridLayout, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from core import language, programs
from core.verdict import Status
from core.widgets import StatusBadge, button, label

from . import texts


class SetupWindow(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle(texts.WINDOW_TITLE)
        self.setMinimumSize(560, 380)
        self.stack = QStackedWidget()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.addWidget(self.stack)
        self.stack.addWidget(self._language_step())
        self.programs_step: QWidget | None = None

    # ----- step 1: language -----

    def _language_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(label(texts.LANGUAGE_HEADING, 'title', wrap=True))
        self.choices = QButtonGroup(self)
        self.choices.setExclusive(True)
        current = language.saved(self.ctx.settings) or language.current()
        for code, name in language.LANGUAGES.items():
            choice = button(name)
            choice.setProperty('choice', True)
            choice.setCheckable(True)
            choice.setChecked(code == current)
            choice.setProperty('code', code)
            self.choices.addButton(choice)
            layout.addWidget(choice)
        layout.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.continue_button = button(texts.CONTINUE, 'primary', on_click=self.choose_language)
        self.continue_button.setDefault(True)
        row.addWidget(self.continue_button)
        layout.addLayout(row)
        return page

    def chosen_language(self) -> str:
        checked = self.choices.checkedButton()
        return checked.property('code') if checked is not None else language.ENGLISH

    def choose_language(self):
        code = self.chosen_language()
        language.use(code)
        self.ctx.settings.set(language.SETTING, code)
        self.setWindowTitle(texts.WINDOW_TITLE)
        self.programs_step = self._programs_step()      # built now, in the chosen language
        self.stack.addWidget(self.programs_step)
        self.stack.setCurrentWidget(self.programs_step)

    # ----- step 2: helper programs -----

    def _programs_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(label(texts.PROGRAMS_HEADING, 'title'))
        states = programs.check(self.ctx.platform)
        if states:
            layout.addWidget(label(texts.PROGRAMS_INTRO, 'dim', wrap=True))
            grid = QGridLayout()
            grid.setHorizontalSpacing(16)
            grid.setVerticalSpacing(4)
            for number, state in enumerate(states):
                found = texts.FOUND_AT.format(path=state.path) if state.found else texts.NOT_FOUND
                grid.addWidget(label(state.program.id), 2 * number, 0, Qt.AlignmentFlag.AlignTop)
                grid.addWidget(label(f'{state.purpose} {state.where_from}', wrap=True), 2 * number, 1)
                grid.addWidget(StatusBadge(Status.GOOD if state.found else Status.LIMITED, found), 2 * number, 2,
                               Qt.AlignmentFlag.AlignTop)
                grid.addWidget(label(found, 'dim', wrap=True, selectable=True), 2 * number + 1, 1)
            grid.setColumnStretch(1, 1)
            layout.addLayout(grid)
        else:
            layout.addWidget(label(texts.NO_PROGRAMS, 'dim', wrap=True))
        layout.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        done = button(texts.DONE, 'primary', on_click=self.finish)
        done.setDefault(True)
        row.addWidget(done)
        layout.addLayout(row)
        return page

    def finish(self):
        self.ctx.settings.set('setup_done', True)
        self.accept()
