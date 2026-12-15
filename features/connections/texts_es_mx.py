"""Spanish (Mexico) texts of Connections: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Conexiones'

INTRO = ('Muestra qué programas de esta computadora usan la red: las conexiones que tienen abiertas y los puertos en '
         'los que esperan. Solo lee; no cambia nada y no guarda nada.')
REFRESH = 'Actualizar'
WORKING = 'Leyendo…'
FILTER_PLACEHOLDER = 'Filtrar por programa, puerto o dirección'
FAILED = 'No se pudieron leer las conexiones. ({detail})'
HEADERS = {'program': 'Programa', 'type': 'Tipo', 'port': 'Puerto', 'state': 'Estado', 'details': 'Detalles'}
UNKNOWN_PROGRAM = 'Programa desconocido'
COPIES = '{program} (×{count})'
NO_MATCH = 'Nada coincide con lo que escribiste.'

STATES = {'listening': 'Escuchando', 'connected': 'Conectado', 'connecting': 'Conectando', 'closing': 'Cerrando',
          'open': 'Abierto'}
GOES_TO = '{address} · {where}'
REACHABLE_BY = 'accesible para: {who}'
WHERE = {'this_computer': 'esta computadora', 'network': 'tu red', 'internet': 'internet'}
REACH = {'this_computer': 'solo esta computadora', 'anyone': 'cualquiera en tu red', 'network': 'tu red',
         'internet': 'internet'}

SUMMARY = Plural('1 programa usa la red: {connected} conexiones activas, {listening} escuchando, {open} puertos UDP abiertos.',
                 '{count} programas usan la red: {connected} conexiones activas, {listening} escuchando, {open} puertos UDP '
                 'abiertos.')
NOTHING = 'Ningún programa usa la red en este momento.'
REASONS = {
    'needs_admin': ('Algunos programas no se muestran: esta computadora solo deja que los administradores vean las '
                    'conexiones de los programas del sistema y de otras personas, y la app nunca pide permisos de '
                    'administrador.'),
    'not_supported': 'Esta computadora no dice qué programas usan la red.',
}

# ----- the page's states (redesign) -----
TRY_AGAIN = 'Inténtalo de nuevo'
