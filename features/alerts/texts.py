"""Owner-facing texts of the Alerts page and its settings. English; Spanish (Mexico) in ``texts_es_mx.py``. (The
notifications and the tray menu are ``core/alerts/texts.py``.)"""
from core import language
from core.language import Plural

TITLE = 'Alerts'

# ----- the page -----
OFF = 'Tray mode is off.'
OFF_SUMMARY = ('Turn it on and the app keeps watching your internet, router, drives and battery after you close the '
               'window, and tells you when something is wrong.')
NO_TRAY = 'This computer shows no tray icons.'
NO_TRAY_SUMMARY = 'Tray mode needs the notification area (Windows) or the menu bar (Mac). The window stays open when you close it.'
PAUSED = 'Monitoring is paused.'
PAUSED_SUMMARY = 'Nothing is checked until you resume.'
STARTING = 'Starting the first check…'
STARTING_SUMMARY = 'It takes a few seconds.'
ALL_GOOD = 'All good: nothing wrong found.'
ALL_GOOD_SUMMARY = 'Last check at {time}. The app checks every {seconds} seconds while it runs in the tray.'
MORE_PROBLEMS = Plural('{count} more problem needs a look.', '{count} more problems need a look.')
TURN_ON = 'Turn on tray mode'
PAUSE = 'Pause monitoring'
RESUME = 'Resume monitoring'
HISTORY_HEADING = 'Recent alerts'
HISTORY_HEADERS = {'when': 'When', 'what': 'What happened', 'event': ''}
HISTORY_EMPTY = ('No alerts yet. Choose what to watch in Settings under Tray mode and alerts; "Send a test notification" '
                 'there shows how an alert will look.')
CLEAR = 'Clear the list'
EVENTS = {'alert': 'Alert', 'recovered': 'Recovered', 'test': 'Test'}
TODAY = 'Today {time}'

# ----- Settings: Tray mode and alerts -----
SETTINGS_TITLE = 'Tray mode and alerts'
TRAY_CHECK = 'Keep running in the tray when I close the window'
TRAY_HINT = ('Off: closing the window quits the app. On: the app stays in the {place} and keeps watching, and you '
             'quit it from the icon. It does not start with your computer.')
PLACE_TRAY = 'notification area next to the clock'
PLACE_MENU_BAR = 'menu bar at the top of the screen'
NO_TRAY_HERE = 'This computer shows no tray or menu bar icons, so tray mode cannot be turned on.'
WATCH_HEADING = 'Tell me when'
ROUTER_CHECK = 'My router stops answering'
INTERNET_CHECK = 'The internet stops answering'
NETWORK_HINT = ('The network checks send a few tiny pings every {seconds} seconds to the addresses set under Latency '
                'monitor below.')
SLOW_CHECK = 'The internet is slow or loses data'
SLOW_OPTION = 'slower than {value} ms'
DISK_CHECK = 'A drive is almost full'
DISK_OPTION = 'less than {value}% free'
BATTERY_LOW_CHECK = 'The battery is almost empty'
BATTERY_LOW_OPTION = '{value}% or less, off the charger'
BATTERY_WORN_CHECK = 'The battery is worn out'
BATTERY_WORN_HINT = 'When it holds less than {limit}% of what it held when new (the Battery page shows it).'
MINUTES_LABEL = 'A network problem must last'
MINUTES_OPTION = Plural('{count} minute', '{count} minutes')
MINUTES_HINT = 'before I am told, so a short hiccup stays quiet. A problem is announced once, and again when it is fixed.'
TEST = 'Send a test notification'
TEST_SENT = 'Sent. If nothing appeared, check that notifications are allowed for this app in your system settings.'
TEST_OFF = 'Turn on tray mode first: notifications come from the tray icon.'

# ----- the first time tray mode is turned on -----
EXPLAIN_TITLE = 'Keep running in the tray?'
EXPLAIN_BODY = ('Here is what will happen:\n\n'
                '• When you close the window, Health Multitool keeps running in the {place}.\n'
                '• Every {seconds} seconds it checks your internet, your router, your drives and your battery, and '
                'shows a notification when something is wrong, and again when it is fixed.\n'
                '• It sends only a few tiny pings to your router and to {public}. Nothing else leaves your computer.\n'
                '• It does not start with your computer and changes nothing on it.\n'
                '• To close it completely, right-click the icon and choose Quit.')
EXPLAIN_YES = 'Turn on'
EXPLAIN_NO = 'Not now'

language.register(__name__)
