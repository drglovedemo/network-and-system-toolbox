"""Spanish (Mexico) texts of the DNS tools: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'DNS'

NAME_LABEL = 'Nombre'
NAME_PLACEHOLDER = 'example.com'
SERVER_LABEL = 'Preguntar a'
LOOK_UP = 'Buscar'
COMPARE = 'Comparar servidores DNS'
WORKING = 'Preguntando…'
CANCEL = 'Cancelar'
EMPTY_NAME = 'Escribe primero un nombre, como example.com.'
BAD_NAME = '“{text}” no es un nombre que el DNS pueda buscar.'
FAILED = 'No se pudo hacer la consulta. ({detail})'

SYSTEM_SERVER = 'El DNS de tu computadora ({address})'
PUBLIC_SERVER = '{name} ({address})'
ADDRESS_KIND = {'A': 'IPv4', 'AAAA': 'IPv6'}

MS = '{ms} ms'
TYPICAL = 'normalmente {ms} ms'
FAILED_OF = '{failed} de {total} fallaron'
NO_ANSWER_SHORT = 'sin respuesta'
NOT_READ = '–'
OK = 'Normal.'
ROW_SAME = 'La misma respuesta que el DNS de tu computadora.'
ROW_DIFFERENT = 'Direcciones distintas a las que recibe el DNS de tu computadora.'
ROW_SLOW = 'Tarda en responder.'

ERRORS = {
    'nxdomain': 'El servidor DNS dice que este nombre no existe.',
    'no_answer': 'El nombre existe, pero no tiene una dirección de este tipo.',
    'timeout': 'El servidor DNS no respondió a tiempo.',
    'refused': 'El servidor DNS se negó a responder o no pudo averiguarlo.',
    'failed': 'No se pudo enviar la consulta (no hay red, o el nombre no es válido).',
}

RESOLVED = Plural('Se encontró “{name}”: 1 dirección en {ms} ms.', 'Se encontró “{name}”: {count} direcciones en {ms} ms.')
TOO_SLOW = 'Es lento: las páginas web se sienten lentas cuando cada nombre nuevo tarda tanto.'
NOT_FOUND = 'El servidor DNS dice que “{name}” no existe. Revisa cómo está escrito.'
NO_ADDRESSES = '“{name}” existe, pero no tiene dirección IPv4 ni IPv6.'
NO_ANSWER = '{server} no respondió para “{name}”: {reason}'

ALL_GOOD = 'El DNS funciona: el DNS de tu computadora responde en {ms} ms y coincide con los servidores públicos.'
PUBLIC_ONLY_GOOD = ('Los servidores DNS públicos responden bien. No se encontraron los servidores DNS propios de tu '
                    'computadora, así que no se compararon.')
SYSTEM_DOWN = ('El DNS de tu computadora no responde, pero los servidores DNS públicos sí. El problema es el servidor '
               'DNS que usa tu computadora (normalmente tu router o tu proveedor de internet). Los sitios web no se '
               'abrirán por su nombre.')
SYSTEM_SLOW = ('El DNS de tu computadora es lento ({ms} ms), mientras que {name} responde en {fast} ms. Las páginas '
               'cargan despacio porque cada nombre nuevo tarda en buscarse.')
SYSTEM_SLOW_ALONE = 'El DNS de tu computadora es lento ({ms} ms), y los servidores públicos no son mucho más rápidos.'
SYSTEM_DIFFERENT = ('El DNS de tu computadora da direcciones distintas a las de todos los servidores públicos. Puede '
                    'ser normal en sitios que se adaptan a tu ubicación; si los sitios se abren mal, la causa puede '
                    'ser un filtro o una respuesta guardada que ya está vieja.')
NONE_ANSWERED = ('Ningún servidor DNS respondió. Si los sitios web tampoco se abren, el problema es la conexión: '
                 'revisa la página de Latencia.')
NO_SERVERS = 'No hay servidores DNS a los que preguntar.'

# ----- the page's states and its report table (redesign) -----
INTRO = ('El DNS es la agenda de internet: convierte un nombre como example.com en una dirección. Escribe un nombre '
         'para ver qué tan rápido y qué tan bien responde el DNS de tu computadora, o compáralo con servidores DNS '
         'públicos. Buscar solo pregunta; no cambia nada y no guarda nada.')
EMPTY_TITLE = 'Todavía no has buscado nada'
TRY_AGAIN = 'Inténtalo de nuevo'
HEAD_STATUS = 'Estado'
HEAD_KIND = 'Tipo de dirección'
HEAD_SERVER = 'Servidor DNS'
HEAD_TIME = 'Tiempo'
HEAD_RANGE = 'Rango ideal'
HEALTHY_MS = 'menos de {ms} ms'
HEAD_WHERE = 'Dónde queda'
ADDRESSES_LINE = 'Direcciones: {addresses}'
