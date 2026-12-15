"""Storage explorer, without Qt: scan a folder or drive into a tree of sizes, list one place of it (biggest first) and
word the verdict. READ-ONLY: nothing here (or anywhere in this tool) deletes, moves, renames or writes a file.

How a scan works
- One iterative walk with ``os.scandir`` (a stack, no recursion, so no depth limit). Each folder becomes a ``Node``
  with the size of its own files; when the walk is over the sizes are added up the tree (children before parents).
- Symlinks, junctions (and Mac mount points: other ``st_dev``, except the Mac's Data
  volume, see core.platform.mac) are not followed: nothing is counted twice and a loop
  cannot trap the scan. Folders the system refuses ("access denied") are counted, not treated as an error.
- Sizes: the space the file takes on disk (``st_blocks``) where the system gives it for free (Mac), else the file's size.
  Windows' ``scandir`` has no allocated size without one more call per file, so there it is the plain file size;
  ``Scan.allocated`` says which one was used. Hard links are counted once per name (not told apart).
- To keep the memory small, a folder keeps its biggest ``TOP_FILES`` files by name; the rest are one summed row.
- The scan checks the Cancel token for every folder, reports progress at most every ``PROGRESS_EVERY`` seconds and
  rests ``YIELD_SLEEP`` seconds every ``YIELD_EVERY`` folders so the window and other programs stay smooth.
"""
from __future__ import annotations

import heapq
import os
import time
from dataclasses import dataclass

from core.errors import HealthError
from core.verdict import Status, Verdict

from . import texts

TOP_FILES = 100             # files kept by name per folder (the rest are summed into one row)
PROGRESS_EVERY = 0.25       # seconds between progress reports
YIELD_EVERY = 50            # folders between two short rests
YIELD_SLEEP = 0.001         # seconds of rest
WARNING_FULL = 90           # drive this full (%) = warning, like the Overview's "less than 10 % free"
CRITICAL_FULL = 95          # drive this full (%) = critical
ALLOCATED = hasattr(os.stat_result, 'st_blocks')        # this system tells the space a file really takes (Mac)

FOLDER, FILE, OTHERS = 'folder', 'file', 'others'


class Node:
    """One scanned folder. ``size`` and ``items`` include everything inside it (after ``scan`` has added up)."""
    __slots__ = ('name', 'parent', 'size', 'items', 'folders', 'files', 'other_count', 'other_size', 'unreadable')

    def __init__(self, name: str, parent: 'Node | None'):
        self.name = name                    # the folder's name (the whole path for the place that was scanned)
        self.parent = parent
        self.size = 0                       # bytes
        self.items = 0                      # files and folders inside, at any depth
        self.folders: list[Node] = []
        self.files: list[tuple[int, str]] = []      # (size, name) of the biggest files directly in this folder
        self.other_count = 0                # the files that are not in ``files`` ...
        self.other_size = 0                 # ... and their size
        self.unreadable = False             # the system refused to list this folder

    def path(self) -> str:
        names = []
        node = self
        while node.parent is not None:
            names.append(node.name)
            node = node.parent
        return os.path.join(node.name, *reversed(names)) if names else node.name


@dataclass
class Scan:
    root: Node
    folders: int            # folders read
    unreadable: int         # folders (and files) the system would not let the app read
    links: int              # symlinks and junctions not followed
    other_drives: int       # folders that are other drives' mount points, not entered
    allocated: bool         # sizes are the space on disk (True) or the files' own sizes (False)
    seconds: float

    @property
    def path(self) -> str:
        return self.root.name

    @property
    def size(self) -> int:
        return self.root.size


@dataclass(frozen=True)
class Row:
    kind: str                       # FOLDER, FILE or OTHERS (a sum of small files, not openable)
    name: str                       # '' for OTHERS
    size: int
    percent: float                  # of the folder being shown
    items: int                      # FOLDER: things inside; OTHERS: how many files; FILE: 1
    node: Node | None = None        # the FOLDER's node
    unreadable: bool = False


# ---------- numbers in words ----------

def format_bytes(count: float, base: int = 1024) -> str:
    """A size in words, in 1024s (Explorer) or 1000s (Finder): ``size_base`` of the platform."""
    for unit in ('B', 'KB', 'MB', 'GB'):
        if abs(count) < base:
            return f'{count:.0f} {unit}' if unit in ('B', 'KB') else f'{count:.1f} {unit}'
        count /= base
    return f'{count:.1f} TB' if count < 100 else f'{count:.0f} TB'


def format_percent(value: float) -> str:
    if value <= 0:
        return texts.PERCENT.format(value=0)
    return texts.UNDER_ONE_PERCENT if value < 1 else texts.PERCENT.format(value=f'{value:.0f}')


