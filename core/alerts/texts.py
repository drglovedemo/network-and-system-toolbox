"""Owner-facing texts of tray mode that are not part of a page: the notifications, the tray icon's menu and tooltip.
English; Spanish (Mexico) in ``texts_es_mx.py``. The page and its settings are in ``features/alerts/texts.py``."""
from core import language
from core.language import Plural

# ----- the tray icon's menu and tooltip -----
OPEN = 'Open Health Multitool'
PAUSE = 'Pause monitoring'
RESUME = 'Resume monitoring'
QUIT = 'Quit'
STATUS_STARTING = 'Starting the first check…'
STATUS_OK = 'All good. Last check {time}.'
STATUS_PAUSED = 'Monitoring is paused.'
STATUS_PROBLEMS = Plural('1 problem now: {names}', '{count} problems now: {names}')
TOOLTIP = 'Health Multitool: {status}'
HIDDEN_TITLE = 'Health Multitool is still running'
HIDDEN_BODY = '{where} Right-click the icon and choose Quit to close it completely.'
WHERE_TRAY = 'It keeps watching from the notification area next to the clock (Windows may keep the icon behind the arrow).'
WHERE_MENU_BAR = 'It keeps watching from the menu bar at the top of the screen.'
TRAY_MISSING = 'This computer shows no tray or menu bar icons, so the window stays open when you close it.'

# ----- what each alert is called (in the history, the menu and the notification title) -----
TITLES = {
    'router': 'Your router is not answering',
    'internet': 'The internet is not answering',
    'slow': 'The internet is slow or losing data',
    'disk': 'Drive {name} is almost full',
    'battery_low': 'The battery is almost empty',
    'battery_worn': 'The battery is worn out',
}
SHORT_NAMES = {                 # the same problems in a few words, for the tray menu's status line
    'router': 'router not answering',
    'internet': 'internet not answering',
    'slow': 'internet slow',
    'disk': 'drive {name} almost full',
    'battery_low': 'battery almost empty',
    'battery_worn': 'battery worn out',
}
BODIES = {
    'router': 'Your computer cannot reach your router, and the internet is gone too. Check that the router is on and '
              'that your Wi-Fi or cable is connected.',
    'internet': 'Your home network works, but nothing answers beyond your router. Restart the router; if it stays '
                'like this, contact your internet provider.',
    'internet_unsure': 'The internet is not answering, and the router could not be checked. Make sure this computer '
                       'is connected to your Wi-Fi or a cable.',
    'slow_delay': 'Pings to the internet take {ms} ms on average. Calls and streaming may stutter.',
    'slow_loss': '{loss}% of the pings to the internet are lost. Calls and streaming may stutter.',
    'slow_both': 'Pings take {ms} ms on average and {loss}% of them are lost. Calls and streaming may stutter.',
    'disk': 'Only {percent}% is free. Free up space soon: updates and programs may fail.',
    'battery_low': '{percent}% is left. Plug in the charger.',
    'battery_worn': 'It holds only {percent}% of what it held when new, so a day of use will not last. Think about '
                    'replacing it.',
}
RECOVERED_TITLES = {
    'router': 'Your router answers again',
    'internet': 'The internet is back',
    'slow': 'The internet is steady again',
    'disk': 'Drive {name} has room again',
    'battery_low': 'The battery is no longer almost empty',
    'battery_worn': 'The battery reads better again',
}
RECOVERED_BODIES = {
    'router': 'The problem is gone.',
    'internet': 'The problem is gone.',
    'slow': 'The problem is gone.',
    'disk': '{percent}% is free now.',
    'battery_low': 'The battery is at {percent}% or on the charger.',
    'battery_worn': 'The battery reads {percent}% of its original capacity.',
}
TEST_TITLE = 'Test notification'
TEST_BODY = 'If you can read this, an alert from Health Multitool will reach you like this.'

language.register(__name__)
