"""Storage explorer logic: sizes and nesting on a made-up folder tree, links that must not be followed, folders the
system refuses, other drives, the biggest-files cap, Cancel in the middle of a scan, going deeper and up, and the
sentences in both languages. Nothing here touches real folders: every tree lives in ``tmp_path``."""
from __future__ import annotations

import os
import types

import pytest

from core.cancel import CancelToken
from core.errors import Cancelled, HealthError
from core.platform import DiskInfo
from core.verdict import Status
from features.storage import logic, texts



@pytest.fixture(autouse=True)
def logical_sizes(monkeypatch):
    """Real files made by a test count their own size on every system (a Mac would count whole 4 KB blocks); the
    space-on-disk rule is tested with made-up entries that carry ``st_blocks``."""
    measure = logic._file_size
    monkeypatch.setattr(logic, '_file_size',
                        lambda stat: int(stat.st_size) if isinstance(stat, os.stat_result) else measure(stat))

def pct(value) -> str:
    """A percentage as the current language writes it: '92%' in English, '92 %' in Spanish (Mexico)."""
    from core import language
    return f'{value}%' if language.current() == language.ENGLISH else f'{value} %'


def make_tree(root):
    """Makes ``root`` and, in it: top.bin 10 B, docs/ (a.txt 100, notes/ (b.txt 1000, c.txt 20)), media/ (movie.bin 5000), empty/"""
    root.mkdir()
    (root / 'docs' / 'notes').mkdir(parents=True)
    (root / 'media').mkdir()
    (root / 'empty').mkdir()
    for path, size in (('top.bin', 10), ('docs/a.txt', 100), ('docs/notes/b.txt', 1000), ('docs/notes/c.txt', 20),
                       ('media/movie.bin', 5000)):
        (root / path).write_bytes(b'x' * size)
    return root


def run(path, **kwargs):
    return logic.scan(str(path), CancelToken(), **kwargs)


# ----- a fake file system for the cases a real one cannot make -----

class Entry:
    def __init__(self, name, parent, *, directory=False, size=0, link=False, device=None, blocks=None):
        self.name, self.path = name, os.path.join(parent, name)
        self._dir, self._size, self._link, self._device, self._blocks = directory, size, link, device, blocks

    def is_symlink(self):
        return self._link

    def is_dir(self, follow_symlinks=True):
        return self._dir

    def stat(self, follow_symlinks=True):
        info = types.SimpleNamespace(st_size=self._size)
        if self._device is not None:
            info.st_dev = self._device
        if self._blocks is not None:
            info.st_blocks = self._blocks
        return info


class Listing:
    """``os.scandir`` for a dict {folder: [entries] or an exception to raise}."""

    def __init__(self, folders):
        self.folders = folders
        self.opened = []

    def __call__(self, path):
        self.opened.append(path)
        found = self.folders[path]
        if isinstance(found, Exception):
            raise found
        return Opened(found)


class Opened(list):
    def __enter__(self):
        return iter(self)

    def __exit__(self, *args):
        return False


# ----- sizes, nesting, order -----

def test_sizes_add_up_through_the_nesting(tmp_path):
    result = run(make_tree(tmp_path / 'root'))
    root = result.root
    assert root.size == 10 + 100 + 1000 + 20 + 5000
    docs = next(n for n in root.folders if n.name == 'docs')
    notes = docs.folders[0]
    assert (docs.size, notes.size) == (1120, 1020)
    assert (root.items, docs.items, notes.items) == (9, 4, 2)          # files and folders inside, at any depth
    assert result.folders == 5 and result.unreadable == 0 and result.links == 0
    assert result.path == os.path.abspath(tmp_path / 'root')


def test_a_place_lists_its_folders_and_files_biggest_first_with_their_share(tmp_path):
    root = run(make_tree(tmp_path / 'r')).root
    rows = logic.rows_of(root)
    assert [(r.name, r.kind, r.size) for r in rows] == [
        ('media', logic.FOLDER, 5000), ('docs', logic.FOLDER, 1120), ('top.bin', logic.FILE, 10),
        ('empty', logic.FOLDER, 0)]
    assert rows[0].percent == pytest.approx(100 * 5000 / 6130) and rows[0].items == 1
    assert sum(r.percent for r in rows) == pytest.approx(100)
    assert [logic.can_open(r) for r in rows] == [True, True, False, False]       # an empty folder has nothing to open


