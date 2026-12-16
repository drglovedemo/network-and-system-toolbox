"""Owner-facing texts of Benchmark. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'Benchmark'

# ----- the page -----
START = 'Run benchmark'
CANCEL = 'Cancel'
JOB_TITLE = 'Running the benchmark…'
RUNNING_TITLE = 'Testing your computer…'
CANCELLED_NOTE = 'Benchmark canceled. Nothing was saved, and the test file is gone.'
ERROR_TITLE = 'The benchmark could not finish.'
ERROR_WHAT = 'Try again; if it keeps happening, restart the computer. ({detail})'
EMPTY_TITLE = 'No benchmark run yet'
EMPTY_SENTENCE = ('It takes 10 to 20 seconds: the processor, the memory and the drive each get a short test. '
                  'The drive test writes one 128 MB scratch file inside this app’s own folder and deletes it '
                  'straight away. Your files are never touched.')
UNDER_REPORT_NOTE = ('Speeds are in megabytes per second (MB/s) and only mean something next to your own earlier '
                     'runs on this computer; other programs running meanwhile make them lower.')
HEADERS = {'status': 'Status', 'check': 'Test', 'result': 'Result', 'healthy': 'Healthy range',
           'where': 'Where it sits'}
HISTORY_HEADING = 'Earlier runs'
HISTORY_HEADERS = {'run': 'Run', 'cpu_single': 'One core', 'cpu_multi': 'All cores', 'ram_copy': 'Memory copy',
                   'ram_read': 'Memory scan', 'disk_write': 'Drive write', 'disk_read': 'Drive read'}
NO_HISTORY = 'Nothing saved yet. Each finished run is kept here, newest first.'
HISTORY_FAILED = 'The earlier runs could not be read. ({detail})'
HISTORY_COUNT = Plural('{count} run saved. The newest is at the top.', '{count} runs saved. The newest is at the top.')
STAGES = {'cpu_single': 'Processor, one core…', 'cpu_multi': 'Processor, all cores…', 'ram_copy': 'Memory, copying…',
          'ram_read': 'Memory, scanning…', 'disk_write': 'Drive, writing…', 'disk_read': 'Drive, reading…'}

# ----- the verdict -----
FIRST_RUN_VERDICT = 'First run saved. It is your starting point; the next runs are compared with it.'
AS_FAST_AS_USUAL = 'Your computer ran as fast as usual.'
NOTHING_MEASURED = 'Nothing could be measured.'
MORE = Plural('{count} more test is slower than usual.', '{count} more tests are slower than usual.')
SLOWER_THAN_USUAL = '{name} is {percent}% slower than your usual of {usual}.'
SLOW_FOR_ANY = {
    'ram_copy': 'Memory copying is slow for any computer; another program may be using the memory heavily.',
    'ram_read': 'Memory scanning is slow for any computer; another program may be using the memory heavily.',
    'disk_write': 'Drive writing is slow for any drive: an old USB drive, a drive that is busy or one that is failing.',
    'disk_read': 'Drive reading is slow for any drive: an old USB drive, a drive that is busy or one that is failing.',
}
META = 'Run on {when}'
SECONDS = '{seconds} s'
RUN_NUMBER = 'This is run number {count} on this computer.'
NOT_SAVED = 'This run was not saved in the history. ({detail})'

# ----- the rows -----
NAMES = {'cpu_single': 'Processor, one core', 'cpu_multi': 'Processor, all cores', 'ram_copy': 'Memory copy',
         'ram_read': 'Memory scan', 'disk_write': 'Drive write', 'disk_read': 'Drive read'}
GB_S = '{value} GB/s'
MB_S = '{value} MB/s'
DASH = '–'
NOT_MEASURED = 'Not measured'
FIRST_RUN = 'First run: nothing to compare with yet'
HEALTHY_FROM = 'at least {limit} (your usual: {usual})'
FASTER = '{percent}% faster than your usual.'
ABOUT_SAME = 'About the same as your usual.'
TIMES_ONE_CORE = '{times} times one core, with {cores} processors at once.'
CACHED_READ = 'This computer would not skip its file cache, so the read speed may be higher than the drive really is.'
SKIP_REASONS = {
    'ram_low': 'There was not enough free memory to run the memory test without slowing other programs.',
    'disk_space': 'The drive holding the app’s folder has less than 400 MB free, so the drive test was skipped.',
    'disk_error': 'The drive test could not run: the drive refused the scratch file. ({detail})',
}

language.register(__name__)
