"""Spanish (Mexico) texts of ``core/checks/texts.py``: same names, same {fields}. Informal "tú"."""

NOT_INSTALLED = 'La prueba de velocidad necesita el programa auxiliar librespeed-cli, que todavía no está instalado.'
CHOOSING_SERVER = 'Eligiendo el servidor más cercano…'
PHASE_MESSAGES = {'ping': 'Midiendo el retraso…', 'download': 'Midiendo la descarga…',
                  'upload': 'Midiendo la subida…'}
PROGRESS_MESSAGES = {'ping': 'Midiendo el retraso…', 'download': 'Midiendo la descarga… {speed} Mbps',
                     'upload': 'Midiendo la subida… {speed} Mbps'}
NOTHING_MEASURED = ('La prueba terminó pero no midió nada. Revisa que haya conexión a internet e inténtalo de '
                    'nuevo.')
UNKNOWN_SERVER = 'servidor desconocido'
NO_DETAIL = 'el programa se detuvo con el código {code}'
TEST_FAILED = ('La prueba de velocidad no pudo terminar. Revisa que haya conexión a internet e inténtalo de nuevo. '
               '({detail})')

AND = 'y'
ACTIVITY_NAMES = {
    'browsing': 'navegar y el correo',
    'video': 'video en HD',
    'calls': 'videollamadas',
    'games': 'juegos en línea',
    'uhd': 'video en 4K',
}
FINE_FOR_ALL = 'Tu conexión está bien para {good}.'
FINE_BUT = 'Tu conexión está bien para {good}, pero no para {bad}.'
TOO_SLOW = ('Tu conexión es demasiado lenta, incluso para navegar y el correo. Reinicia tu router; si sigue así de '
            'lenta, contacta a tu proveedor de internet.')
DETAIL = '{activity}: {problems}.'
SHORT_DOWNLOAD = 'la descarga es de {have} Mbps pero necesita {need}'
SHORT_UPLOAD = 'la subida es de {have} Mbps pero necesita {need}'
SHORT_PING = 'el retraso (ping) es de {have} ms y debería ser menor de {need}'
SHORT_JITTER = 'la variación del retraso (jitter) es de {have} ms y debería ser menor de {need}'
