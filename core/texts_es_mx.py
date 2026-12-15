"""Spanish (Mexico) texts of ``core/texts.py``: same names, same {fields}. Informal "tú"."""

STATUS_WORDS = {'good': 'Bien', 'warning': 'Atención', 'critical': 'Crítico', 'limited': 'Limitado'}

HEALTHY = 'ideal'
LIMITED_NOTE = 'Limitado:'
RANGE_TIP = '{value}. Ideal: {healthy}. Escala: de {low} a {high}.'
CHECKING = 'Revisando…'

CANCELLED = 'Cancelado'
DISK_FULL = 'La unidad está llena, así que la app no pudo guardar. Libera espacio e inténtalo de nuevo.'
ACCESS = 'La app no tuvo permiso para abrir un archivo o una carpeta que necesita.'
IN_USE = 'Un archivo que la app necesita está abierto en otro programa. Ciérralo ahí e inténtalo de nuevo.'
UNEXPECTED = 'Algo inesperado salió mal. El resto de la app sigue funcionando. Detalles: {detail}'

JOB_CANCELLING = 'Cancelando…'
JOB_FAILED = 'Falló'

CANNOT_START = 'No se pudo iniciar {program}: {reason}'
TOO_SLOW = '{program} tardó más de {seconds} s y se detuvo.'

HISTORY_UNUSABLE = 'No se pudo usar el archivo del historial, así que no se guardó nada. ({detail})'

PROGRAM_PURPOSE = {
    'nvidia-smi': 'Lee el uso y la temperatura de la tarjeta gráfica NVIDIA.',
    'librespeed-cli': 'Ejecuta la prueba de velocidad.',
    'smartctl': 'Lee los números de salud de los discos (temperatura, desgaste, sectores dañados) para Salud de discos.',
}
PROGRAM_SOURCE = {
    'nvidia-smi': 'Viene con el controlador de gráficos de NVIDIA. No hay nada que instalar aquí.',
    'librespeed-cli': 'Programa gratuito del proyecto LibreSpeed. Al instalar, se descarga la versión {version} ({size}) de '
                      '{publisher} solo en la carpeta propia de esta app: no se instala nada en el sistema y no se '
                      'necesitan permisos de administrador.',
    'smartctl': 'Opcional, parte de smartmontools. Esta app no lo instala; con Homebrew, escribe '
                '“brew install smartmontools” en Terminal. Sin él, Salud de discos solo muestra el estado de '
                'salud que da la propia Mac.',
}

INSTALL_JOB = 'Instalando {program}'
CANCEL_INSTALL = 'Cancelar'
INSTALL_BUTTON = 'Instalar ({size})'
INSTALL_DOWNLOADING = 'Descargando {program} ({size})…'
INSTALL_CHECKING = 'Comprobando la descarga…'
INSTALL_UNPACKING = 'Descomprimiendo…'
INSTALL_DONE = '{program} está instalado.'
INSTALL_CANCELLED = 'Instalación cancelada. No se guardó nada.'
INSTALL_FAILED = 'No se pudo instalar {program}: {reason}'
INSTALL_NOT_HTTPS = 'La dirección de descarga no es segura, así que no se descargó nada.'
INSTALL_NOT_AVAILABLE = '{program} no está disponible para esta computadora.'
INSTALL_SERVER_ERROR = 'El servidor de descarga respondió con un error ({code}). Inténtalo más tarde.'
INSTALL_NO_CONNECTION = ('La descarga no pudo llegar a internet ({detail}). Revisa tu conexión e inténtalo de nuevo.')
INSTALL_CHECKSUM = ('El archivo descargado de {program} no coincide con su suma de verificación publicada, así que se '
                    'descartó y no se instaló nada. Inténtalo de nuevo; si sigue pasando, no lo instales.')
INSTALL_MISSING_PROGRAM = 'La descarga no contenía {program}, así que no se instaló nada.'
INSTALL_BAD_ARCHIVE = 'El archivo descargado está dañado, así que no se instaló nada. Inténtalo de nuevo.'
INSTALL_CANNOT_SAVE = 'No se pudo guardar el programa en {folder}: {detail}'