def format_count(count: int) -> str:
    return f'{count:,}'


# ---------- scanning ----------

CLOUD_ONLY = 0x400000 | 0x40000 | 0x1000   # Windows: recall on data access / on open, offline (OneDrive placeholders)


def _file_size(stat) -> int:
    if getattr(stat, 'st_file_attributes', 0) & CLOUD_ONLY:
        return 0                            # a cloud-only file takes no space on this drive (its size is the cloud copy's)
    blocks = getattr(stat, 'st_blocks', None)
    if blocks is not None:
        return int(blocks) * 512
    return int(getattr(stat, 'st_size', 0) or 0)


def _is_link(entry) -> bool:
    if entry.is_symlink():
        return True
    junction = getattr(entry, 'is_junction', None)         # Windows junctions and mounted-folder drives (Python 3.12+)
    return bool(junction and junction())


def scan(root: str, token, report=None, *, same_drive=frozenset(), skip=frozenset(), scandir=os.scandir,
         clock=time.monotonic, sleep=time.sleep) -> Scan:
    """Add up the sizes below ``root``. ``token`` is a core.cancel.CancelToken (Cancel raises Cancelled). ``report`` is
    called as ``report(folders_read, bytes_so_far)`` every so often. ``same_drive`` are device numbers that count as this
    drive besides the root's own and ``skip`` full paths not to enter (both from the platform: the Mac's Data volume).
    ``scandir`` / ``clock`` / ``sleep`` are for tests."""
    root = os.path.abspath(root)
    begun = clock()
    try:
        root_device = os.stat(root).st_dev
        if not os.path.isdir(root):
            raise NotADirectoryError(root)
    except OSError as error:
        raise HealthError(texts.CANNOT_OPEN.format(path=root)) from error
    accepted = {root_device, 0, *same_drive}
    top = Node(root, None)
    order = [top]                               # parents come before their children
    stack = [(top, root)]
    folders = unreadable = links = other_drives = 0
    total = 0
    last_report = begun
    while stack:
        token.check()
        node, path = stack.pop()
        folders += 1
        found: list[tuple[int, str]] = []
        try:
            with scandir(path) as entries:
                for entry in entries:
                    try:
                        if _is_link(entry):
                            links += 1
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stat = entry.stat(follow_symlinks=False)
                            if entry.path in skip or getattr(stat, 'st_dev', root_device) not in accepted:
                                other_drives += 1       # another drive mounted here (Mac), or reached another way
                                continue
                            child = Node(entry.name, node)
                            node.folders.append(child)
                            order.append(child)
                            stack.append((child, entry.path))
                        else:
                            size = _file_size(entry.stat(follow_symlinks=False))
                            found.append((size, entry.name))
                            total += size
                    except OSError:
                        unreadable += 1
        except OSError:
            node.unreadable = True
            unreadable += 1
        _keep_files(node, found)
        if report is not None:
            now = clock()
            if now - last_report >= PROGRESS_EVERY:
                last_report = now
                report(folders, total)
        if folders % YIELD_EVERY == 0:
            sleep(YIELD_SLEEP)
    token.check()
    for node in reversed(order):                # children first: add each folder to its parent
        parent = node.parent
        if parent is not None:
            parent.size += node.size
            parent.items += node.items + 1
    return Scan(top, folders, unreadable, links, other_drives, ALLOCATED, clock() - begun)


def _keep_files(node: Node, found: list[tuple[int, str]]):
    """Put the folder's own files on the node: the biggest ``TOP_FILES`` by name, the rest summed. ``size`` and
    ``items`` start as the files' own totals (``scan`` adds the sub-folders afterwards)."""
    node.size = sum(size for size, _ in found)
    node.items = len(found)
    if len(found) > TOP_FILES:
        node.files = heapq.nlargest(TOP_FILES, found)
        node.other_count = len(found) - TOP_FILES
        node.other_size = node.size - sum(size for size, _ in node.files)
    else:
        node.files = found


# ---------- what one place shows ----------

def rows_of(node: Node) -> list[Row]:
    """The folders and files directly in ``node``, biggest first (ties by name; the sum of small files after a tie)."""
    whole = node.size
    rows = [Row(FOLDER, child.name, child.size, _share(child.size, whole), child.items, child, child.unreadable)
            for child in node.folders]
    rows += [Row(FILE, name, size, _share(size, whole), 1) for size, name in node.files]
    if node.other_count:
        rows.append(Row(OTHERS, '', node.other_size, _share(node.other_size, whole), node.other_count))
    rows.sort(key=lambda row: (-row.size, row.kind == OTHERS, row.name.lower()))
    return rows


