"""Settings: appearance (System / Light / Dark, applies at once), language, each tool's own settings, helper programs
(with Run setup again) and Advanced → Run tests."""
from __future__ import annotations

import sys

from PySide6.QtCore import QProcess, Qt, Signal
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QPlainTextEdit, QProgressBar,
                               QScrollArea, QVBoxLayout, QWidget)

from core import VERSION_TEXT, appearance, language, paths, programs
from core.jobs import CANCELLED, DONE
from core.install_widget import programs_grid
from core.widgets import button, label, page_margins
from core.updates import texts as update_texts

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
        page_margins(layout)
        layout.setSpacing(8)
        scroll.setWidget(body)
        outer.addWidget(scroll)

        layout.addWidget(label(texts.SETTINGS, 'title'))

        # ----- appearance (switches the whole app at once, no restart) -----
        layout.addWidget(label(texts.APPEARANCE, 'section'))
        self.appearance = QComboBox()
        self.appearance.setAccessibleName(texts.APPEARANCE)
        for key in appearance.CHOICES:
            self.appearance.addItem(texts.APPEARANCE_CHOICES[key], key)
        self.appearance.setCurrentIndex(max(0, self.appearance.findData(ctx.theme.choice())))
        self.appearance.currentIndexChanged.connect(self._appearance_changed)
        self.appearance_hint = label(texts.APPEARANCE_HINT, 'dim', wrap=True)
        self.appearance_hint.setVisible(ctx.theme.choice() == 'system')
        appearance_row = QHBoxLayout()
        appearance_row.addWidget(self.appearance)
        appearance_row.addStretch(1)
        layout.addLayout(appearance_row)
        layout.addWidget(self.appearance_hint)
        ctx.theme.choice_changed.connect(self._sync_appearance)     # e.g. Run setup again chose another mode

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
            layout.addLayout(programs_grid(ctx, states, texts.FOUND_AT, texts.NOT_FOUND, 'dim'))
        else:
            layout.addWidget(label(texts.NO_PROGRAMS, 'dim'))
        setup_row = QHBoxLayout()
        setup_row.addWidget(button(texts.RUN_SETUP, on_click=self.setup_requested.emit))
        setup_row.addStretch(1)
        layout.addLayout(setup_row)

        if paths.packaged():
            from .update_box import UpdateBox
            self.updates = UpdateBox(ctx)
            layout.addWidget(label(update_texts.TITLE, 'section'))
            layout.addWidget(self.updates)

        # ----- advanced -----
        layout.addWidget(label(texts.ADVANCED, 'section'))
        hint = update_texts.DIAGNOSTICS if paths.packaged() else texts.RUN_TESTS_HINT
        layout.addWidget(label(hint, 'dim', wrap=True))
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

    # ----- appearance -----

    def _sync_appearance(self, choice: str):
        self.appearance.blockSignals(True)
        self.appearance.setCurrentIndex(max(0, self.appearance.findData(choice)))
        self.appearance.blockSignals(False)
        self.appearance_hint.setVisible(choice == 'system')

    def _appearance_changed(self):
        choice = self.appearance.currentData()
        self.appearance_hint.setVisible(choice == 'system')
        self.ctx.theme.set_choice(choice)

    # ----- language -----

    def _language_changed(self):
        code = self.language.currentData()
        self.ctx.settings.set(language.SETTING, code)
        changed = code != language.current()
        self.language_hint.setVisible(changed)
        self.restart.setVisible(changed)

    def _restart(self):
        if paths.packaged():
            from core.platform import bundle
            from pathlib import Path
            bundle.launch(Path(sys.executable))
        else:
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
