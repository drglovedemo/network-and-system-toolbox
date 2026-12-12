"""Spanish (Mexico) texts of ``features/speedtest/texts.py``: same names, same {fields}. Informal "tú"."""

TITLE = 'Prueba de velocidad'
JOB_TITLE = 'Prueba de velocidad'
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
SHORT_DOWNLOAD = 'la descarga es de {have} Mbps y necesita {need}'
SHORT_UPLOAD = 'la subida es de {have} Mbps y necesita {need}'
SHORT_PING = 'el ping es de {have} ms y debería ser menor de {need}'
SHORT_JITTER = 'la variación (jitter) es de {have} ms y debería ser menor de {need}'

NOT_INSTALLED = 'La prueba de velocidad necesita el programa auxiliar librespeed-cli, que todavía no está instalado.'
CHOOSING_SERVER = 'Eligiendo el servidor más cercano…'
PHASE_MESSAGES = {'ping': 'Midiendo el retraso…', 'download': 'Midiendo la descarga…',
                  'upload': 'Midiendo la subida…'}
PROGRESS_MESSAGES = {'ping': 'Midiendo el retraso…', 'download': 'Midiendo la descarga… {speed} Mbps',
                     'upload': 'Midiendo la subida… {speed} Mbps'}
NOTHING_MEASURED = ('La prueba terminó pero no midió nada. Revisa que estés conectado a internet e inténtalo de '
                    'nuevo.')
UNKNOWN_SERVER = 'servidor desconocido'
NO_DETAIL = 'el programa se detuvo con el código {code}'
TEST_FAILED = ('La prueba de velocidad no pudo terminar. Revisa que estés conectado a internet e inténtalo de nuevo. '
               '({detail})')
LIST_FAILED = 'No se pudo cargar la lista de servidores. Revisa que estés conectado a internet. ({detail})'
TEST_CANCELLED = 'Prueba cancelada. No se guardó nada.'

START = 'Iniciar prueba'
CANCEL = 'Cancelar'
NO_TEST_YET = ('Todavía no hay ninguna prueba. Una prueba tarda unos 45 segundos y usa toda tu conexión mientras '
               'se ejecuta.')
SAVE_FAILED = 'No se pudo guardar el resultado en el historial. {detail}'
LIMITED_TITLE = 'La prueba de velocidad todavía no está disponible'
ROW_DOWNLOAD = 'Descarga'
ROW_UPLOAD = 'Subida'
ROW_PING = 'Ping'
ROW_JITTER = 'Jitter'
ROW_SERVER = 'Servidor'
ROW_CONNECTION = 'Conexión'
ROW_WHEN = 'Probado'
MBPS = '{value} Mbps'
MS = '{value} ms'
NOT_MEASURED = '–'
CONNECTION_KINDS = {'wifi': 'Wi-Fi', 'wired': 'cable', 'other': 'otra (VPN o móvil)', 'unknown': 'desconocida'}
UNDER_REPORT_NOTE = ('En conexiones rápidas (desde unos 400 Mbps) esta prueba puede mostrar alrededor de un 10 % '
                     'menos que una prueba en el navegador con el mismo servidor: los servidores de prueba y el '
                     'programa tienen límites propios. Si el resultado está claramente por debajo de lo que promete '
                     'tu proveedor de internet, compáralo con otro servidor (Configuración → Prueba de velocidad) o '
                     'con la prueba de tu proveedor.')

HISTORY_HEADING = 'Historial'
METRICS = {'speed': 'Descarga y subida', 'delay': 'Ping y jitter'}
METRIC_LABEL = 'Mostrar'
RANGES = {'30': 'Últimos 30 días', '90': 'Últimos 90 días', '365': 'Último año', 'all': 'Todo'}
RANGE_LABEL = 'Periodo'
AXIS_SPEED = 'Velocidad (Mbps)'
AXIS_DELAY = 'Retraso (ms)'
LEGEND_DOWNLOAD = 'Descarga'
LEGEND_UPLOAD = 'Subida'
LEGEND_PING = 'Ping'
LEGEND_JITTER = 'Jitter'
NO_HISTORY = 'Todavía no hay pruebas en este periodo.'
SUMMARY = ('{count} pruebas en este periodo. Lo típico: descarga {download} Mbps, subida {upload} Mbps, '
           'ping {ping} ms.')
SUMMARY_ONE = '1 prueba en este periodo.'
HISTORY_FAILED = 'No se pudo leer el historial. ({detail})'

SETTINGS_TITLE = 'Prueba de velocidad'
SERVER_LABEL = 'Servidor de prueba'
SERVER_AUTO = 'Automático (el más cercano)'
SERVER_SAVED = '{name} (guardado)'
GET_LIST = 'Obtener la lista de servidores'
LIST_HINT = ('Déjalo en Automático a menos que una prueba se vea mal. La lista viene de librespeed.org y solo se '
             'carga cuando haces clic en el botón.')
LISTING = 'Obteniendo la lista de servidores…'
LIST_DONE = 'Se encontraron {count} servidores.'
LIST_JOB = 'Lista de servidores'
SERVER_CHOSEN = 'Guardado. La próxima prueba usa {name}.'
SERVER_AUTOMATIC = 'Guardado. La próxima prueba elige el servidor más cercano.'
