"""Textos de Benchmark (español de México)."""
from core.language import Plural

TITLE = 'Prueba de rendimiento'

START = 'Iniciar prueba'
CANCEL = 'Cancelar'
JOB_TITLE = 'Ejecutando la prueba de rendimiento…'
RUNNING_TITLE = 'Probando tu equipo…'
CANCELLED_NOTE = 'Prueba cancelada. No se guardó nada y el archivo de prueba ya no está.'
ERROR_TITLE = 'La prueba no pudo terminar.'
ERROR_WHAT = 'Inténtalo de nuevo; si sigue pasando, reinicia el equipo. ({detail})'
EMPTY_TITLE = 'Aún no hay pruebas'
EMPTY_SENTENCE = ('Tarda de 10 a 20 segundos: el procesador, la memoria y el disco reciben una prueba corta. La prueba '
                  'del disco escribe un archivo temporal de 128 MB dentro de la carpeta de esta app y lo borra de '
                  'inmediato. Tus archivos nunca se tocan.')
UNDER_REPORT_NOTE = ('Las velocidades están en megabytes por segundo (MB/s) y solo significan algo junto a tus '
                     'propias pruebas anteriores en este equipo; otros programas abiertos las bajan.')
HEADERS = {'status': 'Estado', 'check': 'Prueba', 'result': 'Resultado', 'healthy': 'Rango saludable',
           'where': 'Dónde queda'}
HISTORY_HEADING = 'Pruebas anteriores'
HISTORY_HEADERS = {'run': 'Prueba', 'cpu_single': 'Un núcleo', 'cpu_multi': 'Todos los núcleos',
                   'ram_copy': 'Copia de memoria', 'ram_read': 'Lectura de memoria',
                   'disk_write': 'Escritura en disco', 'disk_read': 'Lectura de disco'}
NO_HISTORY = 'Aún no hay nada guardado. Cada prueba terminada se guarda aquí, la más reciente arriba.'
HISTORY_FAILED = 'No se pudieron leer las pruebas anteriores. ({detail})'
HISTORY_COUNT = Plural('{count} prueba guardada. La más reciente está arriba.',
                       '{count} pruebas guardadas. La más reciente está arriba.')
STAGES = {'cpu_single': 'Procesador, un núcleo…', 'cpu_multi': 'Procesador, todos los núcleos…',
          'ram_copy': 'Memoria, copiando…', 'ram_read': 'Memoria, leyendo…', 'disk_write': 'Disco, escribiendo…',
          'disk_read': 'Disco, leyendo…'}

FIRST_RUN_VERDICT = 'Primera prueba guardada. Es tu punto de partida; las siguientes se comparan con ella.'
AS_FAST_AS_USUAL = 'Tu equipo funcionó tan rápido como de costumbre.'
NOTHING_MEASURED = 'No se pudo medir nada.'
MORE = Plural('Otra prueba más es más lenta de lo habitual.', 'Otras {count} pruebas son más lentas de lo habitual.')
SLOWER_THAN_USUAL = '{name} es {percent} % más lenta que lo habitual de {usual}.'
SLOW_FOR_ANY = {
    'ram_copy': 'La copia de memoria es lenta para cualquier equipo; quizá otro programa usa mucha memoria.',
    'ram_read': 'La lectura de memoria es lenta para cualquier equipo; quizá otro programa usa mucha memoria.',
    'disk_write': ('La escritura en disco es lenta para cualquier unidad: una memoria USB antigua, una unidad ocupada '
                   'o una que está fallando.'),
    'disk_read': ('La lectura de disco es lenta para cualquier unidad: una memoria USB antigua, una unidad ocupada '
                  'o una que está fallando.'),
}
META = 'Prueba del {when}'
SECONDS = '{seconds} s'
RUN_NUMBER = 'Esta es la prueba número {count} en este equipo.'
NOT_SAVED = 'Esta prueba no se guardó en el historial. ({detail})'

NAMES = {'cpu_single': 'Procesador, un núcleo', 'cpu_multi': 'Procesador, todos los núcleos',
         'ram_copy': 'Copia de memoria', 'ram_read': 'Lectura de memoria', 'disk_write': 'Escritura en disco',
         'disk_read': 'Lectura de disco'}
GB_S = '{value} GB/s'
MB_S = '{value} MB/s'
DASH = '–'
NOT_MEASURED = 'No medido'
FIRST_RUN = 'Primera prueba: aún no hay con qué comparar'
HEALTHY_FROM = 'al menos {limit} (lo habitual: {usual})'
FASTER = '{percent} % más rápida que lo habitual.'
ABOUT_SAME = 'Casi igual que lo habitual.'
TIMES_ONE_CORE = '{times} veces un núcleo, con {cores} procesadores a la vez.'
CACHED_READ = ('Este equipo no permite saltarse su caché de archivos, así que la velocidad de lectura puede salir más '
               'alta que la del disco real.')
SKIP_REASONS = {
    'ram_low': 'No había suficiente memoria libre para hacer la prueba sin frenar otros programas.',
    'disk_space': 'La unidad donde está la carpeta de la app tiene menos de 400 MB libres, así que se omitió la prueba del disco.',
    'disk_error': 'La prueba del disco no pudo hacerse: la unidad rechazó el archivo temporal. ({detail})',
}
