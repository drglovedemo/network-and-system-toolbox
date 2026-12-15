"""Owner-facing texts of Traceroute. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Traceroute'

# ----- the page -----
INTRO = ('Follows the path your data takes to a site, one stop (hop) at a time, and shows where it slows down. '
         'Type a site or an address and click Trace. It only sends small test packets, like ping.')
NAME_LABEL = 'Site'
NAME_PLACEHOLDER = 'example.com'
TRACE = 'Trace'
CANCEL = 'Cancel'
WORKING = 'Tracing the path…'
HOP_WORKING = 'Checking hop {number}…'
EMPTY_NAME = 'Type a site first, like example.com.'
FAILED = 'The path could not be traced. ({detail})'
HEADER_HOP = 'Hop'
HEADER_ADDRESS = 'Address'
HEADER_DELAY = 'Delay'

# ----- the table -----
NO_ADDRESS = '–'
NO_ANSWER = 'no answer'
MS = '{ms} ms'
UNANSWERED = '{lost} of {sent} unanswered'
NOTES = {
    'router': 'Your router',
    'jump': 'The delay jumps here',
    'site': 'The site',
    'stop': 'The path stops here',
    'silent': 'Does not answer (normal)',
}

# ----- why the site could not be looked up -----
RESOLVE_ERRORS = {
    'nxdomain': 'The DNS server says “{name}” does not exist. Check the spelling.',
    'no_answer': '“{name}” has no IPv4 address, and this tool follows IPv4 paths only.',
    'ipv6': 'This tool follows IPv4 paths only: type a name or an IPv4 address like 192.0.2.1.',
    'timeout': 'No DNS server answered, so “{name}” could not be looked up. The DNS page can tell you more.',
    'refused': 'The DNS servers refused to look up “{name}”. The DNS page can tell you more.',
    'failed': '“{name}” could not be looked up (no network, or the name is not valid).',
}

# ----- why nothing could be sent -----
REASONS = {
    'no_ping': 'This computer does not let the app send test packets without administrator rights, so the path '
               'cannot be traced. The app never asks for administrator rights.',
    'not_supported': 'This computer has no way to trace a path.',
    'default': 'The path could not be traced on this computer.',
}

# ----- verdicts -----
NOT_CONNECTED = 'This computer is not connected to a network, so there is no path to follow. Check the Wi-Fi or the cable.'
NOTHING_ANSWERED = ('No hop along the way answered the test packets. Some networks block them on purpose, so this alone '
                    'does not mean the connection is down. If web sites open, nothing is wrong.')
HOME_SLOW = ('Your router takes {ms} ms to answer (a healthy home network is under 10 ms). The slowness is inside your '
             'home network: the Wi-Fi, the cable or the router itself.')
BLOCKED = 'The path stops at hop {number} ({address}): that router says it has no route onward to “{name}”.'
BLOCKED_HOME = 'It is your own router, so check the router and your internet connection.'
BLOCKED_BEYOND = 'It is beyond your router: your internet provider or a network farther along the way.'
PATH_GOOD = Plural('The path to “{name}” is healthy: 1 hop and {ms} ms to get there.',
                   'The path to “{name}” is healthy: {count} hops and {ms} ms to get there.')
QUIET = ('The path to “{name}” goes quiet after hop {number} ({address}). Many servers and networks ignore test '
         'packets on purpose, so this alone is not a problem. If the site opens, nothing is wrong.')
SLOW = 'The path to “{name}” is slow: {ms} ms to get there.'
SLOW_QUIET = 'The path to “{name}” is slow: {ms} ms at hop {number}, where it goes quiet (many servers ignore test packets).'
SLOW_LONG = 'The path to “{name}” is slow and long: {ms} ms after {number} hops, and the site was still not reached.'
TOO_LONG = ('The path to “{name}” is longer than {count} hops, so the trace stopped before reaching it. That can be '
            'normal for a far-away site.')
SLOW_GRADUAL = 'The delay adds up along the way, so no single hop is to blame.'
JUMP_AT = 'Most of the delay is added at hop {number} ({address}), where it jumps by {rise} ms.'
BEYOND_ROUTER = 'That is beyond your router: your internet provider or a network farther along the way.'
HOME_FINE = 'Your home network is fine ({ms} ms to the router).'

# ----- the page's states (redesign) -----
EMPTY_TITLE = 'No path traced yet'
TRY_AGAIN = 'Try again'

language.register(__name__)
