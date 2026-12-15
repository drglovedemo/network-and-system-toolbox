"""Owner-facing texts of the Overview tool. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Overview'

# ----- the one-line verdict at the top -----
ALL_GOOD = 'Everything looks normal.'
MORE = Plural('1 more thing needs a look.', '{count} more things need a look.')
MEASURING = 'Measuring…'
SAMPLE_FAILED = 'The numbers could not be read just now. Trying again every second. ({detail})'

# ----- row names -----
CPU = 'Processor (CPU)'
CPU_TEMPERATURE = 'Processor temperature'
MEMORY = 'Memory (RAM)'
GPU = 'Graphics card (GPU)'
DRIVE = 'Drive {name}'
NETWORK = 'Network'

# ----- row values -----
CPU_VALUE = '{percent} % in use · {count} logical processors'
MEMORY_VALUE = '{used} of {total} in use ({percent} %)'
GPU_USAGE = '{percent} % in use'
GPU_TEMPERATURE = '{degrees} °C'
GPU_MEMORY = '{used} of {total} video memory'
DRIVE_VALUE = '{free} free of {total} ({percent} % free)'
NETWORK_VALUE = '↓ {down} download · ↑ {up} upload right now'
NOT_READ = '–'

# ----- verdicts (only shown when something needs a look) -----
CPU_BUSY = ('The processor has been over {limit} % busy for {seconds} seconds, so programs may feel slow.')
MEMORY_FULL = 'Memory is almost full ({percent} % in use). Close programs you are not using.'
MEMORY_HIGH = 'Memory is getting full ({percent} % in use).'
GPU_VERY_HOT = 'The graphics card is very hot ({degrees} °C). Check that its fans spin and air can flow.'
GPU_HOT = 'The graphics card is running hot ({degrees} °C).'
DRIVE_FULL = 'Drive {name} is almost full ({percent} % free). Free up space soon: updates and programs may fail.'
DRIVE_LOW = 'Drive {name} is getting full ({percent} % free).'
NOT_CONNECTED = 'Not connected to any network.'
READ_FAILED = 'This could not be read just now. ({detail})'
OK = 'Normal.'

# ----- the report table -----
TABLE_HEAD = {'status': 'Status', 'check': 'Check', 
              'result': 'Result', 'healthy': 'Healthy range', 'where': 'Where it sits'}
CHECKING = 'Checking…'
HEALTHY_INLINE = 'Healthy: {range}'
HEALTHY_CPU = 'under {limit} % busy ({seconds} s average)'
HEALTHY_MEMORY = 'under {limit} % in use'
HEALTHY_DRIVE = 'at least {limit} % free'
HEALTHY_GPU = 'under {limit} °C'
HEALTHY_NETWORK = 'connected'
PERCENT = '{n} %'
PERCENT_FREE = '{n} % free'
DEGREES = '{n} °C'

# ----- the page -----
LOADING_TITLE = 'Checking your computer…'
LOADING_TEXT = 'The first readings take about a second.'
CHECKED = 'Checked {time} · updates every second'
ERROR_TITLE = 'The numbers could not be read.'
ERROR_RETRY = 'Trying again every second. ({detail})'
LIMITED_SOME = Plural('1 check cannot see everything here. The reason is under it.',
                      '{count} checks cannot see everything here. The reason is under each one.')

# ----- why something can't be seen ("Limited"), one per core.platform reason code -----
REASONS = {
    'needs_admin': 'Needs administrator rights. This app never runs as administrator, so it cannot read this.',
    'no_nvidia_smi': ('No NVIDIA graphics card found: nvidia-smi, which comes with the NVIDIA driver, is not on this '
                      'computer. Other graphics cards are not read yet.'),
    'gpu_no_answer': 'The graphics card did not answer just now.',
    'mac_gpu': 'Not available on this Mac.',
    'not_supported': 'Not available on this computer.',
}

language.register(__name__)