def test_going_deeper_and_up_follows_the_tree_and_the_paths(tmp_path):
    root = run(make_tree(tmp_path / 'r')).root
    docs = logic.rows_of(root)[1]
    notes_row = logic.rows_of(docs.node)[0]
    assert (notes_row.name, notes_row.size) == ('notes', 1020)
    assert logic.path_of(docs.node, notes_row) == str(tmp_path / 'r' / 'docs' / 'notes').replace('/', os.sep)
    assert notes_row.node.parent is docs.node and docs.node.parent is root and root.parent is None
    assert [r.name for r in logic.rows_of(notes_row.node)] == ['b.txt', 'c.txt']
    assert logic.path_of(root, logic.rows_of(root)[2]) == os.path.join(root.path(), 'top.bin')


def test_an_empty_folder_and_a_root_that_is_not_there(tmp_path):
    (tmp_path / 'nothing').mkdir()
    assert logic.rows_of(run(tmp_path / 'nothing').root) == []
    with pytest.raises(HealthError, match='could not open'):
        run(tmp_path / 'missing')
    (tmp_path / 'file.txt').write_text('x')
    with pytest.raises(HealthError):
        run(tmp_path / 'file.txt')


def test_only_the_biggest_files_are_kept_by_name_and_the_rest_are_summed(tmp_path, monkeypatch):
    monkeypatch.setattr(logic, 'TOP_FILES', 3)
    (tmp_path / 'r').mkdir()
    for number, size in enumerate((50, 40, 30, 20, 10)):
        (tmp_path / 'r' / f'f{number}').write_bytes(b'x' * size)
    root = run(tmp_path / 'r').root
    assert root.size == 150 and root.items == 5
    rows = logic.rows_of(root)
    assert [(r.kind, r.size) for r in rows] == [(logic.FILE, 50), (logic.FILE, 40), (logic.FILE, 30), (logic.OTHERS, 30)]
    others = rows[-1]
    assert others.items == 2 and others.name == '' and not logic.can_open(others)
    assert logic.path_of(root, others) == root.path()                # "show it" for a sum = show the folder


# ----- links and loops -----

def test_a_symlink_loop_is_not_followed_and_nothing_is_counted_twice(tmp_path):
    root = tmp_path / 'r'
    (root / 'sub').mkdir(parents=True)
    (root / 'sub' / 'f.bin').write_bytes(b'x' * 100)
    try:
        os.symlink(root, root / 'sub' / 'loop', target_is_directory=True)         # loop → the top again
        os.symlink(root / 'sub' / 'f.bin', root / 'link.bin')                      # a file link
    except (OSError, NotImplementedError):
        pytest.skip('this system does not let this test make symbolic links')
    result = run(root)
    assert result.root.size == 100 and result.links == 2 and result.folders == 2
    assert 'skipped' in logic.limited_note(result)


@pytest.mark.skipif(os.name != 'nt', reason='junctions are a Windows thing')
def test_a_junction_loop_is_not_followed(tmp_path):
    import _winapi
    root = tmp_path / 'r'
    (root / 'sub').mkdir(parents=True)
    (root / 'sub' / 'f.bin').write_bytes(b'x' * 100)
    try:
        _winapi.CreateJunction(str(root), str(root / 'sub' / 'loop'))
    except OSError:
        pytest.skip('this system does not let this test make a junction')
    result = run(root)
    assert result.root.size == 100 and result.links == 1 and result.folders == 2


def test_another_drive_mounted_inside_is_not_entered(tmp_path):
    top = str(tmp_path)
    here = os.stat(top).st_dev
    listing = Listing({top: [Entry('mine', top, directory=True, device=here),
                             Entry('usb', top, directory=True, device=here + 7)],
                       os.path.join(top, 'mine'): [Entry('a', os.path.join(top, 'mine'), size=5)]})
    result = run(top, scandir=listing)
    assert result.other_drives == 1 and result.root.size == 5
    assert os.path.join(top, 'usb') not in listing.opened


