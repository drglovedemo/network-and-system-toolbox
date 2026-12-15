"""Spanish (Mexico) texts of Startup apps: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Programas de inicio'

INTRO = ('Muestra qué se inicia con tu computadora y qué se está ejecutando en segundo plano ahora mismo. Solo lee; no '
         'activa ni desactiva nada y no guarda nada.')
CHECK_AGAIN = 'Actualizar'
WORKING = 'Leyendo…'
FILTER_PLACEHOLDER = 'Filtrar por nombre, editor o programa'
FAILED = 'No se pudieron leer los programas de inicio. ({detail})'
STARTS_HEADING = 'Se inicia con tu computadora'
RUNNING_HEADING = 'En ejecución en segundo plano'
START_HEADERS = {'name': 'Nombre', 'publisher': 'Editor', 'starts': 'Se inicia', 'state': 'Estado', 'program': 'Programa'}
RUN_HEADERS = {'name': 'Programa', 'cpu': 'Procesador', 'memory': 'Memoria'}
UNKNOWN_PROGRAM = 'Programa desconocido'
COPIES = '{program} (×{count})'
NO_MATCH = 'Nada coincide con lo que escribiste.'

KINDS = {'sign_in': 'Se inicia cuando inicias sesión', 'any_sign_in': 'Se inicia cuando entra cualquier persona',
         'once': 'Se ejecuta una sola vez, en el próximo inicio de sesión', 'boot': 'Se inicia con la computadora',
         'task_sign_in': 'Programado al iniciar sesión', 'task_boot': 'Programado al encender la computadora'}
STATES = {'on': 'Activado', 'off': 'Desactivado', 'unknown': 'Desconocido'}
CPU = '{percent} %'

SUMMARY = Plural('1 programa se inicia con tu computadora.', '{count} programas se inician con tu computadora.')
OFF = Plural('1 de ellos está desactivado {where}.', '{count} de ellos están desactivados {where}.')
WHERE_OFF = {'task_manager': 'en el Administrador de tareas',
             'task_scheduler': 'en el Administrador de tareas o en el Programador de tareas',
             'settings': 'en Ajustes del Sistema', 'other': 'en esta computadora'}
SUMMARY_MAC = Plural('1 programa se inicia con tu Mac.', '{count} programas se inician con tu Mac.')
NOTHING = 'Nada se inicia con tu computadora.'
NOTHING_MAC = 'Nada se inicia con tu Mac.'
SERVICES = Plural('Windows también inicia 1 servicio en segundo plano por sí mismo. Solo se cuenta, no se lista: la '
                  'mayoría de los servicios son parte de Windows.',
                  'Windows también inicia {count} servicios en segundo plano por sí mismo. Solo se cuentan, no se '
                  'listan: la mayoría de los servicios son parte de Windows.')
WINDOWS_TASKS = ('Las tareas programadas del propio Windows no se listan. Las apps de Microsoft Store todavía no se '
                 'listan: el Administrador de tareas las muestra.')
MAC_SYSTEM = 'Las tareas de inicio propias de la Mac no se listan.'
REASONS = {
    'needs_admin': ('Algunos elementos de inicio no se muestran: esta computadora solo deja que los lean los '
                    'administradores, y la app nunca pide permisos de administrador.'),
    'startup_tasks': ('No se pudieron leer las tareas programadas, así que no se muestran las que se inician al '
                      'iniciar sesión.'),
    'startup_login_items': ('Los ítems de inicio de sesión definidos en Ajustes del Sistema no se listan aquí: la Mac '
                            'solo los muestra a los administradores, y la app nunca pide permisos de administrador. '
                            'Puedes verlos en Ajustes del Sistema → General → Ítems de inicio de sesión (en las '
                            'versiones nuevas de macOS se llama “Ítems de inicio de sesión y extensiones”).'),
    'startup_file_damaged': 'Algunos archivos de inicio no se pudieron entender, así que no se muestran.',
    'not_supported': 'Esta computadora no dice qué se inicia con ella.',
}

RUNNING = Plural('1 programa se está ejecutando en segundo plano.', '{count} programas se están ejecutando en segundo plano.')
RUNNING_SHOWN = 'Se listan los {shown} que más memoria usan.'
RUNNING_NONE = 'Esta computadora no dice qué programas se están ejecutando.'
RUNNING_HIDDEN = 'Algunos programas del sistema no informan cuánto usan, así que no se cuentan por completo.'
