"""Spanish (Mexico) texts of ``features/wizard/texts.py``: same names, same {fields}. Informal "tú"."""

TITLE = 'Internet lento'
JOB_TITLE = 'Revisión de internet lento'
START = '¿Por qué mi internet está lento?'
AGAIN = 'Revisar de nuevo'
CANCEL = 'Cancelar'
INTRO = ('Revisa tu conexión paso a paso y se detiene en el primer problema que encuentra: la conexión, tu router, el '
         'internet más allá de él, el DNS y al final una prueba de velocidad comparada con las anteriores. Tarda como un '
         'minuto; la prueba de velocidad usa toda tu conexión durante unos 45 segundos. No se cambia nada en tu '
         'computadora.')
CANCELLED = 'Revisión cancelada. No se cambió ni se guardó nada.'
FAILED = 'La revisión no pudo terminar. {detail}'
WHAT_TO_DO = 'Qué hacer'

STEP_NAMES = {'link': 'Conexión', 'wifi': 'Señal de Wi-Fi', 'router': 'Tu router', 'internet': 'Internet',
              'dns': 'DNS', 'speed': 'Velocidad'}
WAITING = 'En espera'
CHECKING = 'Revisando…'
NOT_CHECKED = 'Sin revisar'
SKIPPED = 'No hizo falta: el problema se encontró antes.'
STEP_MESSAGES = {'link': 'Revisando la conexión…', 'router': 'Haciendo ping a tu router ({address})…',
                 'internet': 'Haciendo ping a internet ({address})…', 'dns': 'Preguntando a los servidores DNS…',
                 'speed': 'Iniciando una prueba de velocidad…'}
VALUE_JOIN = ' · '

REASONS = {
    'no_gateway': ('Esta computadora no conoce la dirección de ningún router (es común con una VPN), así que solo se '
                   'revisa internet.'),
    'not_supported': 'Esta computadora no lo indica.',
    'no_ping': ('Esta computadora no deja que la app haga ping sin permisos de administrador, así que esto no se pudo '
                'revisar.'),
    'no_wifi': 'El adaptador de Wi-Fi no indicó ninguna conexión.',
    'wifi_location': ('Tu computadora solo muestra los detalles del Wi-Fi a las apps que pueden usar tu ubicación, y esta '
                      'app no la pide. Las demás revisiones funcionan igual.'),
}

CONNECTED = {'wifi': 'Conectada por Wi-Fi.', 'wired': 'Conectada por cable.',
             'other': 'Conectada por una VPN, un módem móvil u otro tipo de adaptador.',
             'unknown': 'Conectada (no se sabe de qué tipo es la conexión).'}
ROUTER_AT = 'Router {address}'
NO_ROUTER_ADDRESS = 'Sin dirección de router'
NOT_CONNECTED_ROW = 'No está conectada a ninguna red.'
LINK_UNKNOWN = 'No se pudo saber si esta computadora está conectada. {reason}'

WIFI_GOOD = 'Buena señal.'
WIFI_WEAK = 'Señal débil: la conexión puede ir lenta o cortarse.'
WIFI_VERY_WEAK = 'Señal muy débil: la conexión será lenta y poco confiable.'
WIFI_NO_SIGNAL = 'No se indica la intensidad de la señal.'
WIFI_SIGNAL = 'Señal {signal} %'
WIFI_DBM = '{rssi} dBm'
WIFI_RATE = 'velocidad del enlace {rate} Mbps'

PING_GOOD = 'Responde rápido, sin pérdidas.'
PING_VALUE = 'Promedio {average} ms · {lost} de {sent} pings perdidos'
PING_VALUE_NONE = 'Sin respuesta · {lost} de {sent} pings perdidos'
NO_ANSWER = 'No responde.'
DETAIL_LOSS = 'se pierde el {percent} % de los pings'
DETAIL_SLOW = 'los pings tardan {ms} ms en promedio'
DETAIL_AND = '{first} y {second}'
ROUTER_SILENT = 'No responde a los pings. Muchos routers los ignoran, así que esto solo no es un problema.'
ROUTER_SILENT_TYPED = ('No responde a los pings. Muchos routers los ignoran, pero escribiste esta dirección en '
                       'Configuración → Monitor de latencia: revisa que sea la de tu router.')