# ----- folders the system refuses -----

def test_a_folder_that_refuses_is_counted_and_the_scan_goes_on(tmp_path):
    top = str(tmp_path)
    secret, fine = os.path.join(top, 'secret'), os.path.join(top, 'fine')
    listing = Listing({top: [Entry('secret', top, directory=True), Entry('fine', top, directory=True)],
                       secret: PermissionError(13, 'Access is denied'),
                       fine: [Entry('x', fine, size=700)]})
    result = run(top, scandir=listing)
    assert result.unreadable == 1 and result.root.size == 700
    rows = logic.rows_of(result.root)
    assert {r.name: r.unreadable for r in rows} == {'secret': True, 'fine': False}
    assert not logic.can_open(next(r for r in rows if r.name == 'secret'))
    assert logic.limited_note(result)


def test_a_file_that_cannot_be_measured_is_counted_too(tmp_path):
    top = str(tmp_path)

    class Broken(Entry):
        def stat(self, follow_symlinks=True):
            raise PermissionError(13, 'no')
    result = run(top, scandir=Listing({top: [Broken('x', top, size=1), Entry('y', top, size=2)]}))
    assert result.unreadable == 1 and result.root.size == 2


def test_the_scan_may_not_start_on_a_root_that_refuses(tmp_path):
    top = str(tmp_path)
    result = run(top, scandir=Listing({top: PermissionError(13, 'no')}))
    assert result.unreadable == 1 and result.root.unreadable and result.root.size == 0


# ----- sizes on disk (Mac) or the file's own size (Windows) -----

def test_the_space_on_disk_is_used_where_the_system_gives_it(tmp_path):
    top = str(tmp_path)
    listing = Listing({top: [Entry('small', top, size=10, blocks=8), Entry('plain', top, size=300)]})
    assert run(top, scandir=listing).root.size == 8 * 512 + 300


@pytest.mark.parametrize('attribute', [0x400000, 0x40000, 0x1000])
def test_a_cloud_only_file_takes_no_space(attribute):
    """Windows: a OneDrive placeholder reports the cloud copy's size but takes nothing on this drive."""
    here = types.SimpleNamespace(st_size=5_000_000, st_file_attributes=0x20)
    cloud = types.SimpleNamespace(st_size=5_000_000, st_file_attributes=0x20 | attribute)
    assert logic._file_size(here) == 5_000_000 and logic._file_size(cloud) == 0


def test_the_page_says_which_kind_of_size_it_counted(tmp_path, in_language):
    result = run(make_tree(tmp_path / 'r'))
    text = logic.details_for(result, result.root)
    assert (texts.SIZES_ALLOCATED if result.allocated else texts.SIZES_FILE) in text
    assert logic.format_count(9) in text


# ----- cancel and progress -----

def test_cancel_in_the_middle_of_a_scan_stops_it(tmp_path):
    for number in range(30):
        (tmp_path / f'd{number}').mkdir()
    token = CancelToken()
    ticks = iter(range(10_000))
    seen = []

    def report(folders, size):
        seen.append(folders)
        if folders >= 5:
            token.cancel()

    with pytest.raises(Cancelled):
        logic.scan(str(tmp_path), token, report, clock=lambda: next(ticks))      # every folder is a quarter hour later
    assert 5 <= seen[-1] < 31


def test_progress_is_reported_rarely_and_it_rests_now_and_then(tmp_path):
    for number in range(120):
        (tmp_path / f'd{number}').mkdir()
    now = [0.0]
    reports, rests = [], []
    logic.scan(str(tmp_path), CancelToken(), lambda f, s: reports.append(f), clock=lambda: now[0], sleep=rests.append)
    assert reports == [] and len(rests) == 2 and set(rests) == {logic.YIELD_SLEEP}       # 121 folders: 2 rests of 50
    ticks = iter(x * 0.1 for x in range(1000))
    reports.clear()
    logic.scan(str(tmp_path), CancelToken(), lambda f, s: reports.append(f), clock=lambda: next(ticks), sleep=lambda s: None)
    assert 20 < len(reports) < 121             # about every third folder (0.25 s apart on a 0.1 s clock)


