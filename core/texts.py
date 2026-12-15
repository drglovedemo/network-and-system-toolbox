"""Owner-facing texts of the shared ``core`` parts. English; the Spanish (Mexico) texts are in ``texts_es_mx.py`` with
the same names and the same {fields} (``core.language``).
"""
from . import language

# ----- core.verdict: the status scale (always shown with its symbol and colour) -----
STATUS_WORDS = {'good': 'Good', 'warning': 'Warning', 'critical': 'Critical', 'limited': 'Limited'}

# ----- core.widgets: the range strip and the Limited note -----
HEALTHY = 'healthy'             # over the healthy end of a range strip
LIMITED_NOTE = 'Limited:'       # starts the Limited note under a table (bold, in the Limited colour)
RANGE_TIP = '{value}. Healthy: {healthy}. Scale: {low} to {high}.'
CHECKING = 'Checking…'       # the loading state's title when the page gives none (core.widgets.PageState)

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
    'librespeed-cli': 'Runs the speed test.',
    'smartctl': 'Reads drive health numbers (temperature, wear, bad sectors) for Disk health.',
}
PROGRAM_SOURCE = {
    'nvidia-smi': 'Comes with the NVIDIA graphics driver. Nothing to install here.',
    'librespeed-cli': 'Free program from the LibreSpeed project. Install downloads version {version} ({size}) from '
                      '{publisher} into this app’s own folder only: nothing is installed on the system and no '
                      'administrator rights are needed.',
    'smartctl': 'Optional, part of smartmontools. This app does not install it; with Homebrew, type '
                '“brew install smartmontools” in Terminal. Without it, Disk health shows only the Mac’s own '
                'health status.',
}

# ----- core.install and core.install_widget: installing a helper program -----
INSTALL_JOB = 'Installing {program}'
CANCEL_INSTALL = 'Cancel'
INSTALL_BUTTON = 'Install ({size})'
INSTALL_DOWNLOADING = 'Downloading {program} ({size})…'
INSTALL_CHECKING = 'Checking the download…'
INSTALL_UNPACKING = 'Unpacking…'
INSTALL_DONE = '{program} is installed.'
INSTALL_CANCELLED = 'Install cancelled. Nothing was kept.'
INSTALL_FAILED = 'Could not install {program}: {reason}'
INSTALL_NOT_HTTPS = 'The download address is not secure, so nothing was downloaded.'
INSTALL_NOT_AVAILABLE = '{program} is not available for this computer.'
INSTALL_SERVER_ERROR = 'The download server answered with an error ({code}). Try again later.'
INSTALL_NO_CONNECTION = 'The download could not reach the internet ({detail}). Check your connection and try again.'
INSTALL_CHECKSUM = ('The downloaded file for {program} does not match its published checksum, so it was thrown away '
                    'and nothing was installed. Try again; if it keeps happening, do not install it.')
INSTALL_MISSING_PROGRAM = 'The download did not contain {program}, so nothing was installed.'
INSTALL_BAD_ARCHIVE = 'The downloaded file is damaged, so nothing was installed. Try again.'
INSTALL_CANNOT_SAVE = 'The program could not be saved in {folder}: {detail}'

language.register(__name__)
