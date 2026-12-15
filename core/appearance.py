"""Appearance: System (default) / Light / Dark, switched live while the app runs (DESIGN.md, "Light and dark").

``manager()`` is the one ``ThemeManager``. ``start(app, settings)`` runs once at start-up (fonts, the app style, the
first mode); ``set_choice()`` saves a new choice and applies it at once; while on System, the OS flipping between light
and dark (``styleHints().colorSchemeChanged``) applies too. ``apply()`` refills the tokens (``core.theme.set_mode``),
sets the app style sheet again, tells Windows / macOS which mode the title bar should use, then emits
``theme_changed(mode)`` once. Pages that bake a colour (chart pens) connect ``ctx.theme.theme_changed`` to their own
``restyle()``; everything else follows the style sheet and paint-time colours by itself.

No OS calls here: the OS scheme comes from Qt's style hints (``Qt.ColorScheme.Unknown`` or any failure -> light).
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QApplication, QProxyStyle, QPushButton, QStyle, QStyleFactory

from . import theme

SETTING = 'appearance'
CHOICES = ('system', 'light', 'dark')
DEFAULT = 'system'


def clean(choice) -> str:
    """An unknown or missing saved value counts as System."""
    return choice if choice in CHOICES else DEFAULT


def os_scheme(app=None) -> str | None:
    """What Windows / macOS use now, through Qt (6.5+): 'light', 'dark' or None when Qt can't tell."""
    try:
        app = app or QApplication.instance()
        scheme = app.styleHints().colorScheme()
        return {Qt.ColorScheme.Light: 'light', Qt.ColorScheme.Dark: 'dark'}.get(scheme)
    except Exception:
        return None


class AppStyle(QProxyStyle):
    """Fusion, with buttons drawing no focus rectangle of their own: keyboard focus is the ring OUTSIDE the button
    (``core.widgets.FocusRing``, 2 px wide with a 2 px gap, shown only after a key press)."""

    def __init__(self):
        super().__init__(QStyleFactory.create('Fusion'))

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_FrameFocusRect and isinstance(widget, QPushButton):
            return
        super().drawPrimitive(element, option, painter, widget)


class ThemeManager(QObject):
    theme_changed = Signal(str)                     # the new mode: 'light' or 'dark'
    choice_changed = Signal(str)                    # a new saved choice (system / light / dark), even if the mode stays
    os_changed = Signal()                           # Windows / macOS switched while the app is open

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = None
        self.app = None
        self.style = None
        self.os_mode: str | None = None             # what the OS said the last time it was asked (setup card text)
        self.font_problems: list[str] = []
        self._applying = False
        self._started = False

    @property
    def mode(self) -> str:
        return theme.MODE

    def store(self):
        if self.settings is not None:
            return self.settings
        from . import settings
        return settings.current()

    def choice(self) -> str:
        try:
            return clean(self.store().get(SETTING))
        except Exception:
            return DEFAULT

    def start(self, app, settings) -> None:
        """Once at start-up, before any window: fonts, the app style, follow the OS, the saved mode."""
        self.app, self.settings = app, settings
        if not self._started:
            self._started = True
            self.font_problems = theme.load_fonts()
            if self.font_problems:
                print('Health Multitool: these fonts did not load, the system font is used:',
                      ', '.join(self.font_problems))
            self.style = AppStyle()
            app.setStyle(self.style)
            app.setFont(theme.ui_font('body'))      # charts and other painted text use the app font
            try:
                app.styleHints().colorSchemeChanged.connect(self._os_changed)
            except Exception:                       # an older Qt: the System choice is read only at start
                pass
        self.os_mode = os_scheme(app)
        self.apply(force=True)

    def set_choice(self, choice: str) -> None:
        """Save the Settings / setup choice and apply it at once."""
        choice = clean(choice)
        self.store().set(SETTING, choice)
        self.apply()
        self.choice_changed.emit(choice)

    def apply(self, force: bool = False) -> None:
        if self._applying:
            return
        self._applying = True
        try:
            app = self.app or QApplication.instance()
            choice = self.choice()
            self._tell_os(app, choice)
            if choice == 'system':
                self.os_mode = os_scheme(app)
            mode = theme.resolve_mode(choice, self.os_mode)
            changed = mode != theme.MODE
            if changed or force:
                theme.set_mode(mode)
                if app is not None:
                    app.setStyleSheet(theme.build_qss())
        finally:
            self._applying = False
        if changed or force:
            self.theme_changed.emit(mode)

    @staticmethod
    def _tell_os(app, choice: str) -> None:
        """Ask Windows / macOS to draw the title bar and native dialogs in the same mode (Qt 6.8+). System = let the
        OS decide again."""
        if app is None:
            return
        scheme = {'light': Qt.ColorScheme.Light, 'dark': Qt.ColorScheme.Dark}.get(choice, Qt.ColorScheme.Unknown)
        try:
            app.styleHints().setColorScheme(scheme)
        except Exception:
            pass

    def _os_changed(self, _scheme=None) -> None:
        if self._applying:
            return
        if self.choice() == 'system':
            self.apply()
        self.os_changed.emit()


_manager: ThemeManager | None = None


def manager() -> ThemeManager:
    global _manager
    if _manager is None:
        _manager = ThemeManager()
    return _manager
