"""The main window: a sidebar of tools (from ``app.registry``) plus Settings, and the pages beside it. A page is built
the first time it is opened; a tool that can't load or build shows an error page instead, and the rest keeps working.

Sidebar (DESIGN.md): app mark + name; Overview and Slow internet on top; the groups Network and This computer (small
caps headings, not collapsible); 28 px rows with an icon; Settings pinned at the bottom. The selected row is an accent
tint + a 3 px marker + white semibold text, the same in light and dark. All of it fits a 720 px tall window; a shorter
window scrolls the tool list.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QMainWindow, QPlainTextEdit, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

from core import APP_NAME, VERSION_TEXT, theme
from core.errors import explain
from core.widgets import button, label, page_margins, themed_icon

from . import registry, texts

SETTINGS_ID = 'settings'
SETTINGS_ICON = 'settings'


class AppMark(QWidget):
    """The app's pulse mark, painted with the active colours (so it follows light / dark)."""

    def __init__(self, size: int = 22, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme.paint_mark(painter, self.width(), theme.COLOURS['accent'], theme.COLOURS['on_accent'])
        painter.end()


def group_label(text: str):
    """A sidebar group heading: small caps, muted, not a button."""
    widget = label(text, 'group')
    font = widget.font()
    font.setCapitalization(QFont.Capitalization.SmallCaps)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.6)
    widget.setFont(font)
    widget.setContentsMargins(12, 0, 0, 2)
    return widget


class ErrorPage(QWidget):
    """Shown instead of a tool that could not load: what happened, in plain words, and the details for a report."""

    def __init__(self, name: str, message: str, details: str = '', parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        page_margins(layout)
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

        row.addWidget(self._sidebar())

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self.banner = label(role='error', wrap=True)
        self.banner.setContentsMargins(theme.SIZE['page_margin'], theme.SPACE[3], theme.SIZE['page_margin'], 0)
        self.banner.hide()
        right.addWidget(self.banner)
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        row.addLayout(right, 1)
        self.setCentralWidget(central)

        self.pages: dict[str, QWidget] = {}
        self._show_settings_problem()
        self.open(self.tools[0].id if self.tools else SETTINGS_ID)

    def _sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName('Sidebar')
        sidebar.setFixedWidth(theme.SIZE['sidebar'])
        outer = QVBoxLayout(sidebar)
        outer.setContentsMargins(0, 0, 0, theme.SPACE[3])
        outer.setSpacing(0)
        scroll = QScrollArea()
        scroll.setObjectName('SidebarScroll')
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName('SidebarBody')
        side = QVBoxLayout(body)
        side.setContentsMargins(theme.SPACE[2], theme.SPACE[4], theme.SPACE[2], 0)
        side.setSpacing(1)
        head = QHBoxLayout()
        head.setContentsMargins(8, 0, 0, theme.SPACE[3])
        head.setSpacing(theme.SPACE[2])
        head.addWidget(AppMark())
        name = label(APP_NAME)
        name.setObjectName('AppName')
        head.addWidget(name, 1)
        side.addLayout(head)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.nav: dict[str, object] = {}
        self.group_labels: dict[str, QWidget] = {}
        for group in registry.GROUP_ORDER:
            members = [tool for tool in self.tools if tool.group == group]
            if not members:
                continue
            if group != 'top':
                side.addSpacing(theme.SPACE[3])
                heading = group_label(texts.GROUPS[group])
                self.group_labels[group] = heading
                side.addWidget(heading)
            for tool in members:
                side.addWidget(self._nav_button(tool.id, tool.title, tool.icon))
        side.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        bottom = QVBoxLayout()
        bottom.setContentsMargins(theme.SPACE[2], theme.SPACE[2], theme.SPACE[2], 0)
        bottom.addWidget(self._nav_button(SETTINGS_ID, texts.SETTINGS, SETTINGS_ICON))
        outer.addLayout(bottom)
        return sidebar

    def _nav_button(self, key: str, title: str, icon: str = registry.DEFAULT_ICON):
        widget = button(' ' + title)
        widget.setProperty('nav', True)
        widget.setCheckable(True)
        widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)     # a click doesn't leave a focus box on the rail
        widget.setIcon(themed_icon(icon, 'rail_text', on='rail_strong'))
        widget.setIconSize(QSize(theme.SIZE['icon'], theme.SIZE['icon']))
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
        tray = getattr(self.ctx, 'tray', None)
        if tray is not None and tray.intercept_close(self):      # tray mode: the window hides, the app keeps running
            event.ignore()
            return
        for page in self.pages.values():
            stop = getattr(page, 'stop', None)
            if callable(stop):
                stop()
        self.ctx.jobs.cancel_all()
        super().closeEvent(event)
