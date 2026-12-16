"""Textos de los arreglos seguros (M11) en español (México)."""

TITLE = {'flush_dns': 'Borrar la caché de DNS', 'set_dns': 'Cambiar el servidor DNS',
         'renew_ip': 'Renovar la dirección IP', 'undo': 'Deshacer: volver a poner la configuración de DNS'}
BUTTON = {'flush_dns': 'Borrar caché de DNS…', 'set_dns': 'Cambiar servidor DNS…',
          'renew_ip': 'Renovar dirección IP…'}
CONFIRM = {'flush_dns': 'Borrar la caché', 'set_dns': 'Cambiar DNS', 'renew_ip': 'Renovar dirección',
           'undo': 'Volver a ponerla'}
WHAT = {
    'flush_dns': 'Tu computadora recuerda las direcciones de los sitios web que visitó. Si un sitio cambió de lugar o '
                 'esa lista se dañó, algunas páginas pueden no abrir. Esto vacía la lista, para que tu computadora '
                 'vuelva a preguntar por cada sitio.',
    'set_dns': 'El DNS convierte el nombre de un sitio web en su dirección. Normalmente tu router elige quién '
               'responde. Puedes elegir un servicio público conocido, que suele ser más rápido o más confiable.',
    'renew_ip': 'Tu router le da a tu computadora su dirección en la red de tu casa. Esto se la vuelve a pedir, lo que '
                'puede arreglar una conexión que se atoró. Normalmente conservas la misma dirección.',
    'undo': 'Esto vuelve a poner la configuración de DNS que tu computadora tenía antes del arreglo del {when}.',
}
UNDO_NOTE = {
    'flush_dns': 'No hay nada que deshacer: la lista se vuelve a llenar sola mientras navegas. La primera visita a cada '
                 'sitio puede tardar un poco más.',
    'set_dns': 'Puedes deshacerlo cuando quieras en Arreglos recientes, en la página DNS: vuelve a poner exactamente lo '
               'que hay ahora, incluido «Automático».',
    'renew_ip': 'Tu conexión puede cortarse unos segundos. No se puede deshacer, solo repetir: no cambia ninguna '
                'configuración.',
    'undo': 'Tu DNS quedará exactamente como estaba antes de ese arreglo.',
}
UNUSUAL = 'Cuidado: la configuración anterior tiene {servers}, que normalmente no sería un servidor DNS. Vuelve a ponerla solo si sabes por qué estaba así.'
CHANGED_SINCE = 'Cuidado: esta configuración cambió después de ese arreglo (ahora: {now}). Si deshaces, se reemplazará.'
ADMIN_NOTE = {
    'none': 'Para esto no hace falta dar permiso.',
    'uac': 'Windows te pedirá permiso (una ventana de Control de cuentas de usuario). Solo este cambio se hace con ese '
           'permiso; la aplicación nunca lo tiene.',
    'mac': 'macOS te pedirá la contraseña de un administrador. Solo este cambio se hace con ese permiso; la aplicación '
           'nunca lo tiene.',
}
MAC_PROMPT = 'Health Multitool necesita tu permiso para este cambio.'

ROW_NETWORK = 'Red'
ROW_NOW = 'Ahora'
ROW_AFTER = 'Después'
ROW_CHANGES = 'Qué cambia'
ROW_SETTINGS = 'Configuración'
FLUSH_CHANGES = 'Se olvidan las direcciones de sitios web guardadas.'
RENEW_CHANGES = 'Tu computadora le vuelve a pedir su dirección a tu router.'
NO_SETTING_CHANGES = 'No cambia ninguna.'
AUTOMATIC = 'Automático (de tu router)'
AUTOMATIC_FROM = 'Automático (de tu router: {servers})'
FAMILY_AUTOMATIC = '{family}: automático'
FAMILY_SERVERS = '{family}: {servers}'
NAMED_SERVERS = '{name}: {servers}'
ALREADY = 'Esta ya es tu configuración: no cambiaría nada.'

CHOOSE = 'Usar'
CHOICE = {'cloudflare': 'Cloudflare', 'google': 'Google Public DNS', 'quad9': 'Quad9', 'custom': 'Otro servidor'}
CHOICE_NOTE = {'cloudflare': 'Rápido; dice que no guarda registros de quién pregunta.',
               'google': 'Rápido y muy usado.',
               'quad9': 'Bloquea sitios que se sabe que son peligrosos.',
               'custom': 'Escribe la dirección del servidor DNS que quieras.'}
PRIMARY = 'Servidor preferido'
SECONDARY = 'Servidor alterno (opcional)'
BAD_ADDRESS = {
    'empty': 'Escribe una dirección, como 9.9.9.9.',
    'not_an_address': '“{text}” no es una dirección IP. Escribe solo los números, como 9.9.9.9.',
    'not_usable': '“{text}” no puede ser un servidor DNS (apunta a esta computadora o a un rango especial).',
    'same': 'Las dos direcciones son iguales.',
}

