"""Owner-facing texts of the slow-internet wizard. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language

TITLE = 'Slow internet'
JOB_TITLE = 'Slow-internet check'
START = 'Why is my internet slow?'
AGAIN = 'Check again'
CANCEL = 'Cancel'
INTRO = ('Checks your connection step by step and stops at the first problem it finds: the connection, your router, '
         'the internet beyond it, DNS, then a speed test compared with your earlier ones. It takes about a minute; the '
         'speed test uses your whole connection for about 45 seconds. Nothing on your computer is changed.')
CANCELLED = 'Check cancelled. Nothing was changed or saved.'
FAILED = 'The check could not finish. {detail}'
WHAT_TO_DO = 'What to do'

# ----- the checklist -----
STEP_NAMES = {'link': 'Connection', 'wifi': 'Wi-Fi signal', 'router': 'Your router', 'internet': 'The internet',
              'dns': 'DNS', 'speed': 'Speed'}
WAITING = 'Waiting'
CHECKING = 'Checking…'
NOT_CHECKED = 'Not checked'
SKIPPED = 'Not needed: the problem was found above.'
STEP_MESSAGES = {'link': 'Checking the connection…', 'router': 'Pinging your router ({address})…',
                 'internet': 'Pinging the internet ({address})…', 'dns': 'Asking DNS servers…',
                 'speed': 'Starting a speed test…'}
VALUE_JOIN = ' · '

# ----- why something could not be checked (core.platform reason codes) -----
REASONS = {
    'no_gateway': 'This computer knows no router address (common with a VPN), so only the internet is checked.',
    'not_supported': 'This computer does not say this.',
    'no_ping': ('This computer does not let the app send pings without administrator rights, so this could not be '
                'checked.'),
    'no_wifi': 'The Wi-Fi adapter did not report a connection.',
    'wifi_location': ('Your computer only shows Wi-Fi details to apps allowed to use your location, and this app '
                      'does not ask for it. The other checks still work.'),
}

# ----- 1. the connection -----
CONNECTED = {'wifi': 'Connected by Wi-Fi.', 'wired': 'Connected by cable.',
             'other': 'Connected through a VPN, a mobile modem or another kind of adapter.',
             'unknown': 'Connected (the kind of connection is not known).'}
ROUTER_AT = 'Router {address}'
NO_ROUTER_ADDRESS = 'No router address'
NOT_CONNECTED_ROW = 'Not connected to any network.'
LINK_UNKNOWN = 'Could not tell whether this computer is connected. {reason}'

# ----- 1b. the Wi-Fi signal (only on Wi-Fi; the network's name is never shown or saved) -----
WIFI_GOOD = 'Good signal.'
WIFI_WEAK = 'Weak signal: the connection can slow down or drop.'
WIFI_VERY_WEAK = 'Very weak signal: the connection will be slow and unreliable.'
WIFI_NO_SIGNAL = 'The signal strength is not reported.'
WIFI_SIGNAL = 'Signal {signal} %'
WIFI_DBM = '{rssi} dBm'
WIFI_RATE = 'link speed {rate} Mbps'

# ----- 2 and 3. pings to the router and the internet -----
PING_GOOD = 'Answers quickly, nothing lost.'
PING_VALUE = 'Average {average} ms · {lost} of {sent} pings lost'
PING_VALUE_NONE = 'No answer · {lost} of {sent} pings lost'
NO_ANSWER = 'Does not answer.'
DETAIL_LOSS = '{percent} % of pings are lost'
DETAIL_SLOW = 'pings take {ms} ms on average'
DETAIL_AND = '{first} and {second}'
ROUTER_SILENT = 'Does not answer pings. Many routers ignore them, so this alone is not a problem.'
ROUTER_SILENT_TYPED = ('Does not answer pings. Many routers ignore them, but you typed this address in Settings → '
                       'Latency monitor: check that it is your router’s.')

# ----- 4. DNS -----
DNS_ROWS = {
    'good': 'Answers quickly and agrees with public servers.',
    'public_only': 'Public servers answer; your computer’s own DNS servers are not known.',
    'system_down': 'Your DNS does not answer.',
    'system_slow': 'Slow: a public server is much faster.',
    'system_different': 'Gives different answers than public servers.',
    'slow_everywhere': 'Every DNS server answers slowly.',
    'none_answered': 'No DNS server answers.',
    'not_found': 'The answers look wrong.',
}
DNS_YOURS = 'Yours: {ms} ms'
DNS_YOURS_NONE = 'Yours: no answer'
DNS_PUBLIC = 'fastest public: {name} {ms} ms'

# ----- 5. speed -----
SPEED_VALUE = 'Download {down} Mbps · upload {up} Mbps · ping {ping} ms'
USUAL_VALUE = 'Usually {down} / {up} Mbps ({count} tests over {kind} in the last 90 days)'
FEW_TESTS = 'Not enough earlier tests over {kind} to compare ({count} of {need}).'
AS_USUAL = 'About as fast as usual.'
BELOW_DOWNLOAD = 'Download is about {percent} % below your usual ({usual} Mbps).'
BELOW_UPLOAD = 'Upload is about {percent} % below your usual ({usual} Mbps).'
CONNECTION_WORDS = {'wifi': 'Wi-Fi', 'wired': 'cable', 'other': 'a VPN or mobile connection',
                    'unknown': 'this connection'}
SPEED_NOT_INSTALLED = ('Not measured: the speed test needs librespeed-cli. Install it on the Speed test page or in '
                       'Settings.')
SPEED_FAILED = 'Not measured. {detail}'
HISTORY_FAILED = 'Could not compare with earlier tests. {detail}'

# ----- the verdict: what is wrong and why -----
NOT_CONNECTED = 'You are not connected to any network, so there is no internet.'
ROUTER_DOWN = ('Your router does not answer and there is no internet: the problem is in your home network (the '
               'router, its cable or the Wi-Fi).')
ROUTER_BAD = 'The problem is in your home network: on the way to your router, {detail}.'
WEAK_WIFI_REASON = 'Your Wi-Fi signal is weak ({signal} %), which is the likely reason.'
INTERNET_DOWN = ('Your router works, but the internet does not answer: the problem is beyond your router, with your '
                 'internet provider.')
INTERNET_BAD = 'Your router works, but beyond it {detail}: the problem is with your internet provider.'
UNSURE_DOWN = ('The internet does not answer. Your router could not be checked, so the problem may be in your home '
               'network or with your internet provider.')
UNSURE_BAD = ('On the way to the internet {detail}. Your router could not be checked, so the problem may be in your '
              'home network or with your internet provider.')
DNS_DOWN = ('Your computer’s DNS server does not answer, while public ones do: websites cannot be found by name even '
            'though the connection works.')
DNS_SLOW = ('Your DNS takes {ms} ms to answer, while {name} takes {fast} ms. Every new website waits for this, so pages '
            'start slowly.')
DNS_DIFFERENT = ('Your DNS server gives different answers than public ones: it may be filtering websites (parental '
                 'controls, ad blocking) or be set up wrongly.')
DNS_SLOW_EVERYWHERE = 'Every DNS server answers slowly (yours: {ms} ms), so the connection itself is slow to answer.'
DNS_NONE = ('No DNS server answers, not even public ones, although pings get through: something blocks DNS (a firewall, '
            'a VPN or a security program).')
DNS_NOT_FOUND = 'The DNS servers say the test name does not exist, so their answers cannot be trusted.'
WIFI_HINT = ('Everything works, but your Wi-Fi signal is weak ({signal} %): that can make the connection slow or drop '
             'at times.')
ALL_GOOD = 'No problem found: the connection, your router, the internet and DNS all work. {speed}'
ALL_GOOD_NO_SPEED = 'No problem found in the connection, your router, the internet and DNS. The speed was not measured.'
ALL_GOOD_UNCHECKED = ('No problem found: the connection, the internet and DNS work; your router could not be checked (see '
                      'below). {speed}')
ALL_GOOD_NO_SPEED_UNCHECKED = ('No problem found in the connection, the internet and DNS; your router could not be '
                               'checked (see below). The speed was not measured.')
NOTHING_CHECKED = 'The app could not check enough to find the cause. The reasons are in the list below.'

# ----- the verdict: what to do next (the app changes nothing itself) -----
ADVICE_NOT_CONNECTED = ('Plug in the network cable or join your Wi-Fi network. If you are connected and this stays, '
                        'restart the router.')
ADVICE_ROUTER_DOWN = ('Restart the router: unplug it, wait 30 seconds, plug it back in and give it two minutes. Check '
                      'the cable or the Wi-Fi. If other devices work fine, restart this computer.')
ADVICE_HOME_WIFI = ('Move closer to the router or away from walls and metal, or try a cable to compare. Restarting the '
                    'router can also help.')
ADVICE_HOME_WIRED = 'Try another network cable or another port on the router, then restart the router.'
ADVICE_INTERNET_DOWN = ('Restart the router or modem once. If the internet is still down, check your provider’s outage '
                        'page or call them.')
ADVICE_INTERNET_BAD = ('Check again in a while. If it keeps happening, tell your provider; the Latency monitor’s '
                       'timeline shows when it happens.')
ADVICE_UNSURE = 'Restart the router. If that does not help, contact your internet provider.'
ADVICE_DNS_DOWN = ('Restart the router (it usually provides the DNS). If it happens again, set a public DNS such as '
                   'Cloudflare (1.1.1.1) in your router or network settings.')
ADVICE_DNS_SLOW = 'Consider using {name} ({address}) as your DNS, in your router or network settings.'
ADVICE_DNS_DIFFERENT = ('If you did not set up filtering, set a public DNS such as Cloudflare (1.1.1.1) in your router or '
                        'network settings.')
ADVICE_DNS_SLOW_EVERYWHERE = 'Check again in a while. If it stays slow, restart the router.'
ADVICE_DNS_NONE = 'Pause your VPN or security program and check again. If it still fails, restart the router.'
ADVICE_SPEED_WIFI = ('Test again close to the router or with a cable. If it stays slow, restart the router, then contact '
                     'your provider: the Speed test page keeps the history to show them.')
ADVICE_SPEED = ('Restart the router. If it stays slow, contact your provider: the Speed test page keeps the history to '
                'show them.')
ADVICE_ALL_GOOD = ('If it still feels slow, it may be one website, one program or another device using the connection. '
                   'Check again when it happens.')
ADVICE_NO_SPEED = 'To compare the speed too, install librespeed-cli on the Speed test page, then check again.'
ADVICE_SPEED_FAILED = 'Check again in a moment to measure the speed too.'
ADVICE_ALL_GOOD_UNCHECKED = ('No problem found: the connection, the internet and DNS work; your router could not be checked (see '
                      'below). {speed}')
ALL_GOOD_NO_SPEED_UNCHECKED = ('No problem found in the connection, the internet and DNS; your router could not be '
                               'checked (see below). The speed was not measured.')
NOTHING_CHECKED = 'Check again; if it keeps failing, the reasons below say what the computer would not tell.'

language.register(__name__)
