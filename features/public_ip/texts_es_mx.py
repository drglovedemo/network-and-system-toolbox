"""Spanish (Mexico) texts of Public IP and leak check: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'IP pública'

INTRO = ('Muestra la dirección con la que internet te ve, si parece haber una VPN activa y si tus consultas DNS pasan '
         'por ella. Haz clic en Revisar: la app le hace una pregunta a Cloudflare (1.1.1.1) por una conexión segura. '
         'Cloudflare ve tu dirección IP pública, la hora y el nombre del programa “Health-Multitool”. No se guarda '
         'nada.')
CHECK = 'Revisar'
CANCEL = 'Cancelar'
WORKING = 'Preguntando a Cloudflare…'
FAILED = 'No se pudo hacer la revisión. ({detail})'
NAMES = {'ip': 'IP pública', 'vpn': 'VPN', 'dns': 'Consultas DNS'}
OK = 'Normal.'
NOT_READ = '–'

COUNTRY = 'País: {country}'
WARP_ON = 'Cloudflare WARP está activo'
VPN_ON = 'Parece activa'
VPN_OFF = 'Parece inactiva'
VPN_UNKNOWN = 'No se puede saber'
VPN_ON_DETAIL = 'Tu tráfico de internet sale por un adaptador de VPN.'
VPN_WARP_DETAIL = 'Cloudflare dice que tu tráfico pasa por su túnel WARP.'
VPN_OFF_DETAIL = ('Tu tráfico de internet sale por tu conexión normal. Esta revisión no puede ver una VPN que solo '
                  'lleva una parte de tu tráfico.')
VPN_UNKNOWN_DETAIL = 'Esta computadora no dice por qué conexión sale tu tráfico de internet.'
DNS_THROUGH_VPN = 'Por la VPN'
DNS_OUTSIDE = 'Fuera de la VPN'
DNS_NO_VPN = 'No hay VPN activa'
DNS_UNSURE = 'No se puede saber'
SERVER_LINE = '{address}: {route}'
ROUTES = {
    'vpn': 'por la VPN',
    'normal': 'por tu conexión normal',
    'local': 'lo atiende un programa de esta computadora',
    'unknown': 'esta computadora no lo dice',
}
NO_DNS = 'Esta computadora no tiene ningún servidor DNS configurado, así que no hay nada que revisar.'
DNS_NEEDS_VPN_STATE = 'Sin saber si hay una VPN activa, no se pueden juzgar los servidores DNS.'
DNS_WARP = 'WARP maneja el DNS dentro de su propio software, y esta revisión no puede verlo.'
DNS_UNSURE_WHY = ('Algunas de tus consultas DNS las atiende un programa de esta computadora o una dirección que esta no puede '
                  'ubicar, así que esta revisión no puede saber por dónde salen.')
DNS_LEAK_SHORT = 'Estas consultas salen por tu conexión normal, no por la VPN.'

FETCH_ERRORS = {
    'offline': 'No se pudo llegar a Cloudflare, así que no se pudo leer tu IP pública. Revisa que tengas conexión a internet.',
    'timeout': 'Cloudflare no respondió a tiempo, así que no se pudo leer tu IP pública. Revisa que tengas conexión a internet.',
    'secure': ('Falló la conexión segura con Cloudflare, así que no se pudo leer tu IP pública. Una fecha u hora '
               'incorrecta en esta computadora, o un filtro en la red, pueden causarlo.'),
    'refused': 'Cloudflare rechazó la pregunta, así que no se pudo leer tu IP pública.',
    'bad_answer': 'Cloudflare respondió algo que la app no entiende, así que no se pudo leer tu IP pública.',
}

DNS_LEAK = Plural(
    'Parece haber una VPN activa, pero esta computadora le pregunta al servidor DNS {servers} por tu conexión normal, '
    'no por la VPN. Tu proveedor de internet podría ver los nombres de los sitios que visitas (una fuga de DNS). '
    'Revisa la configuración de DNS de la VPN.',
    'Parece haber una VPN activa, pero esta computadora les pregunta a los servidores DNS {servers} por tu conexión '
    'normal, no por la VPN. Tu proveedor de internet podría ver los nombres de los sitios que visitas (una fuga de '
    'DNS). Revisa la configuración de DNS de la VPN.')
SUMMARY_NO_VPN = 'No parece haber una VPN activa. Internet te ve en {ip}.'
SUMMARY_VPN_GOOD = 'Parece haber una VPN activa y tus consultas DNS pasan por ella. Internet te ve en {ip}.'
SUMMARY_VPN_UNSURE = ('Parece haber una VPN activa, pero esta revisión no puede saber por dónde salen tus consultas '
                      'DNS. Internet te ve en {ip}.')
SUMMARY_UNKNOWN = 'Esta computadora no dice si hay una VPN activa. Internet te ve en {ip}.'

# ----- the page's states and its report table (redesign) -----
EMPTY_TITLE = 'Todavía no se ha revisado'
TRY_AGAIN = 'Inténtalo de nuevo'
HEAD_STATUS = 'Estado'
HEAD_CHECK = 'Revisión'
HEAD_RESULT = 'Resultado'
HEAD_DETAILS = 'Detalles'
