"""Spanish (Mexico) texts of the Alerts page: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Alertas'

OFF = 'El modo bandeja está apagado.'
OFF_SUMMARY = ('Enciéndelo y la app sigue vigilando tu internet, tu router, tus unidades y tu batería después de cerrar '
               'la ventana, y te avisa cuando algo anda mal.')
NO_TRAY = 'Esta computadora no muestra iconos en la bandeja.'
NO_TRAY_SUMMARY = ('El modo bandeja necesita el área de notificaciones (Windows) o la barra de menús (Mac). La ventana '
                   'sigue abierta cuando la cierras.')
PAUSED = 'La vigilancia está en pausa.'
PAUSED_SUMMARY = 'No se revisa nada hasta que la reanudes.'
STARTING = 'Haciendo la primera revisión…'
STARTING_SUMMARY = 'Tarda unos segundos.'
ALL_GOOD = 'Todo bien: no se encontró nada mal.'
ALL_GOOD_SUMMARY = ('Última revisión a las {time}. La app revisa cada {seconds} segundos mientras sigue en la '
                    'bandeja.')
MORE_PROBLEMS = Plural('Hay {count} problema más que revisar.', 'Hay {count} problemas más que revisar.')
TURN_ON = 'Activar el modo bandeja'
PAUSE = 'Pausar la vigilancia'
RESUME = 'Reanudar la vigilancia'
HISTORY_HEADING = 'Alertas recientes'
HISTORY_HEADERS = {'when': 'Cuándo', 'what': 'Qué pasó', 'event': ''}
HISTORY_EMPTY = ('Todavía no hay alertas. Elige qué vigilar en Ajustes, en Modo bandeja y alertas; "Enviar una '
                 'notificación de prueba" muestra cómo se verá una alerta.')
CLEAR = 'Borrar la lista'
EVENTS = {'alert': 'Alerta', 'recovered': 'Resuelto', 'test': 'Prueba'}
TODAY = 'Hoy {time}'

SETTINGS_TITLE = 'Modo bandeja y alertas'
TRAY_CHECK = 'Seguir abierta en la bandeja cuando cierro la ventana'
TRAY_HINT = ('Apagado: al cerrar la ventana se cierra la app. Encendido: la app se queda en {place} y sigue '
             'vigilando; la cierras desde el icono. No se inicia con tu computadora.')
PLACE_TRAY = 'el área de notificaciones junto al reloj'
PLACE_MENU_BAR = 'la barra de menús en la parte de arriba de la pantalla'
NO_TRAY_HERE = ('Esta computadora no muestra iconos en la bandeja ni en la barra de menús, así que no se puede '
                'activar el modo bandeja.')
WATCH_HEADING = 'Avísame cuando'
ROUTER_CHECK = 'Mi router deje de responder'
INTERNET_CHECK = 'Internet deje de responder'
NETWORK_HINT = ('Las revisiones de red envían unos pings muy pequeños cada {seconds} segundos a las direcciones que '
                'se eligen abajo, en Monitor de latencia.')
SLOW_CHECK = 'Internet esté lento o pierda datos'
SLOW_OPTION = 'más lento que {value} ms'
DISK_CHECK = 'Una unidad esté casi llena'
DISK_OPTION = 'menos del {value} % libre'
BATTERY_LOW_CHECK = 'La batería esté casi vacía'
BATTERY_LOW_OPTION = '{value} % o menos, sin el cargador'
BATTERY_WORN_CHECK = 'La batería esté gastada'
BATTERY_WORN_HINT = 'Cuando guarda menos del {limit} % de lo que guardaba nueva (la página Batería lo muestra).'
MINUTES_LABEL = 'Un problema de red debe durar'
MINUTES_OPTION = Plural('{count} minuto', '{count} minutos')
MINUTES_HINT = ('antes de avisarme, para que un tropiezo corto no moleste. Un problema se avisa una vez, y otra vez '
                'cuando se resuelve.')
TEST = 'Enviar una notificación de prueba'
TEST_SENT = ('Enviada. Si no apareció nada, revisa que las notificaciones de esta app estén permitidas en los '
             'ajustes de tu sistema.')
TEST_OFF = 'Primero activa el modo bandeja: las notificaciones salen del icono de la bandeja.'

EXPLAIN_TITLE = '¿Seguir abierta en la bandeja?'
EXPLAIN_BODY = ('Esto es lo que va a pasar:\n\n'
                '• Cuando cierres la ventana, Health Multitool sigue abierta en {place}.\n'
                '• Cada {seconds} segundos revisa tu internet, tu router, tus unidades y tu batería, y muestra una '
                'notificación cuando algo anda mal, y otra cuando se arregla.\n'
                '• Solo envía unos pings muy pequeños a tu router y a {public}. Nada más sale de tu computadora.\n'
                '• No se inicia con tu computadora y no cambia nada en ella.\n'
                '• Para cerrarla por completo, haz clic derecho en el icono y elige Salir.')
EXPLAIN_YES = 'Activar'
EXPLAIN_NO = 'Ahora no'
