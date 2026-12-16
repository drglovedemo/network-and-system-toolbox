"""Textos del Informe de salud (español de México)."""
from core.language import Plural

TITLE = 'Informe de salud'

EXPORT = 'Exportar informe de salud'
CANCEL = 'Cancelar'
INTRO = ('Escribe lo que esta app sabe de tu equipo en un solo archivo que puedes abrir en el navegador, imprimir o '
         'guardar como PDF: resumen, red, DNS, velocidad de internet, salud del disco, batería, almacenamiento, '
         'apps de inicio y la última prueba de rendimiento. Lo que aún no se ha medido lo dice. No se envía nada a '
         'ningún lado y no se ejecuta ninguna prueba para esto.')
HIDE = 'Ocultar direcciones IP y nombres de dispositivos'
HIDE_ON = ('El archivo no tendrá direcciones IP, direcciones de hardware ni el nombre de este equipo, así que es más '
           'seguro compartirlo.')
HIDE_OFF = ('El archivo mostrará las direcciones de tu router y de DNS y el nombre de este equipo. Tu nombre de '
            'usuario de Windows o Mac y tus carpetas nunca aparecen.')
WORKING = 'Escribiendo el informe…'
READING = 'Leyendo {name}…'
CANCELLED_NOTE = 'Exportación cancelada. No se escribió ningún archivo.'
ERROR_TITLE = 'No se pudo escribir el informe.'
ERROR_WHAT = 'Inténtalo de nuevo; si sigue pasando, revisa que el disco tenga espacio libre. ({detail})'
SAVED = 'Informe guardado como {name}.'
OPEN_REPORT = 'Abrir el informe'
SHOW_IN_FOLDER = 'Mostrar en la carpeta'
OPEN_FAILED = 'No se pudo abrir el informe desde aquí. Ábrelo desde su carpeta.'
IN_THE_FILE = 'Qué hay en el archivo'
SECTION_HEADERS = {'status': 'Estado', 'section': 'Sección', 'says': 'Qué dice', 'healthy': '', 'where': ''}
HIDDEN_SHOWN_ON = 'Las direcciones IP y los nombres de dispositivos están ocultos en este archivo.'
HIDDEN_SHOWN_OFF = 'Este archivo muestra direcciones y el nombre del equipo.'

DOC_TITLE = 'Informe de salud'
GENERATED = 'Hecho el {when} por Health Multitool'
APP_VERSION = 'Versión de la app'
SYSTEM = 'Sistema'
PROCESSORS = 'Procesadores'
MEMORY_TOTAL = 'Memoria'
COMPUTER_NAME = 'Nombre del equipo'
OS_NAMES = {'windows': 'Windows', 'mac': 'macOS', 'other': 'Otro'}
TABLE_HEADS = {'status': 'Estado', 'check': 'Revisión', 'result': 'Resultado', 'notes': 'Notas'}
HEALTHY_RANGE = 'Saludable: {range}.'
NOT_MEASURED = 'No medido'
HIDDEN = 'Oculto'
HIDDEN_ADDRESS = '[dirección oculta]'
HIDDEN_HARDWARE = '[dirección de hardware oculta]'
HIDDEN_NAME = '[nombre oculto]'
USER_WORD = '[usuario]'
FOLDER_WORD = '[carpeta del usuario]'
FOOTER_HIDDEN = ('Al hacer este archivo se ocultaron las direcciones IP, las direcciones de hardware y los nombres de '
                 'dispositivos. Tu nombre de usuario y tus carpetas nunca se incluyen.')
FOOTER_SHOWN = ('Este archivo muestra las direcciones de tu router y de DNS y el nombre del equipo. Revísalo antes de '
                'compartirlo. Tu nombre de usuario y tus carpetas nunca se incluyen.')
PRINT_HINT = 'Para hacer un PDF, abre este archivo en un navegador y elige Imprimir, luego Guardar como PDF.'

