"""Owner-facing texts of Startup apps. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Startup apps'

# ----- the page -----
INTRO = ('Shows what starts with your computer and what is running in the background right now. It only reads; it '
         'does not turn anything on or off, and it saves nothing.')
CHECK_AGAIN = 'Refresh'
WORKING = 'Reading…'
FILTER_PLACEHOLDER = 'Filter by name, publisher or program'
FAILED = 'Startup apps could not be read. ({detail})'
STARTS_HEADING = 'Starts with your computer'
RUNNING_HEADING = 'Running in the background'
START_HEADERS = {'name': 'Name', 'publisher': 'Publisher', 'starts': 'Starts', 'state': 'State', 'program': 'Program'}
RUN_HEADERS = {'name': 'Program', 'cpu': 'Processor', 'memory': 'Memory'}
UNKNOWN_PROGRAM = 'Unknown program'
COPIES = '{program} (×{count})'
NO_MATCH = 'Nothing matches what you typed.'

# ----- the rows -----
KINDS = {'sign_in': 'Starts when you sign in', 'any_sign_in': 'Starts when anyone signs in',
         'once': 'Runs once, at the next sign-in', 'boot': 'Starts with the computer',
         'task_sign_in': 'Scheduled at sign-in', 'task_boot': 'Scheduled when the computer starts'}
STATES = {'on': 'On', 'off': 'Off', 'unknown': 'Unknown'}
CPU = '{percent}%'

# ----- the verdict -----
SUMMARY = Plural('1 program starts with your computer.', '{count} programs start with your computer.')
OFF = Plural('1 of them is turned off {where}.', '{count} of them are turned off {where}.')
WHERE_OFF = {'task_manager': 'in Task Manager', 'task_scheduler': 'in Task Manager or Task Scheduler',
             'settings': 'in System Settings', 'other': 'on this computer'}
SUMMARY_MAC = Plural('1 program starts with your Mac.', '{count} programs start with your Mac.')
NOTHING = 'Nothing starts with your computer.'
NOTHING_MAC = 'Nothing starts with your Mac.'
SERVICES = Plural('Windows also starts 1 background service by itself. It is counted, not listed: most services are '
                  'part of Windows.',
                  'Windows also starts {count} background services by itself. They are counted, not listed: most '
                  'services are part of Windows.')
WINDOWS_TASKS = ('The scheduled tasks Windows itself uses are not listed. Apps from the Microsoft Store are not listed '
                 'yet: Task Manager shows them.')
MAC_SYSTEM = 'The Mac’s own startup jobs are not listed.'
REASONS = {
    'needs_admin': ('Some startup items are not shown: this computer only lets administrators read them, and the app '
                    'never asks for administrator rights.'),
    'startup_tasks': 'The scheduled tasks could not be read, so tasks that start when you sign in are not shown.',
    'startup_login_items': ('Login items set in System Settings are not listed here: the Mac only shows them to '
                            'administrators, and the app never asks for administrator permissions. You can see them in '
                            'System Settings → General → Login Items (called “Login Items & Extensions” on newer '
                            'versions of macOS).'),
    'startup_file_damaged': 'Some startup files could not be understood, so they are not shown.',
    'not_supported': 'This computer does not say what starts with it.',
}

# ----- the background programs -----
RUNNING = Plural('1 program is running in the background.', '{count} programs are running in the background.')
RUNNING_SHOWN = 'The {shown} that use the most memory are listed.'
RUNNING_NONE = 'This computer does not say which programs are running.'
RUNNING_HIDDEN = 'Some system programs did not report how much they use, so they are not fully counted.'

language.register(__name__)
