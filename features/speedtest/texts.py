"""Owner-facing texts of the Speed test. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language

TITLE = 'Speed test'
JOB_TITLE = 'Speed test'

# ----- what the connection is good for (verdict) -----

# ----- running a test -----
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
ROW_PING = 'Ping (delay)'
ROW_JITTER = 'Jitter (delay variation)'
ROW_SERVER = 'Server'
ROW_CONNECTION = 'Connection'
ROW_WHEN = 'Tested on'
MBPS = '{value} Mbps'
MS = '{value} ms'
NOT_MEASURED = '–'
CONNECTION_KINDS = {'wifi': 'Wi-Fi', 'wired': 'cable', 'other': 'other (VPN or mobile data)', 'unknown': 'unknown'}
UNDER_REPORT_NOTE = ('On fast connections (about 400 Mbps and up) this test can show around 10 % less than a '
                     'browser test on the same server: the test servers and the program have limits of their own. If '
                     'the result is clearly below what your internet provider promises, compare with another server '
                     '(Settings → Speed test) or with your provider’s own test.')

# ----- the page: report table, states -----
TABLE_HEAD = {'status': 'Status', 'check': 'Check',
              'result': 'Result', 'healthy': 'Healthy range', 'where': 'Where it sits'}
CHECKING = 'Testing…'
HEALTHY_INLINE = 'Healthy: {range}'
HEALTHY_AT_LEAST = 'at least {value}'
HEALTHY_UNDER = 'under {value}'
SCALE_TOP = '{value}+ Mbps'
NOT_ENOUGH = 'Not good enough for {things}.'
META = 'Tested {when} · server {server} · {connection}'
EMPTY_TITLE = 'No speed test yet'
RUNNING_TITLE = 'Testing your connection…'
ERROR_TITLE = 'The speed test did not finish.'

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
