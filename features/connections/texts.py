"""Owner-facing texts of Connections. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Connections'

# ----- the page -----
INTRO = ('Shows which programs on this computer use the network: the connections they have open and the ports they wait '
         'on. It only reads; it changes nothing and saves nothing.')
REFRESH = 'Refresh'
WORKING = 'Reading…'
FILTER_PLACEHOLDER = 'Filter by program, port or address'
FAILED = 'The connections could not be read. ({detail})'
HEADERS = {'program': 'Program', 'type': 'Type', 'port': 'Port', 'state': 'State', 'details': 'Details'}
UNKNOWN_PROGRAM = 'Unknown program'
COPIES = '{program} (×{count})'
NO_MATCH = 'Nothing matches what you typed.'

# ----- the rows -----
STATES = {'listening': 'Listening', 'connected': 'Connected', 'connecting': 'Connecting', 'closing': 'Closing',
          'open': 'Open'}
GOES_TO = '{address} · {where}'
REACHABLE_BY = 'reachable by: {who}'
WHERE = {'this_computer': 'this computer', 'network': 'your network', 'internet': 'the internet'}
REACH = {'this_computer': 'only this computer', 'anyone': 'anyone on your network', 'network': 'your network',
         'internet': 'the internet'}

# ----- the verdict -----
SUMMARY = Plural('1 program uses the network: {connected} active connections, {listening} listening, {open} open UDP ports.',
                 '{count} programs use the network: {connected} active connections, {listening} listening, {open} open UDP '
                 'ports.')
NOTHING = 'No program uses the network at the moment.'
REASONS = {
    'needs_admin': ('Some programs are not shown: this computer only lets administrators see the connections of the '
                    'system’s own programs and of other people’s, and the app never asks for administrator rights.'),
    'not_supported': 'This computer does not say which programs use the network.',
}

# ----- the page's states (redesign) -----
TRY_AGAIN = 'Try again'

language.register(__name__)