DNS_ROWS = {
    'good': 'Responde rápido y coincide con los servidores públicos.',
    'public_only': 'Los servidores públicos responden; no se conocen los servidores DNS propios de tu computadora.',
    'system_down': 'Tu DNS no responde.',
    'system_slow': 'Lento: un servidor público es mucho más rápido.',
    'system_different': 'Da respuestas distintas a las de los servidores públicos.',
    'slow_everywhere': 'Todos los servidores DNS responden lento.',
    'none_answered': 'Ningún servidor DNS responde.',
    'not_found': 'Las respuestas no parecen correctas.',
}
DNS_YOURS = 'El tuyo: {ms} ms'
DNS_YOURS_NONE = 'El tuyo: sin respuesta'
DNS_PUBLIC = 'público más rápido: {name} {ms} ms'

SPEED_VALUE = 'Descarga {down} Mbps · subida {up} Mbps · ping {ping} ms'
USUAL_VALUE = 'Normalmente {down} / {up} Mbps ({count} pruebas por {kind} en los últimos 90 días)'
FEW_TESTS = 'No hay suficientes pruebas anteriores por {kind} para comparar ({count} de {need}).'
AS_USUAL = 'Más o menos igual de rápida que siempre.'
BELOW_DOWNLOAD = 'La descarga está como un {percent} % por debajo de lo normal ({usual} Mbps).'
BELOW_UPLOAD = 'La subida está como un {percent} % por debajo de lo normal ({usual} Mbps).'
CONNECTION_WORDS = {'wifi': 'Wi-Fi', 'wired': 'cable', 'other': 'una VPN o conexión móvil',
                    'unknown': 'esta conexión'}
SPEED_NOT_INSTALLED = ('Sin medir: la prueba de velocidad necesita librespeed-cli. Instálalo en la página Prueba de '
                       'velocidad o en Configuración.')
SPEED_FAILED = 'Sin medir. {detail}'
HISTORY_FAILED = 'No se pudo comparar con las pruebas anteriores. {detail}'

NOT_CONNECTED = 'No estás conectado a ninguna red, así que no hay internet.'
ROUTER_DOWN = ('Tu router no responde y no hay internet: el problema está en tu red de casa (el router, su cable o el '
               'Wi-Fi).')
ROUTER_BAD = 'El problema está en tu red de casa: en el camino a tu router {detail}.'
WEAK_WIFI_REASON = 'Tu señal de Wi-Fi es débil ({signal} %), lo que probablemente lo explica.'
INTERNET_DOWN = ('Tu router funciona, pero internet no responde: el problema está más allá de tu router, con tu '
                 'proveedor de internet.')
INTERNET_BAD = 'Tu router funciona, pero más allá de él {detail}: el problema está con tu proveedor de internet.'
UNSURE_DOWN = ('Internet no responde. No se pudo revisar tu router, así que el problema puede estar en tu red de casa o '
               'con tu proveedor de internet.')
UNSURE_BAD = ('En el camino a internet {detail}. No se pudo revisar tu router, así que el problema puede estar en tu '
              'red de casa o con tu proveedor de internet.')
DNS_DOWN = ('El servidor DNS de tu computadora no responde, mientras que los públicos sí: los sitios no se pueden '
            'encontrar por su nombre aunque la conexión funcione.')
DNS_SLOW = ('Tu DNS tarda {ms} ms en responder, mientras que {name} tarda {fast} ms. Cada sitio nuevo espera esto, así '
            'que las páginas tardan en empezar a cargar.')
DNS_DIFFERENT = ('Tu servidor DNS da respuestas distintas a las de los públicos: puede estar filtrando sitios (control '
                 'parental, bloqueo de anuncios) o estar mal configurado.')
DNS_SLOW_EVERYWHERE = ('Todos los servidores DNS responden lento (el tuyo: {ms} ms), así que la conexión misma tarda en '
                       'responder.')
DNS_NONE = ('Ningún servidor DNS responde, ni siquiera los públicos, aunque los pings sí pasan: algo bloquea el DNS (un '
            'firewall, una VPN o un programa de seguridad).')
DNS_NOT_FOUND = 'Los servidores DNS dicen que el nombre de prueba no existe, así que no se puede confiar en sus respuestas.'
WIFI_HINT = ('Todo funciona, pero tu señal de Wi-Fi es débil ({signal} %): eso puede hacer que la conexión vaya lenta o '
             'se corte a ratos.')
