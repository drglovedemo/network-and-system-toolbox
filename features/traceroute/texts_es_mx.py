"""Spanish (Mexico) texts of Traceroute: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Traceroute'

INTRO = ('Sigue el camino que recorren tus datos hasta un sitio, una parada (salto) a la vez, y muestra dónde se '
         'vuelve lento. Escribe un sitio o una dirección y haz clic en Trazar. Solo envía paquetes de prueba '
         'pequeños, como el ping.')
NAME_LABEL = 'Sitio'
NAME_PLACEHOLDER = 'example.com'
TRACE = 'Trazar'
CANCEL = 'Cancelar'
WORKING = 'Trazando el camino…'
HOP_WORKING = 'Revisando el salto {number}…'
EMPTY_NAME = 'Escribe primero un sitio, como example.com.'
FAILED = 'No se pudo trazar el camino. ({detail})'
HEADER_HOP = 'Salto'
HEADER_ADDRESS = 'Dirección'
HEADER_DELAY = 'Retraso'

NO_ADDRESS = '–'
NO_ANSWER = 'sin respuesta'
MS = '{ms} ms'
UNANSWERED = '{lost} de {sent} sin respuesta'
NOTES = {
    'router': 'Tu router',
    'jump': 'Aquí el retraso salta',
    'site': 'El sitio',
    'stop': 'Aquí no hay camino',
    'silent': 'No responde (es normal)',
}

RESOLVE_ERRORS = {
    'nxdomain': 'El servidor DNS dice que “{name}” no existe. Revisa cómo está escrito.',
    'no_answer': '“{name}” no tiene dirección IPv4, y esta herramienta solo sigue caminos IPv4.',
    'ipv6': 'Esta herramienta solo sigue caminos IPv4: escribe un nombre o una dirección IPv4 como 192.0.2.1.',
    'timeout': 'Ningún servidor DNS respondió, así que no se pudo buscar “{name}”. La página de DNS te puede dar más información.',
    'refused': 'Los servidores DNS se negaron a buscar “{name}”. La página de DNS te puede dar más información.',
    'failed': 'No se pudo buscar “{name}” (no hay red, o el nombre no es válido).',
}

REASONS = {
    'no_ping': 'Esta computadora no deja que la app envíe paquetes de prueba sin permisos de administrador, así que no '
               'se puede trazar el camino. La app nunca pide permisos de administrador.',
    'not_supported': 'Esta computadora no tiene forma de trazar un camino.',
    'default': 'No se pudo trazar el camino en esta computadora.',
}

NOT_CONNECTED = ('Esta computadora no está conectada a una red, así que no hay camino que seguir. Revisa el Wi-Fi o el '
                 'cable.')
NOTHING_ANSWERED = ('Ningún salto del camino respondió a los paquetes de prueba. Algunas redes los bloquean a '
                    'propósito, así que esto, por sí solo, no significa que la conexión esté caída. Si las páginas web abren, '
                    'todo está bien.')
HOME_SLOW = ('Tu router tarda {ms} ms en responder (una red de casa en buen estado está por debajo de 10 ms). La lentitud está '
             'dentro de tu red de casa: el Wi-Fi, el cable o el propio router.')
BLOCKED = 'El camino se detiene en el salto {number} ({address}): ese router dice que no hay camino hacia “{name}”.'
BLOCKED_HOME = 'Es tu propio router, así que revisa el router y tu conexión a internet.'
BLOCKED_BEYOND = 'Está más allá de tu router: tu proveedor de internet o una red más adelante en el camino.'
PATH_GOOD = Plural('El camino a “{name}” está bien: 1 salto y {ms} ms para llegar.',
                   'El camino a “{name}” está bien: {count} saltos y {ms} ms para llegar.')
QUIET = ('El camino a “{name}” se queda en silencio después del salto {number} ({address}). Muchos servidores y redes '
         'ignoran los paquetes de prueba a propósito, así que esto, por sí solo, no es un problema. Si el sitio abre, '
         'todo está bien.')
SLOW = 'El camino a “{name}” es lento: {ms} ms para llegar.'
SLOW_QUIET = ('El camino a “{name}” es lento: {ms} ms en el salto {number}, donde se queda en silencio (muchos '
              'servidores ignoran los paquetes de prueba).')
SLOW_LONG = 'El camino a “{name}” es lento y largo: {ms} ms después de {number} saltos, y todavía no se llegó al sitio.'
TOO_LONG = ('El camino a “{name}” tiene más de {count} saltos, así que el trazado se detuvo antes de llegar. Eso puede '
            'ser normal en un sitio muy lejano.')
SLOW_GRADUAL = 'El retraso se va sumando a lo largo del camino, así que ningún salto en particular tiene la culpa.'
JUMP_AT = 'La mayor parte del retraso se suma en el salto {number} ({address}), donde sube {rise} ms.'
BEYOND_ROUTER = 'Eso está más allá de tu router: tu proveedor de internet o una red más adelante en el camino.'
HOME_FINE = 'Tu red de casa está bien ({ms} ms hasta el router).'

# ----- the page's states (redesign) -----
EMPTY_TITLE = 'Todavía no has trazado ninguna ruta'
TRY_AGAIN = 'Inténtalo de nuevo'
