"""Owner-facing texts of the safe fixes (M11). English; Spanish (Mexico) in ``texts_es_mx.py``."""
from core import language

# ----- the three fixes (and undo) -----
TITLE = {'flush_dns': 'Clear the DNS cache', 'set_dns': 'Switch the DNS server',
         'renew_ip': 'Renew the IP address', 'undo': 'Undo: put the DNS setting back'}
BUTTON = {'flush_dns': 'Clear DNS cache…', 'set_dns': 'Switch DNS server…', 'renew_ip': 'Renew IP address…'}
CONFIRM = {'flush_dns': 'Clear the cache', 'set_dns': 'Switch DNS', 'renew_ip': 'Renew address',
           'undo': 'Put it back'}
WHAT = {
    'flush_dns': 'Your computer remembers the addresses of websites it visited. If a site moved or that list got '
                 'damaged, some pages may not open. This empties the list, so your computer asks again for each site.',
    'set_dns': 'DNS turns a website’s name into its address. Usually your router picks who answers. You can pick a '
               'well-known public service instead, which is often faster or more reliable.',
    'renew_ip': 'Your router gives your computer its address on your home network. This asks the router for it '
                'again, which can fix a connection that got stuck. Usually you keep the same address.',
    'undo': 'This puts back the DNS setting your computer had before the fix of {when}.',
}
UNDO_NOTE = {
    'flush_dns': 'Nothing to undo: the list fills up again by itself as you browse. The first visit to each site may '
                 'take a moment longer.',
    'set_dns': 'You can undo it any time under Recent fixes on the DNS page: it puts back exactly what is set now, '
               'including “Automatic”.',
    'renew_ip': 'Your connection may drop for a few seconds. It can’t be undone, only repeated: it changes no setting.',
    'undo': 'Your DNS will be exactly as it was before that fix.',
}
UNUSUAL = 'Careful: the old setting holds {servers}, which would not normally be a DNS server. Only put it back if you know why it was set.'
CHANGED_SINCE = 'Careful: this setting changed after that fix (now: {now}). Undo will replace it.'
ADMIN_NOTE = {
    'none': 'This needs no permission prompt.',
    'uac': 'Windows will ask for your permission (a User Account Control prompt). Only this one change runs with that '
           'permission; the app itself never does.',
    'mac': 'macOS will ask for an administrator’s password. Only this one change runs with that permission; the app '
           'itself never does.',
}
MAC_PROMPT = 'Health Multitool needs your permission for this one change.'

# ----- the preview -----
ROW_NETWORK = 'Network'
ROW_NOW = 'Now'
ROW_AFTER = 'After'
ROW_CHANGES = 'What changes'
ROW_SETTINGS = 'Settings'
FLUSH_CHANGES = 'The remembered website addresses are forgotten.'
RENEW_CHANGES = 'Your computer asks your router for its address again.'
NO_SETTING_CHANGES = 'None change.'
AUTOMATIC = 'Automatic (from your router)'
AUTOMATIC_FROM = 'Automatic (from your router: {servers})'
FAMILY_AUTOMATIC = '{family}: automatic'
FAMILY_SERVERS = '{family}: {servers}'
NAMED_SERVERS = '{name}: {servers}'
ALREADY = 'This is already your setting: nothing would change.'

# ----- choosing a DNS server -----
CHOOSE = 'Use'
CHOICE = {'cloudflare': 'Cloudflare', 'google': 'Google Public DNS', 'quad9': 'Quad9', 'custom': 'Another server'}
CHOICE_NOTE = {'cloudflare': 'Fast; says it keeps no logs of who asked.',
               'google': 'Fast and widely used.',
               'quad9': 'Blocks sites known to be dangerous.',
               'custom': 'Type the address of the DNS server you want.'}
PRIMARY = 'Preferred server'
SECONDARY = 'Alternate server (optional)'
BAD_ADDRESS = {
    'empty': 'Type an address, like 9.9.9.9.',
    'not_an_address': '“{text}” is not an IP address. Type only the numbers, like 9.9.9.9.',
    'not_usable': '“{text}” can’t be a DNS server (it points at this computer or a special range).',
    'same': 'The two addresses are the same.',
}

