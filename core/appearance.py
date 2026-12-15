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

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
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
    """Fusion with the design's keyboard focus: the ring is drawn OUTSIDE buttons, 2 px wide with a 2 px gap, by a
    QFocusFrame (``core.widgets.FocusRing``) that this style sizes and paints. Buttons draw no focus rectangle of
    their own (the ring does it); colours are read from the tokens while painting, so the ring follows the mode."""

    def __init__(self):
        super().__init__(QStyleFactory.create('Fusion'))

    def pixelMetric(self, metric, option=None, widget=None):
        if metric in (QStyle.PixelMetric.PM_FocusFrameHMargin, QStyle.PixelMetric.PM_FocusFrameVMargin):
            return theme.FOCUS_RING['width'] + theme.FOCUS_RING['gap']
        return super().pixelMetric(metric, option, widget)

    def drawControl(self, element, option, painter, widget=None):
        if element == QStyle.ControlElement.CE_FocusFrame:
            ring = theme.FOCUS_RING
            pen = QPen(QColor(theme.COLOURS[ring['colour']]), ring['width'])
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            half = ring['width'] / 2
            painter.drawRoundedRect(QRectF(option.rect).adjusted(half, half, -half, -half), ring['radius'],
                                    ring['radius'])
            painter.restore()
            return
        super().drawControl(element, option, painter, widget)

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_FrameFocusRect and isinstance(widget, QPushButton):
            return                                  # the outer ring shows button focus
        super().drawPrimitive(element, option, painter, widget)


class ThemeManager(QObject):
    theme_changed = Signal(str)                     # the new mode: 'light' or 'dark'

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
        if not self._applying and self.choice() == 'system':
            self.apply()


_manager: ThemeManager | None = None


def manager() -> ThemeManager:
    global _manager
    if _manager is None:
        _manager = ThemeManager()
    return _manager
