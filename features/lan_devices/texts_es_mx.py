"""Spanish (Mexico) texts of Home devices: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Dispositivos en casa'

INTRO = ('Muestra los dispositivos que hay ahora en la red de tu casa. Escanear saluda a cada dirección de tu red (hasta '
         '254) y muestra quién contesta. Solo mira: no cambia nada y no guarda nada.')
SCAN = 'Escanear'
CANCEL = 'Cancelar'
WORKING = 'Revisando la red de tu casa…'
FAILED = 'No se pudo terminar el escaneo. ({detail})'
HEADERS = {'name': 'Nombre', 'address': 'Dirección', 'hardware': 'Dirección física', 'note': 'Nota'}

STAGE_NETWORK = 'Buscando la red de tu casa…'
STAGE_HELLO = 'Saludando a cada dirección…'
STAGE_LISTEN = 'Esperando respuestas…'
STAGE_NAMES = 'Buscando nombres…'
STAGE_CONFIRM = 'Revisando qué dispositivos siguen ahí…'

NO_NAME = 'Sin nombre'
NO_HARDWARE = '–'
ROLES = {'this_computer': 'Esta computadora', 'router': 'Tu router'}
PRIVATE_HARDWARE = 'Dirección física privada (los celulares, tabletas y laptops usan una por privacidad)'

FOUND = Plural('Se encontró 1 dispositivo en la red de tu casa.', 'Se encontraron {count} dispositivos en la red de tu casa.')
NOTE_ASLEEP = 'Los dispositivos dormidos o apagados no aparecen, y no todos los dispositivos tienen nombre.'
NOTE_RECENT = 'Los dispositivos que se fueron en los últimos 20 minutos, más o menos, todavía pueden aparecer.'
NOTE_CAPPED = ('La red de tu casa es más grande de lo normal, así que solo se revisaron las 254 direcciones alrededor '
               'de esta computadora ({network}).')
REASONS = {
    'no_gateway': 'No se pudo revisar: ahora no estás en una red de casa.',
    'no_home_network': 'No se pudo revisar: esta computadora no está directamente en una red de casa.',
    'not_private': 'No se pudo revisar: esta red no usa direcciones de casa.',
    'local_network': 'No se pudo revisar: tu Mac no deja que la app hable con los dispositivos de tu red.',
    'not_supported': 'No se pudo revisar: esta computadora no comparte su lista de dispositivos cercanos.',
}
HELP = {
    'no_gateway': ('Esta computadora no tiene router en este momento. Conéctate a tu Wi-Fi o conecta el cable y luego '
                   'escanea de nuevo.'),
    'no_home_network': ('Esta computadora llega a tu router a través de una VPN. Apaga la VPN para escanear la red de '
                        'tu casa.'),
    'not_private': ('Las redes de casa usan direcciones que empiezan con 10., 172.16–31. o 192.168. La app solo revisa '
                    'redes de casa.'),
    'local_network': ('Si macOS te acaba de pedir permiso, permítelo y haz clic en Escanear de nuevo. Si no, '
                      'permítelo en Ajustes del Sistema → Privacidad y seguridad → Red local y luego haz clic en '
                      'Escanear de nuevo.'),
    'not_supported': '',
}

# ----- the page's states (redesign) -----
EMPTY_TITLE = 'Todavía no hay nada escaneado'
TRY_AGAIN = 'Inténtalo de nuevo'
