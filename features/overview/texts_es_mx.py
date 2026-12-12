"""Spanish (Mexico) texts of the Overview tool: same names, same {fields}. Informal "tú"."""
from core.language import Plural

TITLE = 'Resumen'

ALL_GOOD = 'Todo se ve normal.'
MORE = Plural('1 cosa más necesita revisión.', '{count} cosas más necesitan revisión.')
MEASURING = 'Midiendo…'
SAMPLE_FAILED = 'No se pudieron leer los datos en este momento. Se vuelve a intentar cada segundo. ({detail})'

CPU = 'Procesador (CPU)'
CPU_TEMPERATURE = 'Temperatura del procesador'
MEMORY = 'Memoria (RAM)'
GPU = 'Tarjeta gráfica (GPU)'
DRIVE = 'Unidad {name}'
NETWORK = 'Red'

CPU_VALUE = '{percent} % en uso · {count} procesadores lógicos'
MEMORY_VALUE = '{used} de {total} en uso ({percent} %)'
GPU_USAGE = '{percent} % en uso'
GPU_TEMPERATURE = '{degrees} °C'
GPU_MEMORY = '{used} de {total} de memoria de video'
DRIVE_VALUE = '{free} libres de {total} ({percent} % libre)'
NETWORK_VALUE = '↓ {down} de descarga · ↑ {up} de subida ahora'
NOT_READ = '–'

CPU_BUSY = 'El procesador lleva {seconds} segundos ocupado a más del {limit} %, así que los programas pueden ir lentos.'
MEMORY_FULL = 'La memoria está casi llena ({percent} % en uso). Cierra los programas que no estés usando.'
MEMORY_HIGH = 'La memoria se está llenando ({percent} % en uso).'
GPU_VERY_HOT = ('La tarjeta gráfica está muy caliente ({degrees} °C). Revisa que sus ventiladores giren y que el aire '
                'circule.')
GPU_HOT = 'La tarjeta gráfica está caliente ({degrees} °C).'
DRIVE_FULL = ('La unidad {name} está casi llena ({percent} % libre). Libera espacio pronto: las actualizaciones y los '
              'programas pueden fallar.')
DRIVE_LOW = 'La unidad {name} se está llenando ({percent} % libre).'
NOT_CONNECTED = 'No hay conexión a ninguna red.'
READ_FAILED = 'No se pudo leer en este momento. ({detail})'
OK = 'Normal.'

REASONS = {
    'needs_admin': ('Necesita permisos de administrador. Esta app nunca se ejecuta como administrador, así que no puede '
                    'leer esto.'),
    'no_nvidia_smi': ('No se encontró una tarjeta gráfica NVIDIA: nvidia-smi, que viene con el controlador de NVIDIA, '
                      'no está en esta computadora. Otras tarjetas gráficas todavía no se leen.'),
    'gpu_no_answer': 'La tarjeta gráfica no respondió en este momento.',
    'mac_gpu': 'No disponible en esta Mac.',
    'not_supported': 'No disponible en esta computadora.',
}
