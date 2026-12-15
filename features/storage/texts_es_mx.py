"""Spanish (Mexico) texts of the Storage explorer: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Almacenamiento'

INTRO = ('Muestra qué ocupa espacio: elige una unidad o una carpeta, escanéala y verás primero las carpetas y los '
         'archivos más grandes. Solo lee; nunca borra, mueve ni cambia nada, y no se guarda nada.')
PICK_LABEL = 'Lugar por escanear'
CHOOSE_FOLDER = 'Elegir una carpeta…'
CHOOSE_TITLE = 'Elige una carpeta para escanear'
CHOSEN_FOLDER = 'Carpeta: {path}'
DRIVE_ENTRY = '{name} ({total}, {percent} % lleno)'
SCAN = 'Escanear'
CANCEL = 'Cancelar'
UP = 'Subir un nivel'
OPEN = 'Abrir'
SHOW_IN = 'Mostrar en {manager}'
MANAGERS = {'windows': 'el Explorador de archivos', 'mac': 'el Finder', 'other': 'el administrador de archivos'}
SCANNING = 'Escaneando…'
PROGRESS = Plural('Se escaneó 1 carpeta · {size} hasta ahora', 'Se escanearon {count:,} carpetas · {size} hasta ahora')
FAILED = 'El escaneo no pudo terminar. ({detail})'
CANNOT_OPEN = 'La app no pudo abrir {path}. Revisa que exista y que tengas permiso para abrirla.'
NOT_YET = ('Todavía no se escanea nada. Una unidad completa puede tardar unos minutos y usa el disco mientras '
           'corre; puedes cancelar.')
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
PLACE = 'Ahora en: {path}'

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
LIMITED_REASON = 'No se pudieron leer algunas carpetas, así que las cifras pueden ser menores que las de la unidad.'
PERCENT = '{value} %'
UNDER_ONE_PERCENT = '< 1 %'

