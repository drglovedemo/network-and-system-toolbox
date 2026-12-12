"""Owner-facing texts of the shared ``core`` parts. English; the Spanish (Mexico) texts are in ``texts_es_mx.py`` with
the same names and the same {fields} (``core.language``).
"""
from . import language

# ----- core.verdict: the status scale (always shown with its symbol and colour) -----
STATUS_WORDS = {'good': 'Good', 'warning': 'Warning', 'critical': 'Critical', 'limited': 'Limited'}

# ----- core.errors -----
CANCELLED = 'Cancelled'
DISK_FULL = 'The drive is full, so the app could not save. Free up some space and try again.'
ACCESS = 'The app was not allowed to open a file or folder it needs.'
IN_USE = 'A file the app needs is open in another program. Close it there and try again.'
UNEXPECTED = 'Something unexpected went wrong. The rest of the app keeps working. Details: {detail}'

# ----- core.jobs -----
JOB_CANCELLING = 'Cancelling…'
JOB_FAILED = 'Failed'

# ----- core.platform.process -----
CANNOT_START = 'Could not start {program}: {reason}'
TOO_SLOW = '{program} took longer than {seconds} s and was stopped.'

# ----- core.history -----
HISTORY_UNUSABLE = 'The history file could not be used, so nothing was saved. ({detail})'

# ----- core.programs: what each helper program is for and where it comes from -----
PROGRAM_PURPOSE = {
    'nvidia-smi': 'Reads the NVIDIA graphics card’s use and temperature.',
}
PROGRAM_SOURCE = {
    'nvidia-smi': 'Comes with the NVIDIA graphics driver. Nothing to install here.',
}

language.register(__name__)
