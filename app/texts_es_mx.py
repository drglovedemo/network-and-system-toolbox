"""Spanish (Mexico) texts of ``app/texts.py``: same names, same {fields}. Informal "tú"."""
from core.language import Plural

WINDOW_TITLE = 'Health Multitool {version}'
SETTINGS = 'Configuración'
GROUPS = {'network': 'Red', 'computer': 'Esta computadora'}
TOOL_BROKEN_TITLE = 'La herramienta “{name}” no pudo iniciar'
TOOL_BROKEN = 'El resto de la app sigue funcionando. Si esto se repite, repórtalo e incluye los detalles de abajo.'
SETTINGS_DAMAGED = ('Tu archivo de configuración estaba dañado, así que se usa la configuración estándar. El archivo '
                    'anterior se guardó como {path}.')
SETTINGS_UNREADABLE = ('No se pudo leer tu archivo de configuración, así que por ahora se usa la configuración '
                       'estándar. ({detail})')
CRASH_TITLE = 'Algo salió mal'
CRASH = 'Algo inesperado salió mal. La app sigue funcionando.\n\n{detail}'

APPEARANCE = 'Apariencia'
APPEARANCE_CHOICES = {'system': 'Sistema', 'light': 'Claro', 'dark': 'Oscuro'}
APPEARANCE_HINT = 'Sigue la configuración de Windows o macOS.'
LANGUAGE = 'Idioma'
LANGUAGE_HINT = 'La app muestra el nuevo idioma después de reiniciarla.'
RESTART_NOW = 'Reiniciar ahora'
PROGRAMS = 'Programas auxiliares'
FOUND_AT = 'Encontrado: {path}'
NOT_FOUND = 'No encontrado.'
NO_PROGRAMS = 'Esta computadora todavía no necesita programas auxiliares.'
RUN_SETUP = 'Volver a ejecutar la configuración inicial'
ADVANCED = 'Avanzado'
RUN_TESTS = 'Ejecutar pruebas'
RUN_TESTS_HINT = ('Comprueba que la app funcione como debe. Tarda menos de un minuto; no toca tu configuración ni tus '
                  'datos.')
CANCEL = 'Cancelar'
DATA_FOLDER = 'Carpeta de datos: {path}'
ABOUT = 'Versión {version}'

TESTS_STARTING = 'Iniciando las pruebas…'
TESTS_PROGRESS = Plural('{count} prueba aprobada', '{count} pruebas aprobadas')
TESTS_FAILED_COUNT = Plural('{count} falló', '{count} fallaron')
TESTS_ALL_PASSED = '✓ Todas las pruebas pasaron ({summary}).'
TESTS_SOME_FAILED = '✕ Algunas pruebas fallaron ({summary}). Pruebas que fallaron:\n{names}'
TESTS_CANCELLED = 'Las pruebas se detuvieron.'
TESTS_NOT_INSTALLED = ('Las herramientas de prueba no están instaladas. En la carpeta del proyecto ejecuta: '
                       'python -m pip install -r requirements.txt')
TESTS_NONE = 'No se encontraron pruebas.'
TESTS_COULD_NOT_RUN = ('Las pruebas no se pudieron ejecutar (pytest terminó con el código {code}). Los detalles están en '
                       'el cuadro de abajo.')
JOB_TITLE = 'Ejecutar pruebas'
