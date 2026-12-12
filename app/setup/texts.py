"""Owner-facing texts of the setup window. English; Spanish (Mexico) in ``texts_es_mx.py``. The language step's
heading and choices are written in both languages at once, since no language is chosen yet."""
from core import language

WINDOW_TITLE = 'Set up Health Multitool'
LANGUAGE_HEADING = 'Choose your language · Elige tu idioma'
CONTINUE = 'Continue · Continuar'
PROGRAMS_HEADING = 'Helper programs'
PROGRAMS_INTRO = ('Some readings use small programs that are not part of the app. This is what this computer has. '
                  'The app works without them; those readings then show “Limited”.')
NO_PROGRAMS = 'This computer needs no helper programs yet.'
FOUND_AT = 'Found: {path}'
NOT_FOUND = 'Not found.'
DONE = 'Done'

language.register(__name__)
