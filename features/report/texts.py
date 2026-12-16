"""Owner-facing texts of the Health report: the page and the report file itself (written in the app's language).
English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Health report'

# ----- the page -----
EXPORT = 'Export health report'
CANCEL = 'Cancel'
INTRO = ('Writes what this app knows about your computer into one file you can open in a browser, print or save as a '
         'PDF: the overview, network, DNS, internet speed, disk health, battery, storage, startup apps and the last '
         'benchmark. Anything not measured yet says so. Nothing is sent anywhere, and no test is run for it.')
HIDE = 'Hide IP addresses and device names'
HIDE_ON = ('The file will not contain IP addresses, hardware addresses or this computer’s name, so it is safer to share.')
HIDE_OFF = ('The file will show your router and DNS addresses and this computer’s name. Your Windows or Mac user name '
            'and folders are never in it.')
WORKING = 'Writing the report…'
READING = 'Reading {name}…'
CANCELLED_NOTE = 'Export canceled. No file was written.'
ERROR_TITLE = 'The report could not be written.'
ERROR_WHAT = 'Try again; if it keeps happening, check that the disk has free space. ({detail})'
SAVED = 'Report saved as {name}.'
OPEN_REPORT = 'Open the report'
SHOW_IN_FOLDER = 'Show in folder'
OPEN_FAILED = 'The report could not be opened from here. Open the file from its folder.'
IN_THE_FILE = 'What is in the file'
SECTION_HEADERS = {'status': 'Status', 'section': 'Section', 'says': 'What it says', 'healthy': '', 'where': ''}
HIDDEN_SHOWN_ON = 'IP addresses and device names are hidden in this file.'
HIDDEN_SHOWN_OFF = 'This file shows addresses and the computer’s name.'

# ----- the file -----
DOC_TITLE = 'Health report'
GENERATED = 'Made on {when} by Health Multitool'
APP_VERSION = 'App version'
SYSTEM = 'System'
PROCESSORS = 'Processors'
MEMORY_TOTAL = 'Memory'
COMPUTER_NAME = 'Computer name'
OS_NAMES = {'windows': 'Windows', 'mac': 'macOS', 'other': 'Other'}
TABLE_HEADS = {'status': 'Status', 'check': 'Check', 'result': 'Result', 'notes': 'Notes'}
HEALTHY_RANGE = 'Healthy: {range}.'
NOT_MEASURED = 'Not measured'
HIDDEN = 'Hidden'
HIDDEN_ADDRESS = '[hidden address]'
HIDDEN_HARDWARE = '[hidden hardware address]'
HIDDEN_NAME = '[hidden name]'
USER_WORD = '[user]'
FOLDER_WORD = '[user folder]'
FOOTER_HIDDEN = ('IP addresses, hardware addresses and device names were hidden when this file was made. Your user '
                 'name and folders are never included.')
FOOTER_SHOWN = ('This file shows your router and DNS addresses and the computer’s name. Check it before you share it. '
                'Your user name and folders are never included.')
PRINT_HINT = 'To make a PDF, open this file in a browser and choose Print, then Save as PDF.'

ALL_FINE = 'Nothing needs a look in what was measured.'
NEED_A_LOOK = Plural('{count} section needs a look: {names}.', '{count} sections need a look: {names}.')
NOTHING_MEASURED = 'Nothing could be measured.'
MEASURED_OF = '{measured} of {total} sections were measured.'
NOT_MEASURED_LIST = 'Not measured: {names}.'

SECTIONS = {'overview': 'Overview', 'network': 'Network', 'dns': 'DNS', 'speed': 'Internet speed',
            'disk_health': 'Disk health', 'battery': 'Battery', 'storage': 'Storage', 'startup_apps': 'Startup apps',
            'benchmark': 'Benchmark'}
NOT_MEASURED_WHY = {
    'overview': 'The overview could not be read.',
    'network': 'The network could not be read.',
    'dns': 'The DNS servers could not be read.',
    'speed': 'No speed test is saved yet. Run one in the Speed test tool.',
    'disk_health': 'The drives’ health could not be read.',
    'battery': 'The battery could not be read.',
    'storage': 'The drives could not be read.',
    'startup_apps': 'The startup apps could not be read.',
    'benchmark': 'No benchmark has been run yet. Run one in the Benchmark tool.',
}
COULD_NOT_READ = 'This part could not be read. ({detail})'
NO_SPEED_YET = NOT_MEASURED_WHY['speed']
NO_BENCHMARK_YET = NOT_MEASURED_WHY['benchmark']
LATEST = 'Latest: {when}'
LIMITED_NOTE = 'Limited'
NOT_FOUND_NOW = 'Not found'
DRIVE_N = 'Drive {n}'
DRIVE_VALUE = '{free} free of {total} ({percent}% free)'
STORAGE_OK = 'Every drive has plenty of free space.'

CONNECTION = 'Connection'
CONNECTION_KINDS = {'wifi': 'Wi-Fi', 'wired': 'Cable', 'other': 'Other (a VPN, a mobile modem…)',
                    'unknown': 'Not known'}
ROUTER_ADDRESS = 'Router address'
WIFI_SIGNAL = 'Wi-Fi signal'
LATENCY_NAMES = {'router': 'Delay to your router', 'public': 'Delay to the internet'}
NO_LATENCY = 'The Latency monitor saved nothing in the last 24 hours.'
LATENCY_VALUE = '{delay} on average, {loss} lost'
LATENCY_NOTE = 'From {minutes} saved minutes of the last {hours} hours.'
NETWORK_HEADLINE_OK = 'The network looks fine in what was measured.'
NETWORK_HEADLINE_BAD = 'The network has a problem in what was measured.'
NO_DNS_SERVERS = 'This computer has no DNS server set, which usually means it is not connected.'
DNS_SERVER_N = 'DNS server {n}'
DNS_COMPARISON = 'Server comparison'
DNS_COMPARISON_WHY = 'Only done when you press Compare in the DNS tool; nothing is saved from it.'
DNS_COUNT = Plural('{count} DNS server is set.', '{count} DNS servers are set.')
SPEED_SAVED = 'Tests saved'
SPEED_SAVED_VALUE = '{count}'

STARTUP_COUNT = 'Programs that start with the computer'
STARTUP_COUNT_VALUE = '{on} on, out of {total} listed'
AND_MORE = '{count} more'
RUNNING_PREFIX = 'Running: {name}'
WHY = 'Why'

language.register(__name__)
