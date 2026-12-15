"""Owner-facing texts of the app shell: window, sidebar, Settings, Run tests. English; Spanish (Mexico) in
``texts_es_mx.py``."""
from core import language
from core.language import Plural

# ----- window and sidebar -----
WINDOW_TITLE = 'Health Multitool {version}'
SETTINGS = 'Settings'
GROUPS = {'network': 'Network', 'computer': 'This computer'}     # sidebar group headings
TOOL_BROKEN_TITLE = 'The “{name}” tool could not start'
TOOL_BROKEN = 'The rest of the app keeps working. If this keeps happening, report it and include the details below.'
SETTINGS_DAMAGED = ('Your settings file was damaged, so the standard settings are used. The old file was kept as '
                    '{path}.')
SETTINGS_UNREADABLE = 'Your settings file could not be read, so the standard settings are used for now. ({detail})'
CRASH_TITLE = 'Something went wrong'
CRASH = 'Something unexpected went wrong. The app keeps running.\n\n{detail}'

# ----- Settings page -----
APPEARANCE = 'Appearance'
APPEARANCE_CHOICES = {'system': 'System', 'light': 'Light', 'dark': 'Dark'}
APPEARANCE_HINT = 'Follows your Windows or macOS setting.'
LANGUAGE = 'Language'
LANGUAGE_HINT = 'The app shows the new language after a restart.'
RESTART_NOW = 'Restart now'
PROGRAMS = 'Helper programs'
FOUND_AT = 'Found: {path}'
NOT_FOUND = 'Not found.'
NO_PROGRAMS = 'This computer needs no helper programs yet.'
RUN_SETUP = 'Run setup again'
ADVANCED = 'Advanced'
RUN_TESTS = 'Run tests'
RUN_TESTS_HINT = ('Checks that the app works as it should. Takes under a minute; your settings and data are not '
                  'touched.')
CANCEL = 'Cancel'
DATA_FOLDER = 'Data folder: {path}'
ABOUT = 'Version {version}'

# ----- Run tests (app.selftest) -----
TESTS_STARTING = 'Starting the tests…'
TESTS_PROGRESS = Plural('{count} test passed', '{count} tests passed')
TESTS_FAILED_COUNT = Plural('{count} failed', '{count} failed')
TESTS_ALL_PASSED = '✓ All tests passed ({summary}).'
TESTS_SOME_FAILED = '✕ Some tests failed ({summary}). Failed tests:\n{names}'
TESTS_CANCELLED = 'The tests were stopped.'
TESTS_NOT_INSTALLED = ('The test tools are not installed. In the project folder run: '
                       'python -m pip install -r requirements.txt')
TESTS_NONE = 'No tests were found.'
TESTS_COULD_NOT_RUN = 'The tests could not run (pytest stopped with code {code}). The details are in the box below.'
JOB_TITLE = 'Run tests'

language.register(__name__)
