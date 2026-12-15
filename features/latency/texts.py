"""Owner-facing texts of the Latency monitor. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language

TITLE = 'Latency'

# ----- the verdict at the top (which side is bad) -----
MEASURING = 'Measuring…'
SAMPLE_FAILED = 'The pings could not be sent just now. Trying again every second. ({detail})'
ALL_GOOD = 'Your connection is steady: the router answers in {router} ms and the internet in {internet} ms.'
ROUTER_DOWN = ('Your computer cannot reach your router. Check that the router is on and that your Wi-Fi or cable is '
               'connected.')
ROUTER_BAD = ('The problem is in your home network: on the way to your router, {detail}. Try moving closer to the '
              'router, using a cable, or restarting the router.')
INTERNET_DOWN = ('Your home network works, but the internet does not answer. The problem is beyond your router, in '
                 'the connection to your internet provider. Restart the router; if it stays like this, contact your '
                 'provider.')
INTERNET_BAD = ('Your home network is fine, but on the way to the internet, {detail}. The problem is beyond your '
                'router: your internet provider or the route to the server.')
UNSURE_DOWN = ('The internet does not answer, and the router could not be checked. Make sure this computer is '
               'connected to your Wi-Fi or a cable and that your router is on.')
UNSURE_BAD = ('On the way to the internet, {detail}. The router could not be checked, so the app cannot tell whether '
              'your home network or your internet provider is the cause.')
UNSURE_GOOD = 'The internet answers in {ms} ms. The router could not be checked, so the home network was not tested.'
DETAIL_LOSS = '{percent} % of the pings are lost'
DETAIL_SLOW = 'pings take {ms} ms'
DETAIL_AND = '{first}, and {second}'

# ----- the two rows -----
ROUTER_NAME = 'Your router'
PUBLIC_NAME = 'The internet'
NO_ADDRESS = 'not found'
NOT_READ = '–'
MS = '{ms} ms'
NO_ANSWER = 'no answer'
VALUE = 'Now {latest} · average {average} ms · {loss} % lost'
VALUE_NONE = 'Now {latest} · {loss} % lost'
OK = 'Normal.'
ROW_DOWN = 'None of the last pings were answered.'
ROUTER_SILENT = ('The router does not answer pings. Many routers do not, and the internet works, so this is not a '
                 'problem.')

# ----- the timeline -----
RANGES = {'60': 'Last minute', '300': 'Last 5 minutes', '3600': 'Last hour'}
RANGE_LABEL = 'Show'
DELAY_AXIS = 'Delay (ms)'
AGO_SECONDS = 'Seconds (0 = now)'
AGO_MINUTES = 'Minutes (0 = now)'
LEGEND_ROUTER = 'Router'
LEGEND_PUBLIC = 'Internet'
LEGEND_LOST = 'Lost pings are marked below the line: the upper mark is for the router, the lower one for the internet.'
CONNECTION = 'Connection: {kind}'
CONNECTION_KINDS = {'wifi': 'Wi-Fi', 'wired': 'cable', 'other': 'other (VPN or mobile data)', 'unknown': 'unknown'}
HISTORY_NOTE = 'While this page is open, one summary per minute is saved to the history.'

# ----- why something can't be checked ("Limited"), one per core.platform reason code -----
REASONS = {
    'no_gateway': 'No router found: this computer is not connected to a network, or a VPN hides it.',
    'no_ping': 'This computer does not let the app send pings.',
    'not_supported': 'Not available on this computer.',
}

# ----- Settings: the targets -----
SETTINGS_TITLE = 'Latency monitor'
TARGET_ROUTER = 'Router address'
TARGET_ROUTER_HINT = 'Leave it empty to use the router this computer uses.'
TARGET_PUBLIC = 'Public server'
TARGET_PUBLIC_HINT = 'An IPv4 address, like 1.1.1.1 (Cloudflare) or 8.8.8.8 (Google).'
STANDARD_TARGETS = 'Use the standard addresses'
SAVED = 'Saved. The monitor uses it from the next ping.'
INVALID = '“{text}” is not an IPv4 address: four numbers from 0 to 255 with dots, like 192.168.1.1.'

language.register(__name__)
