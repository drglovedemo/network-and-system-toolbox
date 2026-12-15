"""Spanish (Mexico) texts of the Latency monitor: same names, same {fields}. Informal "tú"."""

TITLE = 'Latencia'

MEASURING = 'Midiendo…'
SAMPLE_FAILED = 'No se pudieron enviar los pings en este momento. Se vuelve a intentar cada segundo. ({detail})'
ALL_GOOD = 'Tu conexión es estable: el router responde en {router} ms e internet en {internet} ms.'
ROUTER_DOWN = ('Tu computadora no puede comunicarse con tu router. Revisa que el router esté encendido y que tu Wi-Fi '
               'o tu cable estén conectados.')
ROUTER_BAD = ('El problema está en tu red de casa: en el camino al router, {detail}. Acércate más al router, usa un '
              'cable o reinicia el router.')
INTERNET_DOWN = ('Tu red de casa funciona, pero internet no responde. El problema está después del router, en la '
                 'conexión con tu proveedor de internet. Reinicia el router; si sigue igual, contacta a tu proveedor de internet.')
INTERNET_BAD = ('Tu red de casa está bien, pero en el camino a internet, {detail}. El problema está después del '
                'router: tu proveedor de internet o la ruta hacia el servidor.')
UNSURE_DOWN = ('Internet no responde y no se pudo revisar el router. Asegúrate de que esta computadora esté conectada '
               'a tu Wi-Fi o a un cable y de que tu router esté encendido.')
UNSURE_BAD = ('En el camino a internet, {detail}. No se pudo revisar el router, así que la app no puede saber si la '
              'causa es tu red de casa o tu proveedor de internet.')
UNSURE_GOOD = ('Internet responde en {ms} ms. No se pudo revisar el router, así que no se probó la red de casa.')
DETAIL_LOSS = 'se pierde el {percent} % de los pings'
DETAIL_SLOW = 'los pings tardan {ms} ms'
DETAIL_AND = '{first} y {second}'

ROUTER_NAME = 'Tu router'
PUBLIC_NAME = 'Internet'
NO_ADDRESS = 'no encontrado'
NOT_READ = '–'
MS = '{ms} ms'
NO_ANSWER = 'sin respuesta'
VALUE = 'Ahora {latest} · promedio {average} ms · {loss} % perdido'
VALUE_NONE = 'Ahora {latest} · {loss} % perdido'
OK = 'Normal.'
ROW_DOWN = 'Ninguno de los últimos pings recibió respuesta.'
ROUTER_SILENT = ('El router no responde a los pings. Muchos no lo hacen, e internet funciona, así que no es un '
                 'problema.')

RANGES = {'60': 'Último minuto', '300': 'Últimos 5 minutos', '3600': 'Última hora'}
RANGE_LABEL = 'Mostrar'
LEGEND_ROUTER = 'Router'
LEGEND_PUBLIC = 'Internet'
CONNECTION_KINDS = {'wifi': 'Wi-Fi', 'wired': 'cable', 'other': 'otra (VPN o datos del celular)', 'unknown': 'desconocida'}
HISTORY_NOTE = 'Mientras esta página está abierta, se guarda un resumen por minuto en el historial.'

INTRO = ('Envía cada segundo un mensaje de prueba pequeño (un “ping”) a tu router y a internet, y muestra cuánto tarda '
         'cada respuesta. Así sabes si la lentitud viene de tu red de casa o de tu proveedor de internet. No se cambia '
         'nada.')
TABLE_HEAD = {'status': 'Estado', 'check': 'Revisión', 
              'result': 'Resultado', 'healthy': 'Rango ideal', 'where': 'Dónde está'}
CHECKING = 'Midiendo…'
HEALTHY_INLINE = 'Ideal: {range}'
ROUTER_DELAY = 'Router: retraso'
ROUTER_LOSS = 'Router: pings perdidos'
PUBLIC_DELAY = 'Internet: retraso'
PUBLIC_LOSS = 'Internet: pings perdidos'
DELAY_VALUE = '{average} ms en promedio · ahora {latest}'
NOW_ONLY = 'Ahora {latest}'
LOSS_VALUE = '{percent} % ({lost} de {sent})'
PERCENT = '{n} %'
HEALTHY_DELAY = 'menos de {ms} ms en promedio'
HEALTHY_LOSS = 'menos de {percent} % perdido'
SLOW_REASON = 'Los pings tardan {ms} ms en promedio.'
LOSS_REASON = '{lost} de los últimos {sent} pings no recibieron respuesta.'
META = 'Conexión: {kind} · se juzga con el último minuto de pings'
LOADING_TEXT = 'El primer resultado llega después de {total} pings, uno por segundo.'
CHART_HEADING = 'Retraso en el tiempo'
LEGEND_LOST_PUBLIC = 'Perdidos, internet (cantidad)'
LEGEND_LOST_ROUTER = 'Perdidos, router'
LEGEND_HEALTHY = 'Ideal para internet (menos de {ms} ms)'
LOST_COUNT = '{count} perdidos'
AXIS_SECONDS = '%d s'
AXIS_MINUTES = '%d min'

REASONS = {
    'no_gateway': 'No se encontró el router: esta computadora no está conectada a una red, o una VPN lo oculta.',
    'no_ping': 'Esta computadora no deja que la app envíe pings.',
    'not_supported': 'No disponible en esta computadora.',
}

SETTINGS_TITLE = 'Monitor de latencia'
TARGET_ROUTER = 'Dirección del router'
TARGET_ROUTER_HINT = 'Déjala vacía para usar el router que usa esta computadora.'
TARGET_PUBLIC = 'Servidor público'
TARGET_PUBLIC_HINT = 'Una dirección IPv4, como 1.1.1.1 (Cloudflare) u 8.8.8.8 (Google).'
STANDARD_TARGETS = 'Usar las direcciones estándar'
SAVED = 'Guardado. El monitor lo usa desde el siguiente ping.'
INVALID = '“{text}” no es una dirección IPv4: cuatro números del 0 al 255 separados por puntos, como 192.168.1.1.'
