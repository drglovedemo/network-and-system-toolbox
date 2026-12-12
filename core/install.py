"""Installing a helper program into the app's own programs folder (``core.paths.programs_dir``). No Qt.

Only after the owner clicks Install. One pinned file from the publisher's GitHub release is downloaded (https), its
SHA-256 checksum is checked against the one pinned in ``core.programs``, and only the program itself is taken out of
the archive (never any other file, never a path from inside the archive). Nothing is installed on the system, no
administrator rights are used, and a failed or cancelled download leaves nothing behind.

``install(program, system_name, job)`` is written to run as a ``core.jobs.Job`` (progress and Cancel). The download
itself is a function that can be replaced (``fetch``, or ``download_file`` in tests), so tests never touch the network.
"""
from __future__ import annotations

import hashlib
import os
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from . import paths, texts
from .errors import HealthError
from .programs import Download, Program

CHUNK = 64 * 1024
TIMEOUT = 20                    # seconds without an answer from the server before the download gives up
USER_AGENT = 'Health-Multitool'


def download_file(url: str, target: Path, progress=None, cancel=None) -> None:
    """Download ``url`` into the file ``target``. ``progress(done, total)`` is called after each piece; ``cancel``
    (a core.cancel.CancelToken) stops it at once. Raises HealthError with a plain message when it fails."""
    if not url.startswith('https://'):
        raise HealthError(texts.INSTALL_NOT_HTTPS)
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer, open(target, 'wb') as out:
            total = int(answer.headers.get('Content-Length') or 0)
            done = 0
            while True:
                if cancel:
                    cancel.check()
                piece = answer.read(CHUNK)
                if not piece:
                    break
                out.write(piece)
                done += len(piece)
                if progress:
                    progress(done, total)
    except urllib.error.HTTPError as error:
        raise HealthError(texts.INSTALL_SERVER_ERROR.format(code=error.code)) from error
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise HealthError(texts.INSTALL_NO_CONNECTION.format(detail=getattr(error, 'reason', error))) from error


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for piece in iter(lambda: stream.read(CHUNK), b''):
            digest.update(piece)
    return digest.hexdigest()


def _extract(archive: Path, member: str, target: Path) -> None:
    """Copy the one file called ``member`` (anywhere inside the archive) to ``target``."""
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zipped:
            names = [n for n in zipped.namelist() if n.rsplit('/', 1)[-1] == member]
            if not names:
                raise HealthError(texts.INSTALL_MISSING_PROGRAM.format(program=member))
            with zipped.open(names[0]) as source, open(target, 'wb') as out:
                _copy(source, out)
        return
    try:
        with tarfile.open(archive) as tarred:
            found = next((m for m in tarred.getmembers() if m.isfile() and m.name.rsplit('/', 1)[-1] == member), None)
            source = tarred.extractfile(found) if found else None
            if source is None:
                raise HealthError(texts.INSTALL_MISSING_PROGRAM.format(program=member))
            with source, open(target, 'wb') as out:
                _copy(source, out)
    except tarfile.TarError as error:
        raise HealthError(texts.INSTALL_BAD_ARCHIVE) from error


def _copy(source, out) -> None:
    for piece in iter(lambda: source.read(CHUNK), b''):
        out.write(piece)


def size_text(size: int) -> str:
    """'4.1 MB' (the way a download is usually shown, in 1000s)."""
    return f'{size / 1_000_000:.1f} MB'


def install(program: Program, system_name: str, job=None, *, fetch=None, folder: Path | None = None) -> Path:
    """Download, check and unpack ``program`` for this system. Returns the installed file's path. Reports progress
    to ``job`` (0-100) and stops with Cancelled when the job is cancelled."""
    spec: Download | None = program.download_for(system_name)
    if spec is None:
        raise HealthError(texts.INSTALL_NOT_AVAILABLE.format(program=program.id))
    folder = Path(folder) if folder else paths.programs_dir()
    token = job.token if job is not None else None

    def report(progress, message):
        if job is not None:
            job.report(progress, message)

    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise HealthError(texts.INSTALL_CANNOT_SAVE.format(folder=folder, detail=error.strerror or error)) from error
    exe = program.id + ('.exe' if system_name == 'windows' else '')
    part = folder / f'{program.id}.download'
    unpacked = folder / f'{exe}.new'
    try:
        report(0.0, texts.INSTALL_DOWNLOADING.format(program=program.id, size=size_text(spec.size)))

        def downloading(done, total):
            total = total or spec.size
            report(min(90.0, 90.0 * done / total) if total else None,
                   texts.INSTALL_DOWNLOADING.format(program=program.id, size=size_text(total)))

        (fetch or download_file)(spec.url, part, downloading, token)
        if token:
            token.check()
        report(92.0, texts.INSTALL_CHECKING)
        if sha256_of(part) != spec.sha256:
            raise HealthError(texts.INSTALL_CHECKSUM.format(program=program.id))
        report(96.0, texts.INSTALL_UNPACKING)
        _extract(part, spec.member, unpacked)
        if token:
            token.check()
        os.chmod(unpacked, 0o755)
        final = folder / exe
        os.replace(unpacked, final)
        report(100.0, texts.INSTALL_DONE.format(program=program.id))
        return final
    except OSError as error:
        raise HealthError(texts.INSTALL_CANNOT_SAVE.format(folder=folder, detail=error.strerror or error)) from error
    finally:
        for leftover in (part, unpacked):           # a failed or cancelled install leaves nothing behind
            try:
                leftover.unlink(missing_ok=True)
            except OSError:
                pass
