"""Owner-facing texts of the Wi-Fi tool. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Wi-Fi'

# ----- the page -----
INTRO = ('How good your Wi-Fi link is and how crowded its channel is. The signal is read every 5 seconds while this '
         'page is open. Scan looks for the Wi-Fi networks around you once, only when you click it, and counts them '
         'per channel. Network names and hardware addresses are never read, and nothing is saved.')
SCAN = 'Scan'
SCANNING = 'Looking for nearby Wi-Fi networks…'
SCAN_FAILED = 'The scan could not be run. ({detail})'
READ_FAILED = 'The Wi-Fi link could not be read. ({detail})'
SCAN_OUTDATED = 'Your Wi-Fi moved to another channel since the last scan. Click Scan again to check it.'
NAMES = {'signal': 'Signal', 'channel': 'Channel', 'rate': 'Link speed', 'nearby': 'Networks nearby'}
WHAT_TO_DO = 'What to do: {advice}'
CHANNELS_HEADING = 'Channels nearby'
HEADERS = {'band': 'Band', 'channel': 'Channel', 'others': 'Other networks', 'strongest': 'Strongest', 'note': ''}
YOUR_CHANNEL = 'Your channel'
YOUR_CHANNEL_OWN = Plural('Your channel (+{count} network of your own router, not counted)',
                          'Your channel (+{count} networks of your own router, not counted)')
OVERLAPS_YOURS = 'Overlaps yours'
BEFORE_SCAN = ('Click Scan to see which channels the Wi-Fi networks around you use. It takes about 5 seconds and '
               'changes nothing.')
NOTHING_HEARD = 'No other Wi-Fi networks were heard.'
NOT_READ = '–'
SEE_ABOVE = 'Not available (see above).'

# ----- why something could not be read -----
REASONS = {
    'no_wifi': 'Wi-Fi is turned off or not connected, or this computer has no Wi-Fi adapter.',
    'wifi_location': ('Your computer only shows Wi-Fi details to apps allowed to use your location. To allow it, '
                      'open {where}. The app never changes this setting itself.'),
    'not_supported': 'This computer does not report Wi-Fi details to apps.',
}
LOCATION_WHERE = {
    'windows': 'Settings → Privacy & security → Location and turn on “Let desktop apps access your location”',
    'other': 'your system’s privacy settings and allow location for this app',
}
LOCATION_MAC = ('macOS hides some Wi-Fi details from this app, so nearby channels may not be listed. If Health '
                'Multitool appears in System Settings → Privacy & Security → Location Services, turn it on there. The '
                'app never changes this setting itself.')

# ----- the rows -----
PERCENT = '{signal} %'
DBM = '{rssi} dBm'
SIGNAL_SCALE = 'weak below 40 % (about -80 dBm)'
SIGNAL_GOOD = 'Good signal.'
SIGNAL_WEAK_SHORT = 'Weak signal.'
SIGNAL_VERY_WEAK_SHORT = 'Very weak signal.'
SIGNAL_NOT_REPORTED = 'The Wi-Fi adapter does not report the signal strength.'
BAND = '{band} GHz'
BAND_UNKNOWN = 'band not known'
SCAN_TO_CHECK = 'Scan to see how crowded it is'
SCAN_LIMITED = 'The scan could not see nearby networks. {reason}'
SHARED = Plural('{count} other network shares it', '{count} other networks share it')
SHARED_2_4 = Plural('{count} other network shares or overlaps it', '{count} other networks share or overlap it')
QUIET_SHORT = 'Quiet enough.'
CROWDED_SHORT = 'Crowded.'
MBPS = '{rate} Mbps'
RATE_DETAIL = 'between this computer and the router, not your internet speed'
BAND_COUNT = '{count} on {band} GHz'
NONE_HEARD = 'none heard'
STRENGTH = '{rssi} dBm ({signal} %)'

# ----- verdicts -----
NOT_ON_WIFI = ('This computer is not using Wi-Fi right now (a cable, or Wi-Fi is off), so there is no Wi-Fi link to '
               'check.')
GOOD_SIGNAL = 'Your Wi-Fi signal is good ({signal} %). Click Scan to check how crowded your channel is.'
GOOD_SIGNAL_UNCHECKED = ('Your Wi-Fi signal is good ({signal} %). How crowded your channel is could not be checked '
                         '(see Channel below).')
ALL_GOOD = 'Your Wi-Fi signal is good ({signal} %) and your channel is not crowded.'
WEAK = 'Your Wi-Fi signal is weak ({signal} %). The connection can slow down or drop.'
VERY_WEAK = 'Your Wi-Fi signal is very weak ({signal} %). The connection will be slow and unreliable.'
CROWDED = Plural(
    'Your channel is crowded. {count} other network shares channel {channel} ({band}), so they take turns and '
    'everything slows down.',
    'Your channel is crowded. {count} other networks share channel {channel} ({band}) or overlap it, so they take '
    'turns and everything slows down.')
ALSO_CROWDED = 'Your channel is also crowded (see Channel below).'
ADVICE_SIGNAL = ('Move closer to the router, or away from thick walls, metal and the microwave. A Wi-Fi extender or '
                 'a cable helps where the router is far.')
ADVICE_CROWDED_2_4 = ('If your router and this computer offer 5 GHz, use it: it is usually much quieter. Otherwise '
                      'set the router to channel {channel} in its settings: fewer networks use it.')
ADVICE_CROWDED_2_4_ANY = ('If your router and this computer offer 5 GHz, use it: it is usually much quieter. The '
                          '2.4 GHz channels around you are all busy.')
ADVICE_CROWDED = 'In the router’s settings, try channel {channel}: fewer networks use it.'
ADVICE_CROWDED_ANY = ('The other channels around you are just as busy. Being closer to the router helps most, '
                      'because a strong signal gets through the crowd faster.')

# ----- the page's states and its report table (redesign) -----
READING = 'Reading your Wi-Fi link…'
TRY_AGAIN = 'Try again'
HEAD_STATUS = 'Status'
HEAD_READING = 'Reading'
HEAD_RESULT = 'Result'
HEAD_RANGE = 'Healthy range'
HEAD_DETAILS = 'Details'
HEALTHY_SIGNAL = '{signal} % or more'
HEAD_WHERE = 'Where it sits'

language.register(__name__)
