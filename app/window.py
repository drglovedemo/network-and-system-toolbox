"""The main window: a sidebar of tools (from ``app.registry``) plus Settings, and the pages beside it. A page is built
the first time it is opened; a tool that can't load or build shows an error page instead, and the rest keeps working.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QMainWindow, QPlainTextEdit, QStackedWidget,
                               QVBoxLayout, QWidget)

from core import VERSION_TEXT
from core.errors import explain
from core.widgets import button, label

from . import registry, texts

SETTINGS_ID = 'settings'


class ErrorPage(QWidget):
    """Shown instead of a tool that could not load: what happened, in plain words, and the details for a report."""

    def __init__(self, name: str, message: str, details: str = '', parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(10)
        layout.addWidget(label(texts.TOOL_BROKEN_TITLE.format(name=name), 'title', wrap=True))
        layout.addWidget(label(message, 'error', wrap=True, selectable=True))
        layout.addWidget(label(texts.TOOL_BROKEN, 'dim', wrap=True))
        if details:
            box = QPlainTextEdit(details)
            box.setReadOnly(True)
            layout.addWidget(box, 1)
        else:
            layout.addStretch(1)


class MainWindow(QMainWindow):
    setup_requested = Signal()

    def __init__(self, ctx, tools: list[registry.Tool] | None = None, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.tools = registry.discover() if tools is None else tools
        self.setWindowTitle(texts.WINDOW_TITLE.format(version=VERSION_TEXT))
        self.resize(1000, 660)
        self.setMinimumSize(720, 480)

        central = QWidget()
        row = QHBoxLayout(central)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName('Sidebar')
        sidebar.setFixedWidth(210)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 0, 10)
        side.setSpacing(1)
        name = label('Health Multitool')
        name.setObjectName('AppName')
        side.addWidget(name)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.nav: dict[str, object] = {}
        for tool in self.tools:
            side.addWidget(self._nav_button(tool.id, tool.title))
        side.addStretch(1)
        side.addWidget(self._nav_button(SETTINGS_ID, texts.SETTINGS))
        row.addWidget(sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self.banner = label(role='error', wrap=True)
        self.banner.setContentsMargins(28, 12, 28, 0)
        self.banner.hide()
        right.addWidget(self.banner)
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        row.addLayout(right, 1)
        self.setCentralWidget(central)

        self.pages: dict[str, QWidget] = {}
        self._show_settings_problem()
        self.open(self.tools[0].id if self.tools else SETTINGS_ID)

    def _nav_button(self, key: str, title: str):
        widget = button(title)
        widget.setProperty('nav', True)
        widget.setCheckable(True)
        widget.setAccessibleName(title)
        widget.clicked.connect(lambda: self.open(key))
        self.group.addButton(widget)
        self.nav[key] = widget
        return widget

    def open(self, key: str):
        """Show a page, building it the first time."""
        if key not in self.pages:
            page = self._build(key)
            self.pages[key] = page
            self.stack.addWidget(page)
        self.nav[key].setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])

    def _build(self, key: str) -> QWidget:
        if key == SETTINGS_ID:
            from .settings_page import SettingsPage
            page = SettingsPage(self.ctx, self.tools)
            page.setup_requested.connect(self.setup_requested)
            return page
        tool = next(t for t in self.tools if t.id == key)
        if tool.module is None:
            return ErrorPage(tool.title, tool.error, tool.details)
        try:
            return tool.build(self.ctx)
        except Exception as error:
            import traceback
            return ErrorPage(tool.title, explain(error), traceback.format_exc())

    def _show_settings_problem(self):
        problem = getattr(self.ctx.settings, 'problem', None)
        if not problem:
            return
        kind, kept, detail = problem
        if kind == 'damaged' and kept is not None:
            self.banner.setText(texts.SETTINGS_DAMAGED.format(path=kept))
        else:
            self.banner.setText(texts.SETTINGS_UNREADABLE.format(detail=detail))
        self.banner.show()

    def closeEvent(self, event):
        for page in self.pages.values():
            stop = getattr(page, 'stop', None)
            if callable(stop):
                stop()
        self.ctx.jobs.cancel_all()
        super().closeEvent(event)
