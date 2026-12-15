"""Owner-facing texts of Public IP and leak check. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Public IP'

# ----- the page -----
INTRO = ('Shows the address the internet sees you at, whether a VPN seems to be on, and whether your DNS questions go '
         'through it. Click Check: the app then asks Cloudflare (1.1.1.1) one question over a secure connection. '
         'Cloudflare sees your public IP address, the time and the program name “Health-Multitool”. Nothing is saved.')
CHECK = 'Check'
CANCEL = 'Cancel'
WORKING = 'Asking Cloudflare…'
FAILED = 'The check could not be run. ({detail})'
NAMES = {'ip': 'Public IP', 'vpn': 'VPN', 'dns': 'DNS questions'}
OK = 'Normal.'
NOT_READ = '–'

# ----- the rows -----
COUNTRY = 'Country: {country}'
WARP_ON = 'Cloudflare WARP is on'
VPN_ON = 'Seems on'
VPN_OFF = 'Seems off'
VPN_UNKNOWN = 'Cannot tell'
VPN_ON_DETAIL = 'Your internet traffic leaves through a VPN adapter.'
VPN_WARP_DETAIL = 'Cloudflare says your traffic goes through its WARP tunnel.'
VPN_OFF_DETAIL = ('Your internet traffic leaves through your normal connection. A VPN that carries only some of your '
                  'traffic cannot be seen by this check.')
VPN_UNKNOWN_DETAIL = 'This computer does not say which connection your internet traffic leaves through.'
DNS_THROUGH_VPN = 'Through the VPN'
DNS_OUTSIDE = 'Outside the VPN'
DNS_NO_VPN = 'No VPN is on'
DNS_UNSURE = 'Cannot tell'
SERVER_LINE = '{address}: {route}'
ROUTES = {
    'vpn': 'through the VPN',
    'normal': 'through your normal connection',
    'local': 'handled by a program on this computer',
    'unknown': 'this computer does not say',
}
NO_DNS = 'This computer has no DNS server set, so there is nothing to check.'
DNS_NEEDS_VPN_STATE = 'Without knowing whether a VPN is on, the DNS servers cannot be judged.'
DNS_WARP = 'WARP handles DNS inside its own software, which this check cannot see.'
DNS_UNSURE_WHY = ('A program on this computer or an address this computer cannot place handles some of your DNS '
                  'questions, so this check cannot tell where they go out.')
DNS_LEAK_SHORT = 'These questions leave through your normal connection, not through the VPN.'

# ----- why the public IP could not be read -----
FETCH_ERRORS = {
    'offline': 'Cloudflare could not be reached, so your public IP could not be read. Check that your internet works.',
    'timeout': 'Cloudflare did not answer in time, so your public IP could not be read. Check that your internet works.',
    'secure': ('The secure connection to Cloudflare failed, so your public IP could not be read. A wrong date or time '
               'on this computer, or a filter on the network, can cause this.'),
    'refused': 'Cloudflare refused the question, so your public IP could not be read.',
    'bad_answer': 'Cloudflare answered with something the app does not understand, so your public IP could not be read.',
}

# ----- verdicts -----
DNS_LEAK = Plural(
    'A VPN seems to be on, but this computer asks DNS server {servers} through your normal connection, not through the VPN. '
    'Your internet provider could see the names of the sites you visit (a DNS leak). Check the VPN’s DNS setting.',
    'A VPN seems to be on, but this computer asks DNS servers {servers} through your normal connection, not through the '
    'VPN. Your internet provider could see the names of the sites you visit (a DNS leak). Check the VPN’s DNS setting.')
SUMMARY_NO_VPN = 'No VPN seems to be on. The internet sees you at {ip}.'
SUMMARY_VPN_GOOD = 'A VPN seems to be on and your DNS questions go through it. The internet sees you at {ip}.'
SUMMARY_VPN_UNSURE = 'A VPN seems to be on, but this check cannot tell where your DNS questions go out. The internet sees you at {ip}.'
SUMMARY_UNKNOWN = 'This computer does not say whether a VPN is on. The internet sees you at {ip}.'

# ----- the page's states and its report table (redesign) -----
EMPTY_TITLE = 'Not checked yet'
TRY_AGAIN = 'Try again'
HEAD_STATUS = 'Status'
HEAD_CHECK = 'Check'
HEAD_RESULT = 'Result'
HEAD_DETAILS = 'Details'

language.register(__name__)
