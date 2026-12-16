"""Start-up: the Qt app, the language, the look (fonts, light / dark: ``core.appearance``), the setup window on first
start, then the main window.
Nothing slow happens before the window appears; live readings start once the Overview is shown.
"""
from __future__ import annotations

import sys
import traceback

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from core import APP_NAME, appearance, language, platform, settings, theme
from core.alerts.monitor import Monitor
from core.alerts.tray import TrayController
from core.context import Context
from core.errors import explain
from core.jobs import JobManager

from . import texts

_translator: QTranslator | None = None


def use_language(app: QApplication, store) -> None:
    """The saved language, else the computer's own (any Spanish counts as Spanish (Mexico))."""
    global _translator
    code = language.saved(store) or language.from_system(QLocale.system().uiLanguages())
    language.use(code)
    if code == language.SPANISH:            # Qt's own words (standard buttons, text box menus)
        _translator = QTranslator(app)
        if _translator.load('qtbase_es', QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(_translator)


def install_crash_handler() -> None:
    """An unexpected error anywhere shows a plain message and the app keeps running."""
    def handle(kind, error, trace):
        traceback.print_exception(kind, error, trace)
        if QApplication.instance() is not None:
            QMessageBox.warning(None, texts.CRASH_TITLE, texts.CRASH.format(detail=explain(error)))
    sys.excepthook = handle


def run_setup(window_or_none, ctx) -> None:
    from .setup.window import SetupWindow
    SetupWindow(ctx, window_or_none).exec()


def main() -> int:
    platform.current().set_app_identity('HealthMultitool.App')      # before any window: its own taskbar icon
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(theme.app_icon())
    install_crash_handler()

    store = settings.current()
    appearance.manager().start(app, store)      # fonts, style, the saved mode; follows the OS while on System
    use_language(app, store)
    ctx = Context(settings=store, jobs=JobManager(app), platform=platform.current(), theme=appearance.manager())
    ctx.tray = TrayController(ctx.platform, store, Monitor(ctx.platform, store), app=app)    # M12: off until switched on

    if language.saved(store) is None or not store.get('setup_done'):
        run_setup(None, ctx)                # first start: language step, then helper programs

    from .window import MainWindow
    window = MainWindow(ctx)

    def setup_again():
        shown = language.current()
        run_setup(window, ctx)
        if language.current() != shown:     # the window keeps its language until a restart
            language.use(shown)
            window.banner.setText(texts.LANGUAGE_HINT)
            window.banner.setProperty('role', 'dim')
            window.banner.style().polish(window.banner)
            window.banner.show()

    window.setup_requested.connect(setup_again)
    ctx.tray.attach(window)
    window.show()
    ctx.tray.start()                        # tray mode left on in Settings: the icon and the watch come back
    return app.exec()
