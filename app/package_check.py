"""Offline smoke test of a real frozen executable. Requires a fresh, isolated trial directory."""
import os
import ssl
import sys
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from core import VERSION_TEXT, appearance, language, paths, platform, settings, theme
from core.context import Context
from core.jobs import DONE, JobManager

from . import texts
from .main import use_language
from .setup.window import SetupWindow
from .window import ErrorPage, MainWindow, SETTINGS_ID


def main():
    if (sys.argv[2:] != [VERSION_TEXT] or not os.environ.get(paths.ENV_OVERRIDE)
            or not paths.data_dir().name.startswith('hm-trial-') or any(paths.data_dir().iterdir())):
        return 2
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(theme.app_icon())
    try:
        if not ssl.create_default_context().get_ca_certs():
            raise RuntimeError('No HTTPS trust roots')
        store = settings.current()
        appearance.manager().start(app, store)
        if appearance.manager().font_problems or not theme.icons_dir().joinpath('activity.svg').is_file():
            raise RuntimeError('Bundled fonts or icons are missing')
        ctx = Context(settings=store, jobs=JobManager(app), platform=platform.current())
        setup = SetupWindow(ctx)
        setup.choose_language()
        setup.finish()
        titles = set()
        for code in (language.ENGLISH, language.SPANISH):
            store.set(language.SETTING, code)
            use_language(app, store)
            window = MainWindow(ctx)
            titles.add(texts.SETTINGS)
            for tool in window.tools:
                window.open(tool.id)  # build but never show the live network tools
                if isinstance(window.pages[tool.id], ErrorPage):
                    raise RuntimeError(tool.id)
            window.open(SETTINGS_ID)
            page = window.pages[SETTINGS_ID]
            if not page.run_tests.isEnabled() or language.missing or not page.updates:
                raise RuntimeError(code)
            if code == language.ENGLISH:
                window.close()
        if len(titles) != 2:
            raise RuntimeError('translation')
        window.show()
        page.run_tests.click()

        def finished(outcome):
            window.close()
            if page.test_job.state == DONE and outcome and outcome.passed:
                (paths.data_dir() / 'passed').touch(exist_ok=False)
                app.exit(0)
            else:
                app.exit(3)

        # A fast diagnostic can finish before an extra signal connection. Poll the bound UI result.
        def poll():
            if page.test_job.active or page.test_result.isHidden() or not page.run_tests.isEnabled():
                QTimer.singleShot(20, poll)
            else:
                finished(page.test_job.result)

        QTimer.singleShot(0, poll)
        QTimer.singleShot(30000, lambda: app.exit(4))
        return app.exec()
    except Exception:
        (paths.data_dir() / 'failure.txt').write_text(traceback.format_exc(), encoding='utf-8')
        return 5
