"""Owner-facing texts of the DNS tools. English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language
from core.language import Plural

TITLE = 'DNS'

# ----- the page -----
NAME_LABEL = 'Name'
NAME_PLACEHOLDER = 'example.com'
SERVER_LABEL = 'Ask'
LOOK_UP = 'Look up'
COMPARE = 'Compare DNS servers'
WORKING = 'Asking…'
CANCEL = 'Cancel'
EMPTY_NAME = 'Type a name first, like example.com.'
BAD_NAME = '“{text}” is not a name the DNS can look up.'
FAILED = 'The lookup could not be done. ({detail})'

# ----- who is asked -----
SYSTEM_SERVER = 'Your computer’s DNS ({address})'
PUBLIC_SERVER = '{name} ({address})'
ADDRESS_KIND = {'A': 'IPv4', 'AAAA': 'IPv6'}

# ----- numbers -----
MS = '{ms} ms'
TYPICAL = 'typically {ms} ms'
FAILED_OF = '{failed} of {total} failed'
NO_ANSWER_SHORT = 'no answer'
NOT_READ = '–'
OK = 'Normal.'
ROW_SAME = 'Same answer as your computer’s DNS.'
ROW_DIFFERENT = 'Different addresses than your computer’s DNS gets.'
ROW_SLOW = 'Slow to answer.'

# ----- why a question got no answer -----
ERRORS = {
    'nxdomain': 'The DNS server says this name does not exist.',
    'no_answer': 'The name exists but has no address of this kind.',
    'timeout': 'The DNS server did not answer in time.',
    'refused': 'The DNS server refused to answer or could not find out.',
    'failed': 'The question could not be sent (no network, or the name is not valid).',
}

# ----- verdicts: one name, one server -----
RESOLVED = Plural('Found “{name}”: 1 address in {ms} ms.', 'Found “{name}”: {count} addresses in {ms} ms.')
TOO_SLOW = 'That is slow: web pages start to feel slow when every new name takes this long.'
NOT_FOUND = 'The DNS server says “{name}” does not exist. Check the spelling.'
NO_ADDRESSES = '“{name}” exists but has no IPv4 or IPv6 address.'
NO_ANSWER = '{server} gave no answer for “{name}”: {reason}'

# ----- verdicts: comparing servers -----
ALL_GOOD = 'DNS works: your computer’s DNS answers in {ms} ms and agrees with the public servers.'
PUBLIC_ONLY_GOOD = ('The public DNS servers answer fine. Your computer’s own DNS servers could not be found, so they '
                    'were not compared.')
SYSTEM_DOWN = ('Your computer’s DNS does not answer, but public DNS servers do. The problem is the DNS server your '
               'computer uses (usually your router or your internet provider). Web sites will not open by name.')
SYSTEM_SLOW = ('Your computer’s DNS is slow ({ms} ms), while {name} answers in {fast} ms. Pages start to load slowly '
               'because every new name takes long to look up.')
SYSTEM_SLOW_ALONE = 'Your computer’s DNS is slow ({ms} ms), and the public servers are not much faster.'
SYSTEM_DIFFERENT = ('Your computer’s DNS gives different addresses than all the public servers. That can be normal '
                    'for sites that adapt to where you are; if sites open wrongly, a filter or an old saved answer '
                    'may be the cause.')
NONE_ANSWERED = ('No DNS server answered. If web sites do not open either, the problem is the connection itself: '
                 'check the Latency page.')
NO_SERVERS = 'There are no DNS servers to ask.'

# ----- the page's states and its report table (redesign) -----
INTRO = ('DNS is the internet’s phone book: it turns a name like example.com into an address. Type a name to see how '
         'fast and how correctly your computer’s DNS answers, or compare it with public DNS servers. Looking up only asks; '
         'it changes nothing and saves nothing.')
EMPTY_TITLE = 'Nothing looked up yet'
TRY_AGAIN = 'Try again'
HEAD_STATUS = 'Status'
HEAD_KIND = 'Address type'
HEAD_SERVER = 'DNS server'
HEAD_TIME = 'Time'
HEAD_RANGE = 'Healthy range'
HEALTHY_MS = 'under {ms} ms'
HEAD_WHERE = 'Where it sits'
ADDRESSES_LINE = 'Addresses: {addresses}'

language.register(__name__)
