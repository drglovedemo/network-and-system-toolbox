"""Owner-facing texts of Disk health. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Disk health'

# ----- the page -----
CHECK = 'Check again'
WORKING = 'Asking the drives…'
FAILED = 'The drives could not be read. ({detail})'
FAILED_TITLE = 'The drives could not be read.'
FAILED_WHAT = 'Try again; if it keeps happening, restart the computer. ({detail})'
TRY_AGAIN = 'Try again'
HEADERS = {'status': 'Status', 'check': 'Check', 'result': 'Result', 'healthy': 'Healthy range',
           'where': 'Where it sits'}
NOT_SAVED = 'This check was not saved in the history. ({detail})'
CHECKED_AT = 'Checked: {time}.'

# ----- naming a drive -----
DRIVE_LETTERS = 'Drive {letters}'           # 'Drive C:' / 'Drive C:, D:'
DRIVE_UNNAMED = 'Drive {id}'
KINDS = {'nvme': 'NVMe SSD', 'ssd': 'SSD', 'hdd': 'Hard drive', 'other': 'Drive'}
EXTERNAL = 'external'

# ----- what the drive's numbers mean -----
GOOD = '{drive} looks healthy.'
OS_FAILING = 'The system says {drive} is failing: back it up now and plan to replace it.'
OS_WARNING = 'The system warns about {drive}: back it up and check it again soon.'
SMART_FAILED = '{drive} failed its own health check: back it up now and plan to replace it.'
FAILING_PARTS = '{drive} reports failing parts ({names}): back it up now.'
LOW_SPARE = ('{drive} is running out of spare space to replace worn-out cells ({spare} % left): back it up now and plan '
             'to replace it.')
DEGRADED = '{drive} says its reliability is degraded: back it up now and plan to replace it.'
READ_ONLY = '{drive} has switched itself to read-only to protect your files: copy them off it now.'
WAS_HOT = '{drive} says it has been too hot: check the cooling and the airflow around it.'
BACKUP_FAILED = '{drive} says its protection against power loss has failed: back it up.'
WORN_OUT = '{drive} has used {percent} % of its expected lifespan: back it up and plan to replace it.'
WEARING = '{drive} has used {percent} % of its expected lifespan: plan to replace it in the coming months.'
GROWING = ('{drive}: {what} went up from {before} to {now} since the last check on {date}: back it up now; the drive '
           'is getting worse.')
REALLOCATED = Plural('{drive} has 1 reallocated sector: back it up now.',
                     '{drive} has {count} reallocated sectors: back it up now.')
PENDING = Plural('{drive} has 1 sector it could not read and has not replaced yet: back it up now.',
                 '{drive} has {count} sectors it could not read and has not replaced yet: back it up now.')
UNREADABLE = Plural('{drive} has 1 sector it could not read at all: back it up now.',
                    '{drive} has {count} sectors it could not read at all: back it up now.')
MEDIA_ERRORS = Plural('{drive} has had 1 data error it could not fix: back it up and keep an eye on it.',
                      '{drive} has had {count} data errors it could not fix: back it up and keep an eye on it.')
HOT = '{drive} is very hot ({temperature}): check the cooling and the airflow around it.'
WARM = '{drive} runs hot ({temperature}): check the airflow around it.'
WHAT = {'reallocated': 'reallocated sectors', 'pending': 'sectors waiting to be replaced',
        'uncorrectable': 'unreadable sectors', 'media_errors': 'data errors'}

# Only the system's own flag could be read (a "Limited" badge with the reason).
LIMITED_HEALTHY = 'The system says {drive} is healthy. {reason}'
LIMITED_UNKNOWN = '{drive}: {reason}'
LIMITED_HEALTHY_SHORT = 'The system says {drive} is healthy.'
LIMITED_PART = '{drive} could only be checked in part.'
REASONS = {
    'needs_admin': ('More detail (bad sectors, wear) needs administrator rights, and the app never asks for them.'),
    'drive_no_details': 'The drive, or the USB case it is in, does not pass health numbers on.',
    'os_no_details': 'macOS gives no health details for this drive.',
    'needs_smartctl': ('More detail needs smartmontools: with Homebrew, type “brew install smartmontools” in Terminal, '
                       'then check again.'),
    'asleep': 'The drive was asleep and was not woken up to read it.',
    'not_supported': 'This computer does not say how healthy its drives are.',
}

# ----- the report rows of each drive -----
CHECKS = {'own': 'Drive’s own check', 'temperature': 'Temperature', 'used': 'Lifespan used', 'spare': 'Spare space',
          'sectors': 'Bad sectors', 'errors': 'Data errors'}
OWN_RESULTS = {'critical': 'Reports a problem', 'warning': 'Gives a warning', 'good': 'No warnings',
               'flag_ok': 'OK by the system’s flag', 'unknown': 'Not available'}
HEALTHY_OWN = 'no warnings'
HEALTHY_UNDER = 'under {value}'
HEALTHY_FROM = 'at least {value}'
HEALTHY_NONE = 'none'
NO_LIMIT = 'the drive gives no limit'
PERCENT = '{value} %'
SCALE_USED = '100 % used'
SCALE_SPARE = '100 %'

# ----- the numbers under each drive -----
TEMPERATURE = '{value} °C'
HOURS = Plural('on for 1 hour', 'on for {count} hours')
USED = '{value} % of expected lifespan used'
SPARE = '{value} % spare left'
MEDIA_ERROR_COUNT = Plural('1 data error', '{count} data errors')
UNSAFE = Plural('1 unsafe shutdown', '{count} unsafe shutdowns')
REALLOCATED_COUNT = Plural('1 reallocated sector', '{count} reallocated sectors')
PENDING_COUNT = Plural('1 sector waiting', '{count} sectors waiting')
UNREADABLE_COUNT = Plural('1 unreadable sector', '{count} unreadable sectors')
SOURCES = {'os': 'read by the system', 'smartctl': 'read by smartctl'}
SAVED = Plural('1 check saved since {date}', '{count} checks saved since {date}')
SEPARATOR = ' · '

# ----- the verdict -----
ALL_GOOD = Plural('The drive looks healthy.', 'All {count} drives look healthy.')
NO_PROBLEM_SOME_LIMITED = Plural('No problem found, but 1 drive could only be checked in part.',
                                 'No problem found, but {count} drives could only be checked in part.')
MORE = Plural('1 more thing needs a look.', '{count} more things need a look.')
NO_DRIVES = 'No drive answered.'

language.register(__name__)
