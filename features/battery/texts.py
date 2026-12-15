"""Owner-facing texts of Battery. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Battery'

# ----- the page -----
REFRESH = 'Refresh'
WORKING = 'Reading the battery…'
FAILED = 'The battery could not be read. ({detail})'
FAILED_TITLE = 'The battery could not be read.'
FAILED_WHAT = 'Try again; if it keeps happening, restart the computer. ({detail})'
TRY_AGAIN = 'Try again'
CHECKED_AT = 'Checked: {time}.'
HEADERS = {'status': 'Status', 'check': 'Check', 'result': 'Result', 'healthy': 'Healthy range',
           'where': 'Where it sits'}
AT_LEAST = 'at least {percent} %'

# ----- the verdict -----
NO_BATTERY = 'This computer has no battery.'
NO_BATTERY_NOTE = 'Battery health only applies to laptops: there is nothing to check on this computer.'
UNREADABLE = 'The battery could not be read.'
NOT_SAVED = 'Today’s reading was not saved in the history. ({detail})'
HEALTH_UNKNOWN = 'The battery’s health could not be read.'
HEALTHY = 'Battery is healthy: {percent} % of its original capacity.'
WORN = 'Battery is worn: it holds {percent} % of its original charge; consider replacing it.'
WORN_OUT = 'Battery is worn out: it holds only {percent} % of its original charge; replace it soon.'
OS_WORN = 'The system says the battery is worn: it holds {percent} % of its original charge.'
OS_SERVICE = 'The system recommends getting the battery serviced: it holds {percent} % of its original charge.'
OS_SERVICE_NO_NUMBER = 'The system recommends getting the battery serviced; consider replacing it.'
REASONS = {
    'not_supported': 'This computer does not say how much the battery held when it was new.',
    'needs_admin': ('This computer only lets administrators read the battery’s capacity, and the app never asks for '
                    'administrator rights.'),
}
UNREADABLE_REASONS = {
    'not_supported': 'This computer does not report its battery to apps.',
    'needs_admin': ('This computer only lets administrators read the battery, and the app never asks for administrator '
                    'rights.'),
}

# ----- the rows -----
NAMES = {'health': 'Health', 'cycles': 'Charge cycles', 'charge': 'Charge now', 'time': 'Time left'}
NOT_REPORTED = 'Not reported'
PERCENT = '{percent} %'
HOLDS = 'Holds {full} of the {design} {unit} it held when new.'
HOLDS_RELATIVE = 'Holds {full} of {design} (the battery gives only relative numbers).'
SYSTEM_SHOWS = 'The system itself shows {percent} %.'
SYSTEM_SAYS = {'normal': 'The system says its condition is normal.',
               'worn': 'The system says it is worn.',
               'service': 'The system recommends getting it serviced.'}
CYCLES_NOTE = ('One cycle is a full charge used up, in one go or in parts. Most laptop batteries are made for about '
               '300 to 1,000 cycles.')
CYCLES_UNKNOWN = 'This battery does not count its cycles.'
PLUGGED_CHARGING = 'Plugged in, charging.'
PLUGGED_NOT_CHARGING = 'Plugged in, not charging (the system may hold the charge below full to spare the battery).'
PLUGGED = 'Plugged in.'
ON_BATTERY = 'On battery.'
TIME_ESTIMATE = 'The system’s estimate at the current use.'
TIME_PLUGGED = 'No estimate while plugged in.'
TIME_NONE = 'No estimate yet.'
HOURS_MINUTES = '{hours} h {minutes} min'
MINUTES = Plural('{count} minute', '{count} minutes')

language.register(__name__)