# ----- while it works -----
READING = 'Reading your current setting…'
STEP = {'admin_uac': 'Waiting for your permission in the Windows prompt…',
        'admin_mac': 'Waiting for the administrator password…',
        'working': 'Working…',
        'checking': 'Checking that it worked…',
        'restoring': 'It did not work. Putting your old setting back…'}
CANCEL = 'Cancel'
CLOSE = 'Close'
JOB = 'Safe fix'

# ----- the outcome: (headline, detail) -----
RESULT_HEAD = {
    'flush_dns': 'DNS cache cleared.',
    'set_dns': 'DNS switched.',
    'undo': 'Your old DNS setting is back.',
    'renew_ip': 'IP address renewed.',
    'nothing': 'Nothing needed changing.',
    'declined': 'Nothing was changed.',
    'stale': 'Nothing was changed.',
    'gone': 'Nothing was changed.',
    'failed': 'The fix did not work.',
    'rolled_back': 'The fix did not work, so your old setting was put back.',
    'not_restored': 'The fix did not work, and your old setting could not be put back.',
    'no_address': 'Your computer has not got its address back yet.',
    'busy': 'Another fix is running.',
    'unknown': 'The change did not finish in time.',
    'unavailable': 'This fix can’t be done now.',
}
RESULT_DETAIL = {
    'flush_dns': 'Each site’s address will be asked for again.',
    'set_dns': 'Now: {now}. Undo is under Recent fixes.',
    'undo': 'Now: {now}.',
    'renew_ip': 'Your computer has its address again.',
    'nothing': 'The setting is already: {now}.',
    'declined': 'You did not give permission, so nothing ran.',
    'stale': 'The setting changed after you looked (now: {now}). Open this again to see it.',
    'gone': '{reason}',
    'failed': '{reason} Nothing was changed.',
    'rolled_back': '{reason} Now: {now}.',
    'not_restored': 'Now: {now}. Use Undo under Recent fixes to try again.',
    'no_address': 'Wait a minute. If the internet stays off, restart your router.',
    'busy': 'Wait for it to finish, then try again.',
    'unknown': 'It may still happen. In a minute, look at the setting again; Undo is under Recent fixes.',
    'unavailable': '{reason}',
}
REASONS = {
    'not_verified': 'The new setting did not read back as expected.',
    'timed_out': 'The system did not finish the change in time.',
    'journal_unavailable': 'The app could not write down the fix (needed for Undo), so it did not run it. Try again in a moment.',
    'admin_declined': 'You did not give permission.',
    'command_failed': 'The system reported a problem with the change.',
    'target_gone': 'The network adapter it was made on is not there any more.',
    'vpn_active': 'A VPN is on. It manages DNS itself, so the app does not change it. Turn the VPN off first.',
    'not_dhcp': 'This computer’s address is set by hand, not given by your router, so there is nothing to renew.',
    'dns_unreadable': 'The current DNS setting could not be read exactly, so the app won’t change it: it could not '
                      'put it back.',
    'no_gateway': 'This computer is not connected to a network right now.',
    'not_supported': 'This computer does not offer this fix.',
    'nothing_to_undo': 'Your DNS setting is already back to what it was before.',
}

# ----- the fixes panel and its list -----
PANEL_HEADING = 'Fixes'
PANEL_TEXT = 'Each fix says what it changes and asks you first. A DNS switch can be undone below.'
RECENT = 'Recent fixes'
NO_FIXES = 'No fixes yet.'
HEAD = {'when': 'When', 'fix': 'Fix', 'result': 'Result'}
UNDO = 'Undo'
ENTRY = {'flush_dns': 'Cleared the DNS cache', 'set_dns': 'Switched DNS to {servers}',
         'undo': 'Put DNS back to {servers}', 'renew_ip': 'Renewed the IP address'}
STATUS = {'done': 'Done', 'undone': 'Undone', 'failed': 'Didn’t work; nothing changed',
          'rolled_back': 'Didn’t work; old setting put back', 'not_restored': 'Didn’t work; old setting not back',
          'interrupted': 'Interrupted: the app closed during the fix', 'no_address': 'Done; address not back yet',
          'started': 'Running…'}

language.register(__name__)