def _share(part: int, whole: int) -> float:
    return 100.0 * part / whole if whole > 0 else 0.0


def path_of(node: Node, row: Row) -> str:
    """The full path of a row of ``node`` (``OTHERS`` has none: it is many files: the folder itself)."""
    if row.kind == OTHERS:
        return node.path()
    return os.path.join(node.path(), row.name)


def can_open(row: Row) -> bool:
    """Only a folder that was read and holds something can be opened one level deeper."""
    return row.kind == FOLDER and row.node is not None and bool(row.node.folders or row.node.files or row.node.other_count)


# ---------- drives ----------

def _same(path: str) -> str:
    return os.path.normcase(os.path.abspath(path)).rstrip('\\/')


def disk_for(path: str, disks):
    """The drive (a ``DiskInfo``) that holds ``path``: the one with the longest matching mount point, else None."""
    here = _same(path)
    best, length = None, -1
    for disk in disks or ():
        mount = _same(disk.mount)
        if (here == mount or here.startswith(mount + os.sep) or here.startswith(mount + '/')) and len(mount) > length:
            best, length = disk, len(mount)
    return best


def is_drive_root(path: str, disk) -> bool:
    return disk is not None and _same(path) == _same(disk.mount)


# ---------- the verdict ----------

def drive_fill(disk) -> tuple[int, Status] | None:
    """How full the drive is (rounded %) and what that means: a warning from ``WARNING_FULL`` %, critical from
    ``CRITICAL_FULL`` %. None when the drive is unknown or says it has no size. The one source for the verdict and
    the page's drive row."""
    if disk is None or disk.total <= 0:
        return None
    percent = round(100 * (disk.total - disk.free) / disk.total)
    status = (Status.CRITICAL if percent >= CRITICAL_FULL else Status.WARNING if percent >= WARNING_FULL
              else Status.GOOD)
    return percent, status


def verdict_parts(node: Node, disk=None, base: int = 1024, *, at_drive: bool = False) -> tuple[Status, str, str]:
    """The verdict in two parts: (status, first sentence, second sentence). The first says how full the drive is when
    ``at_drive`` (the whole drive was scanned and its root is shown), else what the folder takes; the second names the
    biggest folder (or file) here, or says there is nothing in it."""
    status = Status.GOOD
    fill = drive_fill(disk) if at_drive else None
    if fill is not None:
        percent, status = fill
        first = texts.DRIVE_FULL.format(drive=disk.name, percent=percent)
    else:
        first = texts.FOLDER_TAKES.format(name=node.name, size=format_bytes(node.size, base))
    rows = rows_of(node)
    folder = next((row for row in rows if row.kind == FOLDER), None)
    biggest_file = next((row for row in rows if row.kind == FILE), None)
    if folder is not None:
        second = texts.BIGGEST_FOLDER.format(name=folder.name, size=format_bytes(folder.size, base))
    elif biggest_file is not None:
        second = texts.BIGGEST_FILE.format(name=biggest_file.name, size=format_bytes(biggest_file.size, base))
    else:
        second = texts.NOTHING_HERE
    return status, first, second


def verdict_for(node: Node, disk=None, base: int = 1024, *, at_drive: bool = False) -> Verdict:
    """The plain sentence for the place being shown (both parts of ``verdict_parts`` joined)."""
    status, first, second = verdict_parts(node, disk, base, at_drive=at_drive)
    return Verdict(status, f'{first} {second}')


def details_for(scan_result: Scan, node: Node, disk=None, base: int = 1024) -> str:
    """The numbers under the verdict: this place, the drive it is on, and what was counted."""
    parts = [texts.PLACE_NUMBERS.format(node.items, size=format_bytes(node.size, base))]
    if disk is not None and disk.total > 0:
        parts.append(texts.DRIVE_NUMBERS.format(used=format_bytes(disk.total - disk.free, base),
                                                total=format_bytes(disk.total, base),
                                                free=format_bytes(disk.free, base)))
    parts.append(texts.SIZES_ALLOCATED if scan_result.allocated else texts.SIZES_FILE)
    return ' · '.join(parts)


def limited_note(scan_result: Scan) -> str:
    """Why the numbers can be lower than the drive's own: empty when nothing was left out."""
    notes = []
    if scan_result.unreadable:
        notes.append(texts.UNREADABLE.format(scan_result.unreadable))
    if scan_result.links or scan_result.other_drives:
        notes.append(texts.SKIPPED.format(scan_result.links + scan_result.other_drives))
    return ' '.join(notes)
