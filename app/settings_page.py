"""Settings: language, helper programs (with Run setup again) and Advanced → Run tests."""
from __future__ import annotations

import sys

from PySide6.QtCore import QProcess, Qt, Signal
from PySide6.QtWidgets import (QApplication, QComboBox, QGridLayout, QHBoxLayout, QPlainTextEdit, QProgressBar,
                               QScrollArea, QVBoxLayout, QWidget)

from core import VERSION_TEXT, language, paths, programs
from core.jobs import CANCELLED, DONE
from core.verdict import Status
from core.widgets import StatusBadge, button, label

from . import selftest, texts

TOOL = 'settings'


class SettingsPage(QWidget):
    setup_requested = Signal()

    def __init__(self, ctx, tools=(), parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.test_job = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName('Page')
        layout = QVBoxLayout(body)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(8)
        scroll.setWidget(body)
        outer.addWidget(scroll)

        layout.addWidget(label(texts.SETTINGS, 'title'))

        # ----- language -----
        layout.addWidget(label(texts.LANGUAGE, 'section'))
        self.language = QComboBox()
        self.language.setAccessibleName(texts.LANGUAGE)
        for code, name in language.LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(language.current())))
        self.language.currentIndexChanged.connect(self._language_changed)
        self.language_hint = label(texts.LANGUAGE_HINT, 'dim', wrap=True)
        self.restart = button(texts.RESTART_NOW, on_click=self._restart)
        hint_row = QHBoxLayout()
        hint_row.addWidget(self.language_hint, 1)
        hint_row.addWidget(self.restart)
        self.language_hint.hide()
        self.restart.hide()
        language_row = QHBoxLayout()
        language_row.addWidget(self.language)
        language_row.addStretch(1)
        layout.addLayout(language_row)
        layout.addLayout(hint_row)

        # ----- each tool's own settings (a tool offers them with ``settings_section(ctx)`` in its feature.py) -----
        for tool in tools:
            self._add_tool_section(layout, tool)

        # ----- helper programs -----
        layout.addWidget(label(texts.PROGRAMS, 'section'))
        states = programs.check(ctx.platform)
        if states:
            grid = QGridLayout()
            grid.setHorizontalSpacing(18)
            grid.setVerticalSpacing(4)
            for number, state in enumerate(states):
                found = texts.FOUND_AT.format(path=state.path) if state.found else texts.NOT_FOUND
                grid.addWidget(label(state.program.id), 2 * number, 0, Qt.AlignmentFlag.AlignTop)
                grid.addWidget(label(f'{state.purpose} {state.where_from}', 'dim', wrap=True), 2 * number, 1)
                grid.addWidget(StatusBadge(Status.GOOD if state.found else Status.LIMITED, found), 2 * number, 2,
                               Qt.AlignmentFlag.AlignTop)
                grid.addWidget(label(found, 'dim', wrap=True, selectable=True), 2 * number + 1, 1)
            grid.setColumnStretch(1, 1)
            layout.addLayout(grid)
        else:
            layout.addWidget(label(texts.NO_PROGRAMS, 'dim'))
        setup_row = QHBoxLayout()
        setup_row.addWidget(button(texts.RUN_SETUP, on_click=self.setup_requested.emit))
        setup_row.addStretch(1)
        layout.addLayout(setup_row)

        # ----- advanced -----
        layout.addWidget(label(texts.ADVANCED, 'section'))
        layout.addWidget(label(texts.RUN_TESTS_HINT, 'dim', wrap=True))
        test_row = QHBoxLayout()
        self.run_tests = button(texts.RUN_TESTS, 'primary', on_click=self.start_tests)
        self.cancel_tests = button(texts.CANCEL, on_click=self._cancel_tests)
        self.cancel_tests.hide()
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setTextVisible(False)
        self.progress.hide()
        test_row.addWidget(self.run_tests)
        test_row.addWidget(self.cancel_tests)
        self.progress.setFixedWidth(260)
        test_row.addWidget(self.progress)
        test_row.addStretch(1)
        layout.addLayout(test_row)
        self.test_result = label(wrap=True, selectable=True)
        self.test_result.hide()
        layout.addWidget(self.test_result)
        self.test_log = QPlainTextEdit()
        self.test_log.setReadOnly(True)
        self.test_log.setMinimumHeight(160)
        self.test_log.hide()
        layout.addWidget(self.test_log)
        if selftest.unavailable():
            self.run_tests.setEnabled(False)
            self.test_result.setText(selftest.unavailable())
            self.test_result.show()

        layout.addSpacing(12)
        layout.addWidget(label(texts.DATA_FOLDER.format(path=paths.data_dir()), 'dim', wrap=True, selectable=True))
        layout.addWidget(label(texts.ABOUT.format(version=VERSION_TEXT), 'dim'))
        layout.addStretch(1)

    def _add_tool_section(self, layout, tool):
        """A tool's settings under its own heading. A tool whose section fails shows nothing here: the rest of
        Settings must keep working."""
        make = getattr(tool.module, 'settings_section', None)
        if not callable(make):
            return
        try:
            section = make(self.ctx)
        except Exception:
            return
        layout.addWidget(label(getattr(section, 'heading', tool.title), 'section'))
        layout.addWidget(section)

    # ----- language -----

    def _language_changed(self):
        code = self.language.currentData()
        self.ctx.settings.set(language.SETTING, code)
        changed = code != language.current()
        self.language_hint.setVisible(changed)
        self.restart.setVisible(changed)

    def _restart(self):
        QProcess.startDetached(sys.executable, sys.argv)
        QApplication.quit()

    # ----- Run tests -----

    def start_tests(self):
        if self.test_job is not None and self.test_job.active:
            return
        self.test_log.clear()
        self.test_log.hide()
        self.test_result.hide()
        self.progress.setRange(0, 0)
        self.progress.show()
        self.run_tests.setEnabled(False)
        self.cancel_tests.show()
        job = self.ctx.jobs.submit(texts.JOB_TITLE, TOOL, selftest.run, start=False)
        job.changed.connect(self._test_progress)
        job.logged.connect(self.test_log.appendPlainText)
        job.finished.connect(self._tests_ended)
        self.test_job = job
        job.start()

    def _cancel_tests(self):
        if self.test_job is not None:
            self.test_job.cancel()

    def _test_progress(self):
        job = self.test_job
        if job is None:
            return
        if job.progress is None:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(round(job.progress))
        if job.message:
            self.test_result.setText(job.message)
            self.test_result.show()

    def _tests_ended(self, outcome):
        job = self.test_job
        self.progress.hide()
        self.cancel_tests.hide()
        self.run_tests.setEnabled(True)
        if job.state == DONE and outcome is not None:
            self.test_result.setText(outcome.message)
            self.test_result.setProperty('role', None if outcome.passed else 'error')
            self.test_log.setVisible(not outcome.passed)
        elif job.state == CANCELLED:
            self.test_result.setText(texts.TESTS_CANCELLED)
            self.test_result.setProperty('role', 'dim')
        else:
            self.test_result.setText(job.error)
            self.test_result.setProperty('role', 'error')
            self.test_log.show()
        self.test_result.style().unpolish(self.test_result)
        self.test_result.style().polish(self.test_result)
        self.test_result.show()

    def stop(self):
        self._cancel_tests()
