"""Turning tray mode on: explained in plain words the first time, then switched on through ``ctx.tray``. Used by
Settings and by the Alerts page, so both behave the same."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from core.alerts import rules
from core.checks import ping

from . import texts


def place(ctx) -> str:
    return texts.PLACE_MENU_BAR if getattr(ctx.platform, 'menu_bar_tray', False) else texts.PLACE_TRAY


def explanation(ctx) -> str:
    return texts.EXPLAIN_BODY.format(place=place(ctx), seconds=round(rules.INTERVAL),
                                     public=ping.public_address(ctx.platform, ctx.settings))


def ask(ctx, parent=None) -> bool:
    """The first-time question (a plain message box with "Turn on" / "Not now"). True = the owner agreed."""
    box = QMessageBox(QMessageBox.Icon.Question, texts.EXPLAIN_TITLE, explanation(ctx), parent=parent)
    yes = box.addButton(texts.EXPLAIN_YES, QMessageBox.ButtonRole.AcceptRole)
    box.addButton(texts.EXPLAIN_NO, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes


def turn_on(ctx, confirm=None, parent=None) -> bool:
    """Switch tray mode on. The first time the explanation is shown and must be accepted. ``confirm`` replaces the
    message box (tests). True when tray mode is on afterwards."""
    tray = getattr(ctx, 'tray', None)
    if tray is None or not tray.available():
        return False
    if ctx.settings.get(rules.EXPLAINED_KEY, False) is not True:
        if not (confirm or (lambda: ask(ctx, parent)))():
            return False
        ctx.settings.set(rules.EXPLAINED_KEY, True)
    return tray.set_enabled(True)
