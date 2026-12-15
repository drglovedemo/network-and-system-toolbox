"""The setup window, three steps. 1: language (each choice written in its own language). 2: appearance, System /
Light / Dark as three cards with a small drawn preview; choosing one restyles this window at once (the same
``ThemeManager`` the Settings page uses). 3: the helper programs this computer uses, found or not, where each comes
from, and an Install button for the ones the app can install (a download starts only when it is clicked). Done saves
``setup_done``.

Opens before the main window on first start (so the window is built in the chosen language and mode) and from
Settings → Run setup again. Nothing here is slow: finding programs only looks for files, and an install runs as a
background job.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QDialog, QHBoxLayout, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from core import appearance, language, programs, theme
from core.install_widget import programs_grid
from core.widgets import Icon, button, hover_fade, label

from . import texts

STEPS = 3


class MiniPreview(QWidget):
    """A tiny drawing of the app in a mode (System = half light, half dark). Pure painting from the two palettes; the
    frame uses the active colours, read while painting."""

    def __init__(self, kind: str, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(132, 76)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def _draw(self, p: QPainter, mode: str, clip: QRectF):
        c, s = theme.PALETTES[mode]['colours'], theme.PALETTES[mode]['status']
        p.save()
        p.setClipRect(clip)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c['paper']))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(QColor(c['rail']))
        p.drawRect(QRectF(0, 0, 30, h))
        p.setBrush(QColor(c['rail_selected']))
        p.drawRect(QRectF(2, 14, 26, 7))                        # the selected tool: tint + marker bar
        p.setBrush(QColor(c['rail_accent']))
        p.drawRect(QRectF(2, 14, 2, 7))
        p.setBrush(QColor(c['ink']))
        p.drawRoundedRect(QRectF(40, 10, 58, 6), 2, 2)         # the verdict line
        p.setBrush(QColor(c['accent']))
        p.drawRoundedRect(QRectF(104, 9, 22, 8), 2, 2)         # the primary button
        for row, key in enumerate(('critical', 'good', 'good', 'limited')):
            y = 26 + row * 11
            p.setBrush(QColor(s[key]['tint']))
            p.drawRoundedRect(QRectF(40, y, 16, 6), 2, 2)
            p.setBrush(QColor(c['ink_muted']))
            p.drawRect(QRectF(62, y + 2, 40, 2))
            p.setBrush(QColor(c['rule']))
            p.drawRect(QRectF(40, y + 8.5, 86, 1))
        p.restore()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if self.kind == 'system':
            self._draw(p, 'light', QRectF(0, 0, w / 2, h))
            self._draw(p, 'dark', QRectF(w / 2, 0, w / 2, h))
        else:
            self._draw(p, self.kind, QRectF(0, 0, w, h))
        p.setPen(QPen(QColor(theme.COLOURS['rule_strong']), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 3, 3)
        p.end()


class AppearanceCard(QPushButton):
    """One checkable card: preview, name (+ a check shape when chosen, so it is not colour alone), one line of text."""

    def __init__(self, key: str, name: str, text: str, parent=None):
        super().__init__(parent)
        self.key = key
        self.setProperty('choice', True)
        self.setCheckable(True)
        self.setAccessibleName(f'{name}. {text}')
        self.installEventFilter(hover_fade())
        col = QVBoxLayout(self)
        col.setContentsMargins(theme.SPACE[3], theme.SPACE[3], theme.SPACE[3], theme.SPACE[3])
        col.setSpacing(theme.SPACE[2])
        col.addWidget(MiniPreview(key), 0, Qt.AlignmentFlag.AlignHCenter)
        top = QHBoxLayout()
        top.setSpacing(theme.SPACE[2])
        top.addWidget(label(name, 'section'), 1)
        self.check = Icon('circle-check', 'accent')
        top.addWidget(self.check)
        col.addLayout(top)
        self.words = label(text, 'small', wrap=True)
        col.addWidget(self.words)
        col.addStretch(1)
        for child in self.findChildren(QWidget):            # clicks go to the card
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(164, 186)
        self.toggled.connect(self.check.setVisible)
        self.check.setVisible(False)


class SetupWindow(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle(texts.WINDOW_TITLE)
        self.setMinimumSize(600, 420)
        self.stack = QStackedWidget()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.addWidget(self.stack)
        self.language_step = self._language_step()
        self.stack.addWidget(self.language_step)
        self.appearance_step: QWidget | None = None
        self.programs_step: QWidget | None = None

    @staticmethod
    def _footer(layout, step_text: str, buttons) -> None:
        row = QHBoxLayout()
        row.addWidget(label(step_text, 'small'))
        row.addStretch(1)
        for widget in buttons:
            row.addWidget(widget)
        layout.addLayout(row)

    @staticmethod
    def _page() -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.SPACE[3])
        return page, layout

    # ----- step 1: language -----

    def _language_step(self) -> QWidget:
        page, layout = self._page()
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
        self.continue_button = button(texts.CONTINUE, 'primary', on_click=self.choose_language)
        self.continue_button.setDefault(True)
        self._footer(layout, texts.STEP_BOTH.format(n=1, total=STEPS), [self.continue_button])
        return page

    def chosen_language(self) -> str:
        checked = self.choices.checkedButton()
        return checked.property('code') if checked is not None else language.ENGLISH

    def choose_language(self):
        code = self.chosen_language()
        language.use(code)
        self.ctx.settings.set(language.SETTING, code)
        self.setWindowTitle(texts.WINDOW_TITLE)
        for old in (self.appearance_step, self.programs_step):      # back to step 1 and a new choice: rebuild
            if old is not None:
                self.stack.removeWidget(old)
                old.deleteLater()
        self.programs_step = None
        self.appearance_step = self._appearance_step()              # built now, in the chosen language
        self.stack.addWidget(self.appearance_step)
        self.stack.setCurrentWidget(self.appearance_step)

    # ----- step 2: appearance -----

    def _system_text(self) -> str:
        now = self.ctx.theme.os_mode or appearance.os_scheme()
        if now not in theme.MODES:
            return texts.APPEARANCE_SYSTEM['unknown']
        system = getattr(self.ctx.platform, 'name', '')
        kind = 'mac' if system == 'mac' else 'windows'
        return texts.APPEARANCE_SYSTEM[kind].format(mode=texts.APPEARANCE_MODE[now])

    def _appearance_step(self) -> QWidget:
        page, layout = self._page()
        layout.setSpacing(theme.SPACE[4])
        layout.addWidget(label(texts.APPEARANCE_HEADING, 'title', wrap=True))
        lines = {'system': self._system_text(), 'light': texts.APPEARANCE_LIGHT, 'dark': texts.APPEARANCE_DARK}
        self.cards = QButtonGroup(self)
        self.cards.setExclusive(True)
        row = QHBoxLayout()
        row.setSpacing(theme.SPACE[3])
        chosen = self.ctx.theme.choice()
        for key in appearance.CHOICES:
            card = AppearanceCard(key, texts.APPEARANCE_NAMES[key], lines[key])
            card.setChecked(key == chosen)
            self.cards.addButton(card)
            row.addWidget(card)
        row.addStretch(1)
        self.cards.buttonClicked.connect(lambda card: self.choose_appearance(card.key))
        layout.addLayout(row)
        layout.addWidget(label(texts.APPEARANCE_NOTE, 'small', wrap=True))
        layout.addStretch(1)
        back = button(texts.BACK, on_click=lambda: self.stack.setCurrentWidget(self.language_step))
        self.next_button = button(texts.NEXT, 'primary', on_click=self.show_programs)
        self.next_button.setDefault(True)
        self._footer(layout, texts.STEP.format(n=2, total=STEPS), [back, self.next_button])
        return page

    def chosen_appearance(self) -> str:
        checked = self.cards.checkedButton()
        return checked.key if checked is not None else appearance.DEFAULT

    def choose_appearance(self, key: str):
        """Live preview: saved and applied at once, so this window (and the app) switches now."""
        for card in self.cards.buttons():
            card.setChecked(card.key == key)
        self.ctx.theme.set_choice(key)

    def show_programs(self):
        if self.programs_step is None:
            self.programs_step = self._programs_step()
            self.stack.addWidget(self.programs_step)
        self.stack.setCurrentWidget(self.programs_step)

    # ----- step 3: helper programs -----

    def _programs_step(self) -> QWidget:
        page, layout = self._page()
        layout.addWidget(label(texts.PROGRAMS_HEADING, 'title'))
        states = programs.check(self.ctx.platform)
        if states:
            layout.addWidget(label(texts.PROGRAMS_INTRO, 'dim', wrap=True))
            layout.addLayout(programs_grid(self.ctx, states, texts.FOUND_AT, texts.NOT_FOUND))
        else:
            layout.addWidget(label(texts.NO_PROGRAMS, 'dim', wrap=True))
        layout.addStretch(1)
        back = button(texts.BACK, on_click=lambda: self.stack.setCurrentWidget(self.appearance_step))
        done = button(texts.DONE, 'primary', on_click=self.finish)
        done.setDefault(True)
        self._footer(layout, texts.STEP.format(n=3, total=STEPS), [back, done])
        return page

    def finish(self):
        self.ctx.settings.set('setup_done', True)
        self.accept()
