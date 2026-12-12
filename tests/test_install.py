"""Installing a helper program: a fake download (never the network), the checksum, unpacking only the program,
leaving nothing behind, Cancel, and the Install control. Plus a sanity check of the pinned download data."""
from __future__ import annotations

import hashlib
import io
import re
import tarfile
import zipfile
from pathlib import Path

import pytest

from core import install, paths, programs
from core.cancel import CancelToken
from core.errors import Cancelled, HealthError
from core.programs import Download, Program


def zip_bytes(files: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def tar_bytes(files: dict) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w:gz') as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return out.getvalue()


def program_for(archive: bytes, member='tool.exe', url='https://github.com/example/tool/releases/download/v1/tool.zip'):
    spec = Download(url, hashlib.sha256(archive).hexdigest(), len(archive), member)
    return Program('tool', ('windows', 'mac'), installable=True, version='1', publisher='github.com/example/tool',
                   downloads={'windows': spec, 'mac': Download(url, spec.sha256, spec.size, 'tool')})


def serving(archive: bytes, seen=None):
    def fetch(url, target, progress=None, cancel=None):
        if seen is not None:
            seen.append(url)
        for start in range(0, len(archive), 100):
            if cancel:
                cancel.check()
            with open(target, 'ab' if start else 'wb') as out:
                out.write(archive[start:start + 100])
            if progress:
                progress(min(len(archive), start + 100), len(archive))
    return fetch


class FakeJob:
    def __init__(self):
        self.token, self.reports = CancelToken(), []

    def report(self, progress=None, message=None):
        self.reports.append((progress, message))


def folder_names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def test_a_download_is_checked_and_only_the_program_is_unpacked(tmp_path):
    archive = zip_bytes({'README.md': b'hello', 'sub/tool.exe': b'PROGRAM'})
    seen, job = [], FakeJob()
    path = install.install(program_for(archive), 'windows', job, fetch=serving(archive, seen), folder=tmp_path / 'p')
    assert path == tmp_path / 'p' / 'tool.exe' and path.read_bytes() == b'PROGRAM'
    assert folder_names(tmp_path / 'p') == ['tool.exe']             # no README, no leftovers
    assert seen == ['https://github.com/example/tool/releases/download/v1/tool.zip']
    progress = [p for p, _ in job.reports]
    assert progress[0] == 0.0 and progress[-1] == 100.0 and progress == sorted(progress)


def test_a_mac_archive_is_unpacked_and_made_runnable(tmp_path):
    archive = tar_bytes({'LICENSE': b'x', 'tool': b'MACHO'})
    path = install.install(program_for(archive), 'mac', FakeJob(), fetch=serving(archive), folder=tmp_path / 'p')
    assert path.name == 'tool' and path.read_bytes() == b'MACHO'
    assert folder_names(tmp_path / 'p') == ['tool']


def test_the_default_folder_is_the_apps_programs_folder(tmp_path):
    archive = zip_bytes({'tool.exe': b'P'})
    path = install.install(program_for(archive), 'windows', fetch=serving(archive))
    assert path.parent == paths.programs_dir()


def test_a_changed_download_is_thrown_away(tmp_path):
    archive = zip_bytes({'tool.exe': b'PROGRAM'})
    with pytest.raises(HealthError, match='does not match its published checksum'):
        install.install(program_for(archive), 'windows', FakeJob(), fetch=serving(archive + b'tampered'),
                        folder=tmp_path / 'p')
    assert folder_names(tmp_path / 'p') == []


def test_an_archive_without_the_program_installs_nothing(tmp_path):
    archive = zip_bytes({'other.exe': b'x'})
    with pytest.raises(HealthError, match='did not contain'):
        install.install(program_for(archive), 'windows', FakeJob(), fetch=serving(archive), folder=tmp_path / 'p')
    assert folder_names(tmp_path / 'p') == []


def test_a_file_name_that_climbs_out_of_the_folder_is_never_used(tmp_path):
    archive = zip_bytes({'../../evil.exe': b'x', 'tool.exe': b'GOOD'})
    path = install.install(program_for(archive), 'windows', FakeJob(), fetch=serving(archive), folder=tmp_path / 'p')
    assert path.read_bytes() == b'GOOD' and not (tmp_path / 'evil.exe').exists()


def test_cancel_stops_the_download_and_leaves_nothing(tmp_path):
    archive = zip_bytes({'tool.exe': b'P' * 1000})
    job = FakeJob()
    inner = serving(archive)

    def fetch(url, target, progress=None, cancel=None):
        job.token.cancel()
        inner(url, target, progress, cancel)

    with pytest.raises(Cancelled):
        install.install(program_for(archive), 'windows', job, fetch=fetch, folder=tmp_path / 'p')
    assert folder_names(tmp_path / 'p') == []


def test_a_new_version_replaces_the_old_program(tmp_path):
    folder = tmp_path / 'p'
    folder.mkdir()
    (folder / 'tool.exe').write_bytes(b'OLD')
    archive = zip_bytes({'tool.exe': b'NEW'})
    install.install(program_for(archive), 'windows', FakeJob(), fetch=serving(archive), folder=folder)
    assert (folder / 'tool.exe').read_bytes() == b'NEW'


def test_a_program_with_no_download_for_this_system_says_so(tmp_path):
    other = Program('x', ('windows',), installable=True)
    with pytest.raises(HealthError, match='not available'):
        install.install(other, 'windows', FakeJob(), folder=tmp_path)


def test_only_secure_addresses_are_downloaded(tmp_path):
    with pytest.raises(HealthError, match='not secure'):
        install.download_file('http://example.com/a.zip', tmp_path / 'a.zip')


def test_size_in_words():
    assert install.size_text(4_112_097) == '4.1 MB'


# ----- the pinned download data -----

@pytest.mark.parametrize('system', ['windows', 'mac'])
def test_librespeed_is_pinned_to_the_publishers_release(system):
    spec = programs.LIBRESPEED.download_for(system)
    assert spec.url.startswith('https://github.com/librespeed/speedtest-cli/releases/download/v1.0.15/')
    assert programs.LIBRESPEED.version in spec.url
    assert re.fullmatch(r'[0-9a-f]{64}', spec.sha256) and 1_000_000 < spec.size < 20_000_000
    assert spec.member == ('librespeed-cli.exe' if system == 'windows' else 'librespeed-cli')
    assert ('.zip' if system == 'windows' else '.tar.gz') in spec.url
