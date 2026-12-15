"""Spanish (Mexico) texts of the Storage explorer: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Almacenamiento'

PICK_LABEL = 'Lugar por escanear'
CHOOSE_FOLDER = 'Elegir una carpeta…'
CHOOSE_TITLE = 'Elige una carpeta para escanear'
CHOSEN_FOLDER = 'Carpeta: {path}'
DRIVE_ENTRY = '{name} ({total}, {percent} % llena)'
SCAN = 'Escanear'
SCAN_PLACE = 'Escanear unidad {place}'
SCAN_FOLDER = 'Escanear esta carpeta'
TRY_AGAIN = 'Inténtalo de nuevo'
CANCEL = 'Cancelar'
UP = 'Subir un nivel'
OPEN = 'Abrir'
SHOW_IN = 'Mostrar en {manager}'
MANAGERS = {'windows': 'el Explorador de archivos', 'mac': 'el Finder', 'other': 'el administrador de archivos'}
SCANNING = 'Escaneando…'
PROGRESS = Plural('Se escaneó 1 carpeta · {size} hasta ahora', 'Se escanearon {count:,} carpetas · {size} hasta ahora')
FAILED_TITLE = 'El escaneo no pudo terminar.'
FAILED_HELP = '{detail} Revisa que el lugar todavía exista y que tengas permiso para abrirlo, y vuelve a intentarlo.'
CANNOT_OPEN = 'La app no pudo abrir {path}.'
EMPTY_TITLE = 'Nada escaneado todavía'
EMPTY_TEXT = ('Escanea una unidad o una carpeta para ver qué ocupa más espacio. Solo lee; una unidad completa puede '
              'tardar unos minutos y puedes cancelar.')
EMPTY_FOLDER = 'No hay nada en esta carpeta.'
CANCELLED_NOTE = 'Se canceló el escaneo. No se guardó nada.'
HEADERS = {'name': 'Nombre', 'type': 'Tipo', 'size': 'Tamaño', 'percent': '% de esta carpeta', 'items': 'Elementos'}
FOLDER_TYPE = 'Carpeta'
FILE_TYPE = 'Archivo'
SMALLER_FILES = Plural('1 archivo más pequeño', '{count:,} archivos más pequeños')
NOT_READ = '(no se pudo leer)'
REVEAL_FAILED = 'No se pudo mostrar: {reason}'
REVEAL_REASONS = {
    'not_found': 'ya no está ahí.',
    'not_supported': 'esta computadora no pudo abrir su administrador de archivos.',
}
PLACE = 'Ahora en:'

DRIVE_FULL = 'La unidad {drive} está {percent} % llena.'
FOLDER_TAKES = '{name} ocupa {size}.'
BIGGEST_FOLDER = 'La carpeta más grande aquí es {name} ({size}).'
BIGGEST_FILE = 'El archivo más grande aquí es {name} ({size}).'
NOTHING_HERE = 'No hay nada dentro.'
PLACE_NUMBERS = Plural('Aquí: {size} en 1 archivo o carpeta', 'Aquí: {size} en {count:,} archivos y carpetas')
DRIVE_NUMBERS = 'unidad: {used} usados de {total}, {free} libres'
SIZES_ALLOCATED = 'los tamaños son el espacio que ocupan los archivos en el disco'
SIZES_FILE = 'los tamaños son los de los archivos mismos (el espacio que ocupan en el disco puede ser un poco mayor)'
UNREADABLE = Plural('No se pudo leer 1 carpeta o archivo (sin permiso), así que falta su tamaño.',
                    'No se pudieron leer {count} carpetas o archivos (sin permiso), así que faltan sus tamaños.')
SKIPPED = Plural('Se omitió 1 acceso directo u otra unidad para no contar nada dos veces.',
                 'Se omitieron {count} accesos directos u otras unidades para no contar nada dos veces.')
PERCENT = '{value} %'
UNDER_ONE_PERCENT = '< 1 %'

REPORT_HEADERS = {'status': 'Estado', 'check': 'Revisión', 'result': 'Resultado', 'range': 'Rango ideal',
                  'where': 'Dónde está'}
DRIVE_CHECK = 'Unidad {drive}'
DRIVE_USED = '{used} usados de {total}'
DRIVE_HEALTHY = 'menos de {limit} % llena'
DRIVE_SCALE_HIGH = '100 % llena'
DRIVE_VALUE = '{percent} % llena'
DRIVE_REASON = 'El sistema necesita espacio libre para actualizaciones y archivos temporales.'
