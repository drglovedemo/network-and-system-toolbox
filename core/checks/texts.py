"""Owner-facing texts of ``core.checks`` (the speed test runner and its verdict, shared by the Speed test and the
slow-internet wizard). English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language

# ----- running a speed test -----
NOT_INSTALLED = 'The speed test needs the helper program librespeed-cli, which is not installed yet.'
CHOOSING_SERVER = 'Choosing the nearest server…'
PHASE_MESSAGES = {'ping': 'Measuring delay…', 'download': 'Measuring download…', 'upload': 'Measuring upload…'}
PROGRESS_MESSAGES = {'ping': 'Measuring delay…', 'download': 'Measuring download… {speed} Mbps',
                     'upload': 'Measuring upload… {speed} Mbps'}
NOTHING_MEASURED = 'The test finished but measured nothing. Check that you are connected to the internet and try again.'
UNKNOWN_SERVER = 'unknown server'
NO_DETAIL = 'the program stopped with code {code}'
TEST_FAILED = ('The speed test could not finish. Check that you are connected to the internet and try again. '
               '({detail})')

# ----- what a speed is good for (the verdict) -----
AND = 'and'
ACTIVITY_NAMES = {
    'browsing': 'browsing and email',
    'video': 'HD video',
    'calls': 'video calls',
    'games': 'online games',
    'uhd': '4K video',
}
FINE_FOR_ALL = 'Your connection is fine for {good}.'
FINE_BUT = 'Your connection is fine for {good}, but not for {bad}.'
TOO_SLOW = 'Your connection is too slow, even for browsing and email. Restart your router; if it stays this slow, contact your internet provider.'
DETAIL = '{activity}: {problems}.'
SHORT_DOWNLOAD = 'download is {have} Mbps but needs {need}'
SHORT_UPLOAD = 'upload is {have} Mbps but needs {need}'
SHORT_PING = 'the delay (ping) is {have} ms, it should be under {need}'
SHORT_JITTER = 'the delay varies by {have} ms (jitter), it should be under {need}'

language.register(__name__)
