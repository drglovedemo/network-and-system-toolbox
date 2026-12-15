"""Owner-facing texts of the setup window. English; Spanish (Mexico) in ``texts_es_mx.py``. The language step's
heading and choices are written in both languages at once, since no language is chosen yet."""
from core import language

WINDOW_TITLE = 'Set up Health Multitool'
LANGUAGE_HEADING = 'Choose your language · Elige tu idioma'
CONTINUE = 'Continue · Continuar'
STEP = 'Step {n} of {total}'
STEP_BOTH = 'Step {n} of {total} · Paso {n} de {total}'     # the language step, before a language is chosen
BACK = 'Back'
NEXT = 'Continue'
APPEARANCE_HEADING = 'Choose how it looks'
APPEARANCE_NAMES = {'system': 'System', 'light': 'Light', 'dark': 'Dark'}
APPEARANCE_SYSTEM = {'windows': 'Follows your Windows setting (now {mode}).',
                     'mac': 'Follows your macOS setting (now {mode}).',
                     'unknown': 'Your system’s setting can’t be read, so Light is used.'}
APPEARANCE_LIGHT = 'Light pages, dark sidebar.'
APPEARANCE_DARK = 'Dark pages and sidebar.'
APPEARANCE_MODE = {'light': 'Light', 'dark': 'Dark'}      # {mode} above
APPEARANCE_NOTE = 'You can change this later in Settings.'
PROGRAMS_HEADING = 'Helper programs'
PROGRAMS_INTRO = ('Some readings use small programs that are not part of the app. This is what this computer has. '
                  'The app works without them; those readings then show “Limited”.')
NO_PROGRAMS = 'This computer needs no helper programs yet.'
FOUND_AT = 'Found: {path}'
NOT_FOUND = 'Not found.'
DONE = 'Done'

language.register(__name__)