READING = 'Leyendo tu configuración actual…'
STEP = {'admin_uac': 'Esperando tu permiso en la ventana de Windows…',
        'admin_mac': 'Esperando la contraseña de administrador…',
        'working': 'Trabajando…',
        'checking': 'Revisando que funcionó…',
        'restoring': 'No funcionó. Volviendo a poner tu configuración anterior…'}
CANCEL = 'Cancelar'
CLOSE = 'Cerrar'
JOB = 'Arreglo seguro'

RESULT_HEAD = {
    'flush_dns': 'Caché de DNS borrada.',
    'set_dns': 'DNS cambiado.',
    'undo': 'Tu configuración de DNS anterior está de vuelta.',
    'renew_ip': 'Dirección IP renovada.',
    'nothing': 'No hacía falta cambiar nada.',
    'declined': 'No se cambió nada.',
    'stale': 'No se cambió nada.',
    'gone': 'No se cambió nada.',
    'failed': 'El arreglo no funcionó.',
    'rolled_back': 'El arreglo no funcionó, así que se volvió a poner tu configuración anterior.',
    'not_restored': 'El arreglo no funcionó y no se pudo volver a poner tu configuración anterior.',
    'no_address': 'Tu computadora todavía no recupera su dirección.',
    'busy': 'Hay otro arreglo en curso.',
    'unknown': 'El cambio no terminó a tiempo.',
    'unavailable': 'Este arreglo no se puede hacer ahora.',
}
RESULT_DETAIL = {
    'flush_dns': 'Se volverá a preguntar la dirección de cada sitio.',
    'set_dns': 'Ahora: {now}. Puedes deshacerlo en Arreglos recientes.',
    'undo': 'Ahora: {now}.',
    'renew_ip': 'Tu computadora ya tiene su dirección otra vez.',
    'nothing': 'La configuración ya es: {now}.',
    'declined': 'No diste permiso, así que no se ejecutó nada.',
    'stale': 'La configuración cambió después de que la viste (ahora: {now}). Ábrelo otra vez para verla.',
    'gone': '{reason}',
    'failed': '{reason} No se cambió nada.',
    'rolled_back': '{reason} Ahora: {now}.',
    'not_restored': 'Ahora: {now}. Usa Deshacer en Arreglos recientes para intentarlo otra vez.',
    'no_address': 'Espera un minuto. Si el internet sigue sin funcionar, reinicia tu router.',
    'busy': 'Espera a que termine e inténtalo otra vez.',
    'unknown': 'Todavía puede ocurrir. En un minuto revisa la configuración otra vez; Deshacer está en Arreglos recientes.',
    'unavailable': '{reason}',
}
REASONS = {
    'not_verified': 'La nueva configuración no se leyó como se esperaba.',
    'timed_out': 'El sistema no terminó el cambio a tiempo.',
    'journal_unavailable': 'La aplicación no pudo anotar el arreglo (hace falta para Deshacer), así que no lo hizo. Inténtalo otra vez en un momento.',
    'admin_declined': 'No diste permiso.',
    'command_failed': 'El sistema informó un problema con el cambio.',
    'target_gone': 'El adaptador de red en el que se hizo ya no está.',
    'vpn_active': 'Hay una VPN activa y maneja el DNS por su cuenta, así que la aplicación no lo cambia. Apaga la VPN primero.',
    'not_dhcp': 'La dirección de esta computadora está puesta a mano, no la da tu router, así que no hay nada que '
                'renovar.',
    'dns_unreadable': 'No se pudo leer con exactitud la configuración de DNS actual, así que la aplicación no la '
                      'cambia: no podría volver a ponerla.',
    'no_gateway': 'Esta computadora no está conectada a una red ahora.',
    'not_supported': 'Esta computadora no ofrece este arreglo.',
    'nothing_to_undo': 'Tu configuración de DNS ya está como antes.',
}

PANEL_HEADING = 'Arreglos'
PANEL_TEXT = 'Cada arreglo dice qué cambia y te pregunta primero. Un cambio de DNS se puede deshacer abajo.'
RECENT = 'Arreglos recientes'
NO_FIXES = 'Todavía no hay arreglos.'
HEAD = {'when': 'Cuándo', 'fix': 'Arreglo', 'result': 'Resultado'}
UNDO = 'Deshacer'
ENTRY = {'flush_dns': 'Se borró la caché de DNS', 'set_dns': 'Se cambió el DNS a {servers}',
         'undo': 'Se volvió a poner el DNS en {servers}', 'renew_ip': 'Se renovó la dirección IP'}
STATUS = {'done': 'Hecho', 'undone': 'Deshecho', 'failed': 'No funcionó; no cambió nada',
          'rolled_back': 'No funcionó; se volvió a poner lo anterior', 'not_restored': 'No funcionó; lo anterior no volvió',
          'interrupted': 'Interrumpido: la aplicación se cerró durante el arreglo',
          'no_address': 'Hecho; la dirección aún no vuelve', 'started': 'En curso…'}
