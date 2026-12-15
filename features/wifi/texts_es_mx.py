"""Spanish (Mexico) texts of the Wi-Fi tool: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Wi-Fi'

INTRO = ('Qué tan buena es tu conexión Wi-Fi y qué tan lleno está su canal. La señal se lee cada 5 segundos mientras '
         'esta página está abierta. Buscar revisa una sola vez las redes Wi-Fi a tu alrededor, solo cuando haces clic, '
         'y las cuenta por canal. Nunca se leen nombres de redes ni direcciones de hardware, y no se guarda nada.')
SCAN = 'Buscar'
SCANNING = 'Buscando redes Wi-Fi cercanas…'
SCAN_FAILED = 'No se pudo hacer la búsqueda. ({detail})'
READ_FAILED = 'No se pudo leer la conexión Wi-Fi. ({detail})'
NAMES = {'signal': 'Señal', 'channel': 'Canal', 'rate': 'Velocidad del enlace', 'nearby': 'Redes cercanas'}
WHAT_TO_DO = 'Qué hacer: {advice}'
CHANNELS_HEADING = 'Canales cercanos'
HEADERS = {'band': 'Banda', 'channel': 'Canal', 'others': 'Otras redes', 'strongest': 'La más fuerte', 'note': ''}
YOUR_CHANNEL = 'Tu canal'
OVERLAPS_YOURS = 'Se encima con el tuyo'
BEFORE_SCAN = ('Haz clic en Buscar para ver qué canales usan las redes Wi-Fi a tu alrededor. Tarda unos 5 segundos y '
               'no cambia nada.')
NOTHING_HEARD = 'No se detectaron otras redes Wi-Fi.'
NOT_READ = '–'
SEE_ABOVE = 'No disponible (mira arriba).'

REASONS = {
    'no_wifi': 'Ningún adaptador Wi-Fi respondió: esta computadora no tiene uno, o el Wi-Fi está apagado.',
    'wifi_location': ('Tu computadora solo muestra los detalles del Wi-Fi a las apps que pueden usar tu ubicación. '
                      'Para permitirlo, abre {where}. La app nunca cambia este ajuste por su cuenta.'),
    'not_supported': 'Esta computadora no les da los detalles del Wi-Fi a las apps.',
}
LOCATION_WHERE = {
    'windows': ('Configuración → Privacidad y seguridad → Ubicación y activa «Permitir que las aplicaciones de '
                'escritorio accedan a tu ubicación»'),
    'mac': 'Ajustes del Sistema → Privacidad y seguridad → Localización y actívala para Health Multitool',
    'other': 'los ajustes de privacidad de tu sistema y permite la ubicación para esta app',
}

PERCENT = '{signal} %'
DBM = '{rssi} dBm'
SIGNAL_SCALE = 'débil por debajo de 40 % (unos -80 dBm)'
SIGNAL_GOOD = 'Buena señal.'
SIGNAL_WEAK_SHORT = 'Señal débil.'
SIGNAL_VERY_WEAK_SHORT = 'Señal muy débil.'
SIGNAL_NOT_REPORTED = 'El adaptador Wi-Fi no informa la intensidad de la señal.'
BAND = '{band} GHz'
BAND_UNKNOWN = 'banda desconocida'
SCAN_TO_CHECK = 'Busca para ver qué tan lleno está'
SCAN_LIMITED = 'La búsqueda no pudo ver las redes cercanas. {reason}'
SHARED = Plural('{count} red más lo comparte', '{count} redes más lo comparten')
SHARED_2_4 = Plural('{count} red más lo comparte o se encima', '{count} redes más lo comparten o se enciman')
QUIET_SHORT = 'Bastante libre.'
CROWDED_SHORT = 'Lleno.'
MBPS = '{rate} Mbps'
RATE_DETAIL = 'entre esta computadora y el router, no es tu velocidad de internet'
BAND_COUNT = '{count} en {band} GHz'
NONE_HEARD = 'no se detectó ninguna'
STRENGTH = '{rssi} dBm ({signal} %)'

NOT_ON_WIFI = ('Esta computadora no está usando Wi-Fi ahora (usa cable, o el Wi-Fi está apagado), así que no hay '
               'conexión Wi-Fi que revisar.')
GOOD_SIGNAL = 'Tu señal Wi-Fi es buena ({signal} %). Haz clic en Buscar para ver qué tan lleno está tu canal.'
ALL_GOOD = 'Tu señal Wi-Fi es buena ({signal} %) y tu canal no está lleno.'
WEAK = 'Tu señal Wi-Fi es débil ({signal} %): la conexión puede ir lenta o cortarse.'
VERY_WEAK = 'Tu señal Wi-Fi es muy débil ({signal} %): la conexión va a ser lenta y poco confiable.'
CROWDED = Plural(
    'Tu canal está lleno: {count} red más comparte el canal {channel} ({band}), así que se turnan y todo va más '
    'lento.',
    'Tu canal está lleno: {count} redes más comparten el canal {channel} ({band}) o se enciman con él, así que se '
    'turnan y todo va más lento.')
ALSO_CROWDED = 'Además, tu canal está lleno (mira Canal abajo).'
ADVICE_SIGNAL = ('Acércate al router, o aléjate de paredes gruesas, metal y el microondas. Un repetidor Wi-Fi o un '
                 'cable ayudan donde el router queda lejos.')
ADVICE_CROWDED_2_4 = ('Si tu router y esta computadora tienen 5 GHz, úsalo: casi siempre está mucho más libre. Si no, '
                      'pon el router en el canal {channel} desde su configuración: lo usan menos redes.')
ADVICE_CROWDED_2_4_ANY = ('Si tu router y esta computadora tienen 5 GHz, úsalo: casi siempre está mucho más libre. '
                          'Los canales de 2.4 GHz a tu alrededor están todos ocupados.')
ADVICE_CROWDED = 'En la configuración del router, prueba el canal {channel}: lo usan menos redes.'
ADVICE_CROWDED_ANY = ('Los demás canales a tu alrededor están igual de ocupados. Lo que más ayuda es estar cerca del '
                      'router, porque una señal fuerte pasa más rápido entre tanto tráfico.')
