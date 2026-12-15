"""Owner-facing texts of Home devices. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Home devices'

# ----- the page -----
INTRO = ('Lists the devices on your home network right now. Scan says hello to each address of your home network (up '
         'to 254) and lists who answers. It only looks: it changes nothing and saves nothing.')
SCAN = 'Scan'
CANCEL = 'Cancel'
WORKING = 'Looking around your home network…'
FAILED = 'The scan could not finish. ({detail})'
HEADERS = {'name': 'Name', 'address': 'Address', 'hardware': 'Hardware address', 'note': 'Note'}

# ----- progress -----
STAGE_NETWORK = 'Finding your home network…'
STAGE_HELLO = 'Saying hello to each address…'
STAGE_LISTEN = 'Waiting for answers…'
STAGE_NAMES = 'Looking up names…'

# ----- the rows -----
NO_NAME = 'No name'
NO_HARDWARE = '–'
ROLES = {'this_computer': 'This computer', 'router': 'Your router'}
PRIVATE_HARDWARE = 'Private hardware address (phones, tablets and laptops use one for privacy)'

# ----- the verdict -----
FOUND = Plural('1 device found on your home network.', '{count} devices found on your home network.')
NOTE_ASLEEP = 'Devices that are asleep or switched off don’t show up, and not every device has a name.'
NOTE_CAPPED = ('Your home network is bigger than usual, so only the 254 addresses around this computer ({network}) '
               'were checked.')
REASONS = {
    'no_gateway': 'Couldn’t look around: you’re not on a home network right now.',
    'no_home_network': 'Couldn’t look around: this computer isn’t directly on a home network.',
    'not_private': 'Couldn’t look around: this network doesn’t use home addresses.',
    'local_network': 'Couldn’t look around: your Mac isn’t letting the app talk to devices on your network.',
    'not_supported': 'Couldn’t look around: this computer doesn’t share its list of nearby devices.',
}
HELP = {                        # said under the verdict, when there is something more to say
    'no_gateway': 'This computer has no router at the moment. Connect to your Wi-Fi or plug in the cable, then scan again.',
    'no_home_network': 'It reaches its router through a VPN or another tunnel. Turn the VPN off to scan your home network.',
    'not_private': ('Home networks use addresses that start with 10., 172.16–31. or 192.168. The app only looks at home '
                    'networks.'),
    'local_network': 'Allow it in System Settings → Privacy & Security → Local Network, then click Scan again.',
    'not_supported': '',
}

language.register(__name__)
