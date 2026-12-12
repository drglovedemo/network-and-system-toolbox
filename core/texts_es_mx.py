"""Spanish (Mexico) texts of ``core/texts.py``: same names, same {fields}. Informal "tú"."""

STATUS_WORDS = {'good': 'Bien', 'warning': 'Atención', 'critical': 'Crítico', 'limited': 'Limitado'}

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
}
PROGRAM_SOURCE = {
    'nvidia-smi': 'Viene con el controlador de gráficos de NVIDIA. No hay nada que instalar aquí.',
}
