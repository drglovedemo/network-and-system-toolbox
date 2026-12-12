"""Owner-facing texts of the Speed test. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language

TITLE = 'Speed test'
JOB_TITLE = 'Speed test'
AND = 'and'

# ----- what the connection is good for (verdict) -----
ACTIVITY_NAMES = {
    'browsing': 'browsing and email',
    'video': 'HD video',
    'calls': 'video calls',
    'games': 'online games',
    'uhd': '4K video',
}
FINE_FOR_ALL = 'Your connection is fine for {good}.'
FINE_BUT = 'Your connection is fine for {good}, but not for {bad}.'
TOO_SLOW = 'Your connection is too slow, even for browsing and email. Restart your router; if it stays this slow, contact your internet provider.'
DETAIL = '{activity}: {problems}.'
SHORT_DOWNLOAD = 'download is {have} Mbps, it needs {need}'
SHORT_UPLOAD = 'upload is {have} Mbps, it needs {need}'
SHORT_PING = 'ping is {have} ms, it should be under {need}'
SHORT_JITTER = 'jitter is {have} ms, it should be under {need}'

# ----- running a test -----
NOT_INSTALLED = 'The speed test needs the helper program librespeed-cli, which is not installed yet.'
CHOOSING_SERVER = 'Choosing the nearest server…'
PHASE_MESSAGES = {'ping': 'Measuring delay…', 'download': 'Measuring download…', 'upload': 'Measuring upload…'}
PROGRESS_MESSAGES = {'ping': 'Measuring delay…', 'download': 'Measuring download… {speed} Mbps',
                     'upload': 'Measuring upload… {speed} Mbps'}
NOTHING_MEASURED = 'The test finished but measured nothing. Check that you are connected to the internet and try again.'
UNKNOWN_SERVER = 'unknown server'
NO_DETAIL = 'the program stopped with code {code}'
TEST_FAILED = ('The speed test could not finish. Check that you are connected to the internet and try again. '
               '({detail})')
LIST_FAILED = 'The server list could not be loaded. Check that you are connected to the internet. ({detail})'
TEST_CANCELLED = 'Test cancelled. Nothing was saved.'

# ----- the page -----
START = 'Start test'
CANCEL = 'Cancel'
NO_TEST_YET = 'No test yet. A test takes about 45 seconds and uses your whole connection while it runs.'
SAVE_FAILED = 'The result could not be saved to the history. {detail}'
LIMITED_TITLE = 'The speed test is not available yet'
ROW_DOWNLOAD = 'Download'
ROW_UPLOAD = 'Upload'
ROW_PING = 'Ping'
ROW_JITTER = 'Jitter'
ROW_SERVER = 'Server'
ROW_CONNECTION = 'Connection'
ROW_WHEN = 'Tested'
MBPS = '{value} Mbps'
MS = '{value} ms'
NOT_MEASURED = '–'
CONNECTION_KINDS = {'wifi': 'Wi-Fi', 'wired': 'cable', 'other': 'other (VPN or mobile)', 'unknown': 'unknown'}
UNDER_REPORT_NOTE = ('On fast connections (about 400 Mbps and up) this test can show around 10 % less than a '
                     'browser test on the same server: the test servers and the program have limits of their own. If '
                     'the result is clearly below what your internet provider promises, compare with another server '
                     '(Settings → Speed test) or with your provider’s own test.')

# ----- the history chart -----
HISTORY_HEADING = 'History'
METRICS = {'speed': 'Download and upload', 'delay': 'Ping and jitter'}
METRIC_LABEL = 'Show'
RANGES = {'30': 'Last 30 days', '90': 'Last 90 days', '365': 'Last year', 'all': 'Everything'}
RANGE_LABEL = 'Period'
AXIS_SPEED = 'Speed (Mbps)'
AXIS_DELAY = 'Delay (ms)'
LEGEND_DOWNLOAD = 'Download'
LEGEND_UPLOAD = 'Upload'
LEGEND_PING = 'Ping'
LEGEND_JITTER = 'Jitter'
NO_HISTORY = 'No tests in this period yet.'
SUMMARY = '{count} tests in this period. Typical: download {download} Mbps, upload {upload} Mbps, ping {ping} ms.'
SUMMARY_ONE = '1 test in this period.'
HISTORY_FAILED = 'The history could not be read. ({detail})'

# ----- Settings -----
SETTINGS_TITLE = 'Speed test'
SERVER_LABEL = 'Test server'
SERVER_AUTO = 'Automatic (the nearest one)'
SERVER_SAVED = '{name} (saved)'
GET_LIST = 'Get the server list'
LIST_HINT = ('Leave it on Automatic unless a test looks wrong. The list comes from librespeed.org and is only loaded '
             'when you click the button.')
LISTING = 'Getting the server list…'
LIST_DONE = '{count} servers found.'
LIST_JOB = 'Server list'
SERVER_CHOSEN = 'Saved. The next test uses {name}.'
SERVER_AUTOMATIC = 'Saved. The next test picks the nearest server.'

language.register(__name__)