ALL_GOOD = 'No se encontró ningún problema: la conexión, tu router, internet y el DNS funcionan. {speed}'
ALL_GOOD_NO_SPEED = ('No se encontró ningún problema en la conexión, tu router, internet y el DNS. No se midió la '
                     'velocidad.')
ALL_GOOD_UNCHECKED = ('No se encontró ningún problema: la conexión, internet y el DNS funcionan; no se pudo revisar tu '
                      'router (ve abajo). {speed}')
ALL_GOOD_NO_SPEED_UNCHECKED = ('No se encontró ningún problema en la conexión, internet y el DNS; no se pudo revisar tu '
                               'router (ve abajo). No se midió la velocidad.')
NOTHING_CHECKED = 'La app no pudo revisar lo suficiente para encontrar la causa. Los motivos están en la lista de abajo.'

ADVICE_NOT_CONNECTED = ('Conecta el cable de red o únete a tu red Wi-Fi. Si ya estás conectado y esto sigue, reinicia el '
                        'router.')
ADVICE_ROUTER_DOWN = ('Reinicia el router: desconéctalo, espera 30 segundos, vuelve a conectarlo y dale dos minutos. '
                      'Revisa el cable o el Wi-Fi. Si los demás dispositivos funcionan bien, reinicia esta computadora.')
ADVICE_HOME_WIFI = ('Acércate al router o aléjate de paredes y metal, o prueba con un cable para comparar. Reiniciar el '
                    'router también puede ayudar.')
ADVICE_HOME_WIRED = 'Prueba otro cable de red u otro puerto del router y luego reinicia el router.'
ADVICE_INTERNET_DOWN = ('Reinicia el router o módem una vez. Si internet sigue sin funcionar, revisa la página de fallas '
                        'de tu proveedor o llámale.')
ADVICE_INTERNET_BAD = ('Vuelve a revisar en un rato. Si sigue pasando, avísale a tu proveedor; la gráfica del Monitor de '
                       'latencia muestra cuándo pasa.')
ADVICE_UNSURE = 'Reinicia el router. Si no ayuda, contacta a tu proveedor de internet.'
ADVICE_DNS_DOWN = ('Reinicia el router (normalmente es el que da el DNS). Si vuelve a pasar, pon un DNS público como '
                   'Cloudflare (1.1.1.1) en la configuración de tu router o de red.')
ADVICE_DNS_SLOW = 'Considera usar {name} ({address}) como tu DNS, en la configuración de tu router o de red.'
ADVICE_DNS_DIFFERENT = ('Si tú no pusiste ningún filtro, pon un DNS público como Cloudflare (1.1.1.1) en la '
                        'configuración de tu router o de red.')
ADVICE_DNS_SLOW_EVERYWHERE = 'Vuelve a revisar en un rato. Si sigue lento, reinicia el router.'
ADVICE_DNS_NONE = ('Pausa tu VPN o programa de seguridad y vuelve a revisar. Si sigue fallando, reinicia el router.')
ADVICE_SPEED_WIFI = ('Vuelve a probar cerca del router o con un cable. Si sigue lento, reinicia el router y luego '
                     'contacta a tu proveedor: la página Prueba de velocidad guarda el historial para mostrárselo.')
ADVICE_SPEED = ('Reinicia el router. Si sigue lento, contacta a tu proveedor: la página Prueba de velocidad guarda el '
                'historial para mostrárselo.')
ADVICE_ALL_GOOD = ('Si aun así se siente lento, puede ser un sitio, un programa u otro dispositivo usando la conexión. '
                   'Vuelve a revisar cuando pase.')
ADVICE_NO_SPEED = 'Para comparar también la velocidad, instala librespeed-cli en la página Prueba de velocidad y vuelve a revisar.'
ADVICE_SPEED_FAILED = 'Vuelve a revisar en un momento para medir también la velocidad.'
ADVICE_ALL_GOOD_UNCHECKED = ('No se encontró ningún problema: la conexión, internet y el DNS funcionan; no se pudo revisar tu '
                      'router (ve abajo). {speed}')
ALL_GOOD_NO_SPEED_UNCHECKED = ('No se encontró ningún problema en la conexión, internet y el DNS; no se pudo revisar tu '
                               'router (ve abajo). No se midió la velocidad.')
NOTHING_CHECKED = 'Vuelve a revisar; si sigue fallando, los motivos de abajo dicen qué no indicó la computadora.'
