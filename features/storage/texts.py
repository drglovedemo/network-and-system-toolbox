"""Owner-facing texts of the Storage explorer. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Storage'

# ----- the page -----
PICK_LABEL = 'Place to scan'
CHOOSE_FOLDER = 'Choose a folder…'
CHOOSE_TITLE = 'Choose a folder to scan'
CHOSEN_FOLDER = 'Folder: {path}'
DRIVE_ENTRY = '{name} ({total}, {percent}% full)'
SCAN = 'Scan'
SCAN_PLACE = 'Scan drive {place}'          # the empty page's button, e.g. 'Scan drive C:'
SCAN_FOLDER = 'Scan this folder'
TRY_AGAIN = 'Try again'
CANCEL = 'Cancel'
UP = 'Up one level'
OPEN = 'Open'
SHOW_IN = 'Show in {manager}'
MANAGERS = {'windows': 'File Explorer', 'mac': 'Finder', 'other': 'the file manager'}
SCANNING = 'Scanning…'
PROGRESS = Plural('Scanned 1 folder · {size} so far', 'Scanned {count:,} folders · {size} so far')
FAILED_TITLE = 'The scan could not finish.'
FAILED_HELP = '{detail} Check that the place still exists and that you may open it, then try again.'
CANNOT_OPEN = 'The app could not open {path}.'
EMPTY_TITLE = 'Nothing scanned yet'
EMPTY_TEXT = ('Scan a drive or a folder to see what takes up the most space. It only reads; a whole drive can take '
              'a few minutes, and you can cancel.')
EMPTY_FOLDER = 'Nothing is in this folder.'
CANCELLED_NOTE = 'The scan was canceled. Nothing was kept.'
HEADERS = {'name': 'Name', 'type': 'Type', 'size': 'Size', 'percent': '% of this folder', 'items': 'Items'}
FOLDER_TYPE = 'Folder'
FILE_TYPE = 'File'
SMALLER_FILES = Plural('1 smaller file', '{count:,} smaller files')
NOT_READ = '(could not be read)'
REVEAL_FAILED = 'Could not show it: {reason}'
REVEAL_REASONS = {
    'not_found': 'it is not there any more.',
    'not_supported': 'this computer could not start its file manager.',
}
PLACE = 'Now in:'                       # before the path of the folder being shown

# ----- the verdict and the numbers under it -----
DRIVE_FULL = 'Drive {drive} is {percent}% full.'
FOLDER_TAKES = '{name} takes {size}.'
BIGGEST_FOLDER = 'The biggest folder here is {name} ({size}).'
BIGGEST_FILE = 'The biggest file here is {name} ({size}).'
NOTHING_HERE = 'There is nothing in it.'
PLACE_NUMBERS = Plural('Here: {size} in 1 file or folder', 'Here: {size} in {count:,} files and folders')
DRIVE_NUMBERS = 'drive: {used} used of {total}, {free} free'
SIZES_ALLOCATED = 'sizes are the space the files take on disk'
SIZES_FILE = 'sizes are the files’ own sizes (the space they take on disk can be a little higher)'
UNREADABLE = Plural('1 folder or file could not be read (no permission), so its size is missing.',
                    '{count} folders or files could not be read (no permission), so their sizes are missing.')
SKIPPED = Plural('1 shortcut or other drive was skipped, so nothing is counted twice.',
                 '{count} shortcuts or other drives were skipped, so nothing is counted twice.')

# ----- the drive row under the verdict (only when a whole drive was scanned and its top is shown) -----
REPORT_HEADERS = {'status': 'Status', 'check': 'Check', 'result': 'Result', 'range': 'Healthy range',
                  'where': 'Where it sits'}
DRIVE_CHECK = 'Drive {drive}'
DRIVE_USED = '{used} used of {total}'
DRIVE_HEALTHY = 'under {limit} % full'
DRIVE_SCALE_HIGH = '100 % full'
DRIVE_VALUE = '{percent} % full'
DRIVE_REASON = 'The system needs free room for updates and temporary files.'

PERCENT = '{value}%'                       # English writes no space; Spanish (Mexico) does
UNDER_ONE_PERCENT = '< 1%'

language.register(__name__)