ALL_FINE = 'Nada necesita atención en lo que se midió.'
NEED_A_LOOK = Plural('{count} sección necesita atención: {names}.', '{count} secciones necesitan atención: {names}.')
NOTHING_MEASURED = 'No se pudo medir nada.'
MEASURED_OF = 'Se midieron {measured} de {total} secciones.'
NOT_MEASURED_LIST = 'No medido: {names}.'

SECTIONS = {'overview': 'Resumen', 'network': 'Red', 'dns': 'DNS', 'speed': 'Velocidad de internet',
            'disk_health': 'Salud del disco', 'battery': 'Batería', 'storage': 'Almacenamiento',
            'startup_apps': 'Apps de inicio', 'benchmark': 'Prueba de rendimiento'}
NOT_MEASURED_WHY = {
    'overview': 'No se pudo leer el resumen.',
    'network': 'No se pudo leer la red.',
    'dns': 'No se pudieron leer los servidores DNS.',
    'speed': 'Aún no hay ninguna prueba de velocidad guardada. Haz una en la herramienta Prueba de velocidad.',
    'disk_health': 'No se pudo leer la salud de las unidades.',
    'battery': 'No se pudo leer la batería.',
    'storage': 'No se pudieron leer las unidades.',
    'startup_apps': 'No se pudieron leer las apps de inicio.',
    'benchmark': 'Aún no se ha hecho ninguna prueba de rendimiento. Haz una en la herramienta correspondiente.',
}
COULD_NOT_READ = 'No se pudo leer esta parte. ({detail})'
NO_SPEED_YET = NOT_MEASURED_WHY['speed']
NO_BENCHMARK_YET = NOT_MEASURED_WHY['benchmark']
LATEST = 'Última: {when}'
LIMITED_NOTE = 'Limitado'
NOT_FOUND_NOW = 'No encontrado'
DRIVE_N = 'Unidad {n}'
DRIVE_VALUE = '{free} libres de {total} ({percent} % libre)'
STORAGE_OK = 'Todas las unidades tienen bastante espacio libre.'

CONNECTION = 'Conexión'
CONNECTION_KINDS = {'wifi': 'Wi-Fi', 'wired': 'Cable', 'other': 'Otra (una VPN, un módem móvil…)',
                    'unknown': 'Desconocida'}
ROUTER_ADDRESS = 'Dirección del router'
WIFI_SIGNAL = 'Señal Wi-Fi'
LATENCY_NAMES = {'router': 'Retraso hasta tu router', 'public': 'Retraso hasta internet'}
NO_LATENCY = 'El monitor de latencia no guardó nada en las últimas 24 horas.'
LATENCY_VALUE = '{delay} de promedio, {loss} perdidos'
LATENCY_NOTE = 'De {minutes} minutos guardados en las últimas {hours} horas.'
NETWORK_HEADLINE_OK = 'La red se ve bien en lo que se midió.'
NETWORK_HEADLINE_BAD = 'La red tiene un problema en lo que se midió.'
NO_DNS_SERVERS = 'Este equipo no tiene ningún servidor DNS configurado, lo que normalmente significa que no está conectado.'
DNS_SERVER_N = 'Servidor DNS {n}'
DNS_COMPARISON = 'Comparación de servidores'
DNS_COMPARISON_WHY = 'Solo se hace cuando pulsas Comparar en la herramienta DNS; no se guarda nada de ella.'
DNS_COUNT = Plural('Hay {count} servidor DNS configurado.', 'Hay {count} servidores DNS configurados.')
SPEED_SAVED = 'Pruebas guardadas'
SPEED_SAVED_VALUE = '{count}'

STARTUP_COUNT = 'Programas que inician con el equipo'
STARTUP_COUNT_VALUE = '{on} activados, de {total} en la lista'
AND_MORE = '{count} más'
RUNNING_PREFIX = 'En ejecución: {name}'
WHY = 'Motivo'
