"""Spanish (Mexico) texts of Battery: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Batería'

REFRESH = 'Actualizar'
WORKING = 'Leyendo la batería…'
FAILED = 'No se pudo leer la batería. ({detail})'
FAILED_TITLE = 'No se pudo leer la batería.'
FAILED_WHAT = 'Inténtalo de nuevo; si sigue pasando, reinicia la computadora. ({detail})'
TRY_AGAIN = 'Inténtalo de nuevo'
CHECKED_AT = 'Revisado: {time}.'
HEADERS = {'status': 'Estado', 'check': 'Revisión', 'result': 'Resultado', 'healthy': 'Rango ideal',
           'where': 'Dónde está'}
AT_LEAST = 'al menos {percent} %'

NO_BATTERY = 'Esta computadora no tiene batería.'
NO_BATTERY_NOTE = 'La salud de la batería solo aplica a laptops: en esta computadora no hay nada que revisar.'
UNREADABLE = 'No se pudo leer la batería.'
NOT_SAVED = 'La lectura de hoy no se guardó en el historial. ({detail})'
HEALTH_UNKNOWN = 'No se pudo leer la salud de la batería.'
HEALTHY = 'La batería está en buen estado: {percent} % de su capacidad original.'
WORN = 'La batería está desgastada: conserva el {percent} % de su carga original; considera cambiarla.'
WORN_OUT = ('La batería está muy desgastada: conserva solo el {percent} % de su carga original; cámbiala '
            'pronto.')
OS_WORN = 'El sistema dice que la batería está desgastada: conserva el {percent} % de su carga original.'
OS_SERVICE = ('El sistema recomienda llevar la batería a servicio: conserva el {percent} % de su carga '
              'original.')
OS_SERVICE_NO_NUMBER = 'El sistema recomienda llevar la batería a servicio; considera cambiarla.'
REASONS = {
    'not_supported': 'Esta computadora no dice cuánta carga tenía la batería cuando era nueva.',
    'needs_admin': ('Esta computadora solo deja que los administradores lean la capacidad de la batería, y la app '
                    'nunca pide permisos de administrador.'),
}
UNREADABLE_REASONS = {
    'not_supported': 'Esta computadora no informa de su batería a las apps.',
    'needs_admin': ('Esta computadora solo deja que los administradores lean la batería, y la app nunca pide permisos '
                    'de administrador.'),
}

NAMES = {'health': 'Salud', 'cycles': 'Ciclos de carga', 'charge': 'Carga actual', 'time': 'Tiempo restante'}
NOT_REPORTED = 'No disponible'
PERCENT = '{percent} %'
HOLDS = 'Hoy guarda {full} de los {design} {unit} que guardaba cuando era nueva.'
HOLDS_RELATIVE = 'Guarda {full} de {design} (la batería solo da números relativos).'
SYSTEM_SHOWS = 'El propio sistema muestra {percent} %.'
SYSTEM_SAYS = {'normal': 'El sistema dice que su estado es normal.',
               'worn': 'El sistema dice que está desgastada.',
               'service': 'El sistema recomienda llevarla a servicio.'}
CYCLES_NOTE = ('Un ciclo equivale a gastar toda la carga de la batería, de una vez o en partes. La mayoría de las baterías de laptop '
               'están hechas para unos 300 a 1,000 ciclos.')
CYCLES_UNKNOWN = 'Esta batería no cuenta sus ciclos.'
PLUGGED_CHARGING = 'Conectada, cargando.'
PLUGGED_NOT_CHARGING = ('Conectada, sin cargar (el sistema puede dejar la carga debajo del máximo para cuidar la '
                        'batería).')
PLUGGED = 'Conectada.'
ON_BATTERY = 'Usando la batería.'
TIME_ESTIMATE = 'La estimación del sistema con el uso actual.'
TIME_PLUGGED = 'Sin estimación mientras está conectada.'
TIME_NONE = 'Todavía sin estimación.'
HOURS_MINUTES = '{hours} h {minutes} min'
MINUTES = Plural('{count} minuto', '{count} minutos')
