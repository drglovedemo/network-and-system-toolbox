"""Spanish (Mexico) texts of Startup apps: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Programas de inicio'

INTRO = ('Muestra qué se inicia con tu computadora y qué está corriendo en segundo plano ahora mismo. Solo lee; no '
         'activa ni desactiva nada y no guarda nada.')
CHECK_AGAIN = 'Revisar de nuevo'
WORKING = 'Leyendo…'
FILTER_PLACEHOLDER = 'Filtrar por nombre, editor o programa'
FAILED = 'No se pudieron leer los programas de inicio. ({detail})'
STARTS_HEADING = 'Se inicia con tu computadora'
RUNNING_HEADING = 'Corriendo en segundo plano'
START_HEADERS = {'name': 'Nombre', 'publisher': 'Editor', 'starts': 'Se inicia', 'state': 'Estado', 'program': 'Programa'}
RUN_HEADERS = {'name': 'Programa', 'cpu': 'Procesador', 'memory': 'Memoria'}
UNKNOWN_PROGRAM = 'Programa desconocido'
COPIES = '{program} (×{count})'
NO_MATCH = 'Nada coincide con lo que escribiste.'

KINDS = {'sign_in': 'Se inicia cuando entras', 'any_sign_in': 'Se inicia cuando entra cualquier persona',
         'once': 'Corre una sola vez, en el próximo inicio de sesión', 'boot': 'Se inicia con la computadora',
         'task_sign_in': 'Programado al iniciar sesión', 'task_boot': 'Programado al encender la computadora'}
STATES = {'on': 'Activado', 'off': 'Desactivado', 'unknown': 'No se sabe'}
CPU = '{percent} %'

SUMMARY = Plural('1 programa se inicia con tu computadora.', '{count} programas se inician con tu computadora.')
OFF = Plural('1 de ellos está desactivado {where}.', '{count} de ellos están desactivados {where}.')
WHERE_OFF = {'task_manager': 'en el Administrador de tareas',
             'task_scheduler': 'en el Administrador de tareas o en el Programador de tareas',
             'settings': 'en Ajustes del Sistema', 'other': 'en esta computadora'}
NOTHING = 'Nada se inicia con tu computadora.'
SERVICES = Plural('Windows también inicia 1 servicio en segundo plano por sí mismo. Solo se cuenta, no se lista: la '
                  'mayoría de los servicios son parte de Windows.',
                  'Windows también inicia {count} servicios en segundo plano por sí mismo. Solo se cuentan, no se '
                  'listan: la mayoría de los servicios son parte de Windows.')
WINDOWS_TASKS = 'Las tareas programadas del propio Windows no se listan.'
MAC_SYSTEM = 'Los trabajos de inicio propios de la Mac no se listan.'
REASONS = {
    'needs_admin': ('Algunos elementos de inicio no se muestran: esta computadora solo deja que los lean los '
                    'administradores, y la app nunca pide derechos de administrador.'),
    'startup_tasks': ('No se pudieron leer las tareas programadas, así que no se muestran las que se inician al '
                      'iniciar sesión.'),
    'startup_login_items': ('Los elementos de inicio de sesión que agregaste en Ajustes del Sistema no se muestran: la '
                            'Mac solo los lista a los administradores, y la app nunca pide derechos de administrador. '
                            'Puedes verlos en Ajustes del Sistema → General → Items de inicio de sesión.'),
    'startup_file_damaged': 'Algunos archivos de inicio no se pudieron entender, así que no se muestran.',
    'not_supported': 'Esta computadora no dice qué se inicia con ella.',
}

RUNNING = Plural('1 programa está corriendo en segundo plano y usa {memory} de memoria.',
                 '{count} programas están corriendo en segundo plano y usan {memory} de memoria en total.')
RUNNING_SHOWN = 'Se listan los {shown} que más memoria usan.'
RUNNING_NONE = 'Esta computadora no dice qué programas están corriendo.'
RUNNING_HIDDEN = 'Algunos programas del sistema no quisieron decir cuánto usan, así que no se cuentan por completo.'