# ----- drives and the sentences -----

DISKS = [DiskInfo('C:', 'C:\\', 500 * 1024 ** 3, 90 * 1024 ** 3, True), DiskInfo('D:', 'D:\\', 1000, 500),
         DiskInfo('Big', 'C:\\Mounted', 10, 5)]


@pytest.mark.skipif(os.name != 'nt', reason='drive letters')
def test_the_drive_holding_a_path_is_the_one_with_the_longest_mount():
    assert logic.disk_for('C:\\Users\\x', DISKS).name == 'C:'
    assert logic.disk_for('c:\\users', DISKS).name == 'C:'                       # letters are not case-sensitive
    assert logic.disk_for('C:\\Mounted\\sub', DISKS).name == 'Big'
    assert logic.disk_for('E:\\', DISKS) is None
    assert logic.is_drive_root('c:\\', DISKS[0]) and not logic.is_drive_root('C:\\Users', DISKS[0])


def test_mac_style_mounts(tmp_path):
    disks = [DiskInfo('Macintosh HD', '/', 100, 50, True), DiskInfo('Backup', '/Volumes/Backup', 100, 50)]
    assert logic.disk_for('/Users/x/Movies', disks).name == 'Macintosh HD'
    assert logic.disk_for('/Volumes/Backup/a', disks).name == 'Backup'
    assert logic.disk_for('/Volumes/BackupTwo/a', disks).name == 'Macintosh HD'     # a longer name is not the same drive


def test_numbers_in_words():
    assert logic.format_bytes(0) == '0 B' and logic.format_bytes(1500) == '1 KB'
    assert logic.format_bytes(5 * 1024 ** 2) == '5.0 MB' and logic.format_bytes(210 * 1000 ** 3, 1000) == '210.0 GB'
    assert logic.format_bytes(3 * 1024 ** 4) == '3.0 TB'
    assert [logic.format_percent(v) for v in (0, 0.2, 49.6, 100)] == [pct(0), pct('< 1'), pct(50), pct(100)]
    assert logic.format_count(1234567) == '1,234,567'


def tree_for_verdict():
    users = logic.Node('Users', None)
    users.size = 210 * 1024 ** 3
    other = logic.Node('Windows', None)
    other.size = 30 * 1024 ** 3
    top = logic.Node('C:\\', None)
    for child in (other, users):
        child.parent = top
        top.folders.append(child)
    top.size = users.size + other.size
    return top, users


def test_a_whole_drive_says_how_full_it_is_and_what_is_biggest(in_language):
    top, _ = tree_for_verdict()
    drive = DiskInfo('C:', 'C:\\', 500 * 1024 ** 3, 90 * 1024 ** 3)             # 410 of 500 = 82 %
    verdict = logic.verdict_for(top, drive, at_drive=True)
    assert verdict.status == Status.GOOD
    assert '82' in verdict.text and 'Users' in verdict.text and '210.0 GB' in verdict.text
    if in_language == 'en':
        assert verdict.text == 'Drive C: is 82% full. The biggest folder here is Users (210.0 GB).'
    assert logic.details_for(run_stub(top), top, drive)           # numbers under the verdict, in the same language


def run_stub(top):
    return logic.Scan(top, 3, 0, 0, 0, False, 0.1)


@pytest.mark.parametrize('free, status', [(60, Status.GOOD), (49, Status.GOOD), (10, Status.WARNING),
                                          (5, Status.CRITICAL), (4, Status.CRITICAL)])
def test_a_nearly_full_drive_is_a_warning_then_critical(free, status):
    top, _ = tree_for_verdict()
    assert logic.verdict_for(top, DiskInfo('C:', 'C:\\', 100, free), at_drive=True).status == status


