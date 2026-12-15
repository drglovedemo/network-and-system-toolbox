"""Textos de Salud de discos en español (México), con tú."""
from core.language import Plural

TITLE = 'Salud de discos'

CHECK = 'Revisar de nuevo'
WORKING = 'Preguntando a los discos…'
FAILED = 'No se pudieron leer los discos. ({detail})'
FAILED_TITLE = 'No se pudieron leer los discos.'
FAILED_WHAT = 'Inténtalo de nuevo; si sigue pasando, reinicia la computadora. ({detail})'
TRY_AGAIN = 'Inténtalo de nuevo'
HEADERS = {'status': 'Estado', 'check': 'Revisión', 'result': 'Resultado', 'healthy': 'Rango ideal',
           'where': 'Dónde está'}
NOT_SAVED = 'Esta revisión no se guardó en el historial. ({detail})'
CHECKED_AT = 'Revisado: {time}.'

DRIVE_LETTERS = 'Unidad {letters}'
DRIVE_UNNAMED = 'Disco {id}'
KINDS = {'nvme': 'SSD NVMe', 'ssd': 'SSD', 'hdd': 'Disco duro', 'other': 'Disco'}
EXTERNAL = 'externo'

GOOD = '{drive} está en buen estado.'
OS_FAILING = 'El sistema dice que {drive} está fallando: haz una copia de seguridad ya y planea reemplazarlo.'
OS_WARNING = 'El sistema da una alerta sobre {drive}: haz una copia de seguridad y vuelve a revisarlo pronto.'
SMART_FAILED = ('{drive} no pasó su propia revisión de salud: haz una copia de seguridad ya y planea '
                'reemplazarlo.')
FAILING_PARTS = '{drive} reporta partes que fallan ({names}): haz una copia de seguridad ya.'
LOW_SPARE = ('{drive} se está quedando sin espacio de reserva para reemplazar celdas desgastadas (queda {spare} %): haz '
             'una copia de seguridad ya y planea reemplazarlo.')
DEGRADED = '{drive} dice que su confiabilidad bajó: haz una copia de seguridad ya y planea reemplazarlo.'
READ_ONLY = ('{drive} se puso en solo lectura para proteger tus archivos: cópialos a otro lado ya.')
WAS_HOT = '{drive} dice que se ha calentado demasiado: revisa el enfriamiento y la ventilación a su alrededor.'
BACKUP_FAILED = '{drive} dice que falló su protección contra cortes de luz: haz una copia de seguridad.'
WORN_OUT = '{drive} ya usó el {percent} % de su vida útil: haz una copia de seguridad y planea reemplazarlo.'
WEARING = '{drive} ya usó el {percent} % de su vida útil: planea reemplazarlo en los próximos meses.'
GROWING = ('{drive}: los {what} subieron de {before} a {now} desde la revisión del {date}: haz una copia de '
           'seguridad ya; el disco va empeorando.')
REALLOCATED = Plural('{drive} tiene 1 sector reasignado: haz una copia de seguridad ya.',
                     '{drive} tiene {count} sectores reasignados: haz una copia de seguridad ya.')
PENDING = Plural('{drive} tiene 1 sector que no pudo leer y todavía no reemplazó: haz una copia de seguridad ya.',
                 '{drive} tiene {count} sectores que no pudo leer y todavía no reemplazó: haz una copia de seguridad ya.')
UNREADABLE = Plural('{drive} tiene 1 sector que no se pudo leer en absoluto: haz una copia de seguridad ya.',
                    '{drive} tiene {count} sectores que no se pudo leer en absoluto: haz una copia de seguridad ya.')
MEDIA_ERRORS = Plural('{drive} ha tenido 1 error de datos que no pudo corregir: haz una copia de seguridad y '
                      'vigílalo.',
                      '{drive} ha tenido {count} errores de datos que no pudo corregir: haz una copia de seguridad '
                      'y vigílalo.')
HOT = '{drive} está muy caliente ({temperature}): revisa el enfriamiento y la ventilación a su alrededor.'
WARM = '{drive} está caliente ({temperature}): revisa la ventilación a su alrededor.'
WHAT = {'reallocated': 'sectores reasignados', 'pending': 'sectores por reemplazar',
        'uncorrectable': 'sectores ilegibles', 'media_errors': 'errores de datos'}

LIMITED_HEALTHY = 'El sistema dice que {drive} está en buen estado. {reason}'
LIMITED_UNKNOWN = '{drive}: {reason}'
LIMITED_HEALTHY_SHORT = 'El sistema dice que {drive} está en buen estado.'
LIMITED_PART = '{drive} solo se pudo revisar en parte.'
REASONS = {
    'needs_admin': ('Para ver más detalle (sectores dañados, desgaste) se necesitan permisos de administrador, y la '
                    'app nunca los pide.'),
    'drive_no_details': 'El disco, o la caja USB en la que está, no comparte números de salud.',
    'os_no_details': 'macOS no da detalles de salud de este disco.',
    'needs_smartctl': ('Para ver más detalle se necesita smartmontools: con Homebrew, escribe '
                       '“brew install smartmontools” en Terminal y revisa de nuevo.'),
    'asleep': 'El disco estaba dormido y no se despertó para leerlo.',
    'not_supported': 'Esta computadora no dice qué tan sanos están sus discos.',
}

TEMPERATURE = '{value} °C'
HOURS = Plural('encendido 1 hora', 'encendido {count} horas')
USED = '{value} % de vida útil usada'
SPARE = 'queda {value} % de reserva'
MEDIA_ERROR_COUNT = Plural('1 error de datos', '{count} errores de datos')
UNSAFE = Plural('1 apagado inseguro', '{count} apagados inseguros')
REALLOCATED_COUNT = Plural('1 sector reasignado', '{count} sectores reasignados')
PENDING_COUNT = Plural('1 sector en espera', '{count} sectores en espera')
UNREADABLE_COUNT = Plural('1 sector ilegible', '{count} sectores ilegibles')
SOURCES = {'os': 'leído por el sistema', 'smartctl': 'leído por smartctl'}
SAVED = Plural('1 revisión guardada desde el {date}', '{count} revisiones guardadas desde el {date}')
SEPARATOR = ' · '

ALL_GOOD = Plural('El disco está en buen estado.', 'Los {count} discos están en buen estado.')
NO_PROBLEM_SOME_LIMITED = Plural('No se encontró ningún problema, pero 1 disco solo se pudo revisar en parte.',
                                 'No se encontró ningún problema, pero {count} discos solo se pudieron revisar en '
                                 'parte.')
MORE = Plural('1 cosa más necesita revisión.', '{count} cosas más necesitan revisión.')
NO_DRIVES = 'Ningún disco respondió.'

CHECKS = {'own': 'Revisión propia del disco', 'temperature': 'Temperatura', 'used': 'Vida útil usada',
          'spare': 'Espacio de reserva', 'sectors': 'Sectores dañados', 'errors': 'Errores de datos'}
OWN_RESULTS = {'critical': 'Reporta un problema', 'warning': 'Da una alerta', 'good': 'Sin alertas',
               'flag_ok': 'Bien según el sistema', 'unknown': 'No disponible'}
HEALTHY_OWN = 'sin alertas'
HEALTHY_UNDER = 'menos de {value}'
HEALTHY_FROM = 'al menos {value}'
HEALTHY_NONE = 'ninguno'
NO_LIMIT = 'el disco no indica un límite'
PERCENT = '{value} %'
SCALE_USED = '100 % usada'
SCALE_SPARE = '100 %'
