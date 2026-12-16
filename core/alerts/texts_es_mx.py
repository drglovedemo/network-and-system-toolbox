"""Spanish (Mexico) texts of tray mode: same names, same {fields}. Informal "tú"."""
from core.language import Plural

OPEN = 'Abrir Health Multitool'
PAUSE = 'Pausar la vigilancia'
RESUME = 'Reanudar la vigilancia'
QUIT = 'Salir'
STATUS_STARTING = 'Haciendo la primera revisión…'
STATUS_OK = 'Todo bien. Última revisión {time}.'
STATUS_PAUSED = 'La vigilancia está en pausa.'
STATUS_PROBLEMS = Plural('1 problema ahora: {names}', '{count} problemas ahora: {names}')
TOOLTIP = 'Health Multitool: {status}'
HIDDEN_TITLE = 'Health Multitool sigue abierto'
HIDDEN_BODY = '{where} Haz clic derecho en el icono y elige Salir para cerrarlo por completo.'
WHERE_TRAY = ('Sigue vigilando desde el área de notificaciones junto al reloj (Windows puede dejar el icono detrás de '
              'la flecha).')
WHERE_MENU_BAR = 'Sigue vigilando desde la barra de menús en la parte de arriba de la pantalla.'
TRAY_MISSING = ('Esta computadora no muestra iconos en la bandeja ni en la barra de menús, así que la ventana sigue '
                'abierta cuando la cierras.')

TITLES = {
    'router': 'Tu router no responde',
    'internet': 'Internet no responde',
    'slow': 'Internet está lento o pierde datos',
    'disk': 'La unidad {name} está casi llena',
    'battery_low': 'La batería está casi vacía',
    'battery_worn': 'La batería está gastada',
}
SHORT_NAMES = {
    'router': 'el router no responde',
    'internet': 'internet no responde',
    'slow': 'internet lento',
    'disk': 'la unidad {name} casi llena',
    'battery_low': 'batería casi vacía',
    'battery_worn': 'batería gastada',
}
BODIES = {
    'router': 'Tu computadora no llega a tu router y tampoco hay internet. Revisa que el router esté encendido y que '
              'tu Wi-Fi o tu cable estén conectados.',
    'internet': 'Tu red doméstica funciona, pero nada responde después de tu router. Reinicia el router; si sigue '
                'igual, llama a tu proveedor de internet.',
    'internet_unsure': 'Internet no responde y no se pudo revisar el router. Asegúrate de que esta computadora esté '
                       'conectada a tu Wi-Fi o a un cable.',
    'slow_delay': 'Los pings a internet tardan {ms} ms en promedio. Las llamadas y el video pueden entrecortarse.',
    'slow_loss': 'Se pierde el {loss} % de los pings a internet. Las llamadas y el video pueden entrecortarse.',
    'slow_both': 'Los pings tardan {ms} ms en promedio y se pierde el {loss} % de ellos. Las llamadas y el video '
                 'pueden entrecortarse.',
    'disk': 'Solo queda libre el {percent} %. Libera espacio pronto: las actualizaciones y los programas pueden fallar.',
    'battery_low': 'Queda el {percent} %. Conecta el cargador.',
    'battery_worn': 'Solo guarda el {percent} % de lo que guardaba cuando era nueva, así que no te dura un día de uso. '
                    'Piensa en cambiarla.',
}
RECOVERED_TITLES = {
    'router': 'Tu router responde otra vez',
    'internet': 'Internet volvió',
    'slow': 'Internet vuelve a estar estable',
    'disk': 'La unidad {name} ya tiene espacio',
    'battery_low': 'La batería ya no está casi vacía',
    'battery_worn': 'La batería marca mejor otra vez',
}
RECOVERED_BODIES = {
    'router': 'El problema se resolvió.',
    'internet': 'El problema se resolvió.',
    'slow': 'El problema se resolvió.',
    'disk': 'Ahora hay un {percent} % libre.',
    'battery_low': 'La batería está al {percent} % o en el cargador.',
    'battery_worn': 'La batería marca el {percent} % de su capacidad original.',
}
TEST_TITLE = 'Notificación de prueba'
TEST_BODY = 'Si puedes leer esto, una alerta de Health Multitool te llegará así.'