def test_a_folder_says_what_it_takes_and_what_is_biggest_inside(in_language):
    top, users = tree_for_verdict()
    verdict = logic.verdict_for(users, DiskInfo('C:', 'C:\\', 100, 50))        # not at the drive: no "% full"
    assert verdict.status == Status.GOOD and 'Users' in verdict.text and '210.0 GB' in verdict.text
    assert '%' not in verdict.text
    leaf = logic.Node('Leaf', users)
    leaf.files, leaf.items, leaf.size = [(40, 'big.iso'), (9, 'small')], 2, 49
    assert 'big.iso' in logic.verdict_for(leaf).text
    assert logic.verdict_for(logic.Node('Void', None)).text.startswith('Void')


def test_the_limited_note_names_what_was_left_out(in_language):
    stub = logic.Scan(logic.Node('x', None), 3, 2, 0, 0, True, 0.1)
    assert '2' in logic.limited_note(stub)
    assert logic.limited_note(logic.Scan(logic.Node('x', None), 3, 0, 0, 0, True, 0.1)) == ''
    both = logic.Scan(logic.Node('x', None), 3, 1, 2, 1, True, 0.1)
    assert '1' in logic.limited_note(both) and '3' in logic.limited_note(both)


# ----- the Mac's two volumes (system + Data, joined by firmlinks) -----

def test_the_macs_data_volume_counts_as_the_same_drive_and_is_not_counted_twice(tmp_path):
    top = str(tmp_path)
    here = os.stat(top).st_dev
    data = os.path.join(top, 'Data')                  # stands for /System/Volumes/Data
    users, usb = os.path.join(top, 'Users'), os.path.join(top, 'usb')
    listing = Listing({top: [Entry('Users', top, directory=True, device=here + 1),     # a firmlink into the Data volume
                             Entry('Data', top, directory=True, device=here + 1),
                             Entry('usb', top, directory=True, device=here + 9)],
                       users: [Entry('me.bin', users, size=900)], data: [Entry('again.bin', data, size=900)],
                       usb: [Entry('x', usb, size=5)]})
    without = run(top, scandir=listing)
    assert without.root.size == 0 and without.other_drives == 3          # the old rule: everything skipped, a tiny total
    listing.opened.clear()
    result = run(top, scandir=listing, same_drive={here + 1}, skip={data})
    assert result.root.size == 900 and result.other_drives == 2          # Data's twin and the USB stick are not entered
    assert data not in listing.opened and usb not in listing.opened and users in listing.opened


def test_the_mac_platform_gives_the_data_volume_only_for_the_startup_volume():
    from core.platform.mac import MacPlatform
    mac = MacPlatform(ps=object())
    assert mac.same_drive_devices('/', stat=lambda p: types.SimpleNamespace(st_dev=77) if p == mac.DATA_VOLUME else 1 / 0) == {77}
    assert mac.duplicate_paths('/') == {'/System/Volumes/Data'}
    assert mac.same_drive_devices('/Volumes/Backup') == frozenset() and mac.duplicate_paths('/Volumes/Backup') == frozenset()
    assert mac.same_drive_devices('/Users/me') == frozenset() and mac.duplicate_paths('/Users/me') == frozenset()

    def old_mac(path):
        raise FileNotFoundError(path)
    assert mac.same_drive_devices('/', stat=old_mac) == frozenset()          # a Mac without a Data volume


def test_other_systems_have_no_extra_volumes(tmp_path):
    from core.platform.common import BasePlatform
    assert BasePlatform(ps=object()).same_drive_devices('/') == frozenset()
    assert BasePlatform(ps=object()).duplicate_paths('/') == frozenset()


# ----- one of something -----

def test_counts_of_one_are_worded_in_the_singular(in_language):
    en = in_language == 'en'
    assert ('1 folder' in texts.PROGRESS.format(1, size='x')) == en
    assert ('1 file or folder' in texts.PLACE_NUMBERS.format(1, size='x')) == en
    assert ('1 smaller file' in texts.SMALLER_FILES.format(1)) == en and '1,234' in texts.SMALLER_FILES.format(1234)
    assert ('2 folders' in texts.PROGRESS.format(2, size='x')) == en
    assert texts.SMALLER_FILES.format(1) != texts.SMALLER_FILES.format(2).replace('2', '1')
