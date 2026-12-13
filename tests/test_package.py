"""Archive safety and swapping. Only test-owned installation and user folders are used."""
import io
import json
import stat
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from build_app import write_zip
from core import LICENSE_FILES, VERSION_TEXT, paths
from core.cancel import CancelToken
from core.errors import Cancelled, HealthError
from core.platform.bundle import MAC, WIN, Layout
from core.updates import archive, releases, stage, transaction

NEW = 'v.1.2.3'


def package(root, tag, layout=WIN):
    resources = root / layout.resources
    resources.mkdir(parents=True)
    (resources / archive.MANIFEST).write_text(json.dumps(
        dict(format=1, platform=layout.key, version=tag, tools=['overview'])))
    (resources / 'updater.bin').write_bytes(b'updater')
    exe = root / layout.executable
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_text(tag)
    exe.chmod(0o755)
    if layout == MAC:
        (root / 'Contents/Info.plist').write_bytes(b'plist')
    return root


def packed(tmp_path, layout=WIN):
    source = package(tmp_path / 'build' / layout.folder, NEW, layout)
    data = tmp_path / 'release.zip'
    write_zip(source, data)
    return data


@pytest.mark.parametrize('layout', [MAC, WIN])
def test_reads_our_own_zips(tmp_path, layout):
    root = archive.unpack(packed(tmp_path, layout), tmp_path / 'fresh', layout, NEW, CancelToken())
    assert (root / layout.executable).read_text() == NEW


@pytest.mark.parametrize('name', ['../bad', '/bad', 'C:/bad', 'a\\bad', 'bad:name', 'nul.txt', 'CON',
                                  'bad.', './bad', 'a//b', 'a/../b', 'UPDATER.bin', 'a*', 'bad '])
def test_rejects_unsafe_paths(tmp_path, name):
    data = packed(tmp_path)
    with zipfile.ZipFile(data, 'a') as out:
        out.writestr(WIN.folder + '/_internal/' + name.replace('\\', '~'), 'bad')
    if '\\' in name:  # Windows normalises paths at write time. Patch both ZIP headers.
        data.write_bytes(data.read_bytes().replace(b'a~bad', b'a\\bad'))
    with pytest.raises(HealthError):
        archive.unpack(data, tmp_path / 'fresh', WIN, NEW, CancelToken())
    assert not (tmp_path / 'bad').exists()


@pytest.mark.parametrize('layout,link', [(WIN, 'updater.bin'), (MAC, '../../../outside'),
                                         (MAC, '/tmp'), (MAC, 'link/../../escape')])
def test_reject_escaping_or_unsupported_link(tmp_path, layout, link):
    data = packed(tmp_path, layout)
    with zipfile.ZipFile(data, 'a') as out:
        entry = zipfile.ZipInfo(f'{layout.folder}/{layout.resources}/link')
        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
        out.writestr(entry, link)
    with pytest.raises(HealthError):
        archive.unpack(data, tmp_path / 'fresh', layout, NEW, CancelToken())


@pytest.mark.parametrize('problem', ['truncated', 'platform', 'version', 'limit', 'file count'])
def test_bad_package(tmp_path, monkeypatch, problem):
    data = packed(tmp_path)
    if problem == 'truncated':
        data.write_bytes(b'bad')
    if problem == 'limit':
        monkeypatch.setattr(archive, 'MAX_UNPACKED', 5)
    if problem == 'file count':
        monkeypatch.setattr(archive, 'MAX_FILES', 1)
    with pytest.raises(HealthError):
        archive.unpack(data, tmp_path / 'fresh', MAC if problem == 'platform' else WIN,
                       VERSION_TEXT if problem == 'version' else NEW, CancelToken())


@pytest.fixture
def installed(tmp_path, monkeypatch):
    target = package(tmp_path / 'apps' / WIN.folder, VERSION_TEXT)
    monkeypatch.setattr(paths, 'installation', lambda layout: target)
    monkeypatch.setattr(Layout, 'running_folder', lambda self: target)
    paths.programs_dir().mkdir()
    (paths.programs_dir() / 'helper.exe').write_bytes(b'helper')
    paths.history_db().write_bytes(b'history')
    records = {p: p.read_bytes() for p in paths.data_dir().rglob('*') if p.is_file()}
    yield target
    assert all(p.read_bytes() == content for p, content in records.items())


def prepared(target):
    work = target.parent / 'Health Multitool recovery-test'
    package(work / 'new' / WIN.folder, NEW)
    return work


def test_swap_and_keep_backup(installed):
    work = prepared(installed)
    starts = []
    transaction.replace(work, WIN, NEW, probe=lambda *a: None, start=starts.append)
    assert starts == [installed / WIN.executable]
    assert starts[0].read_text() == NEW
    assert (work / WIN.folder / WIN.executable).read_text() == VERSION_TEXT


@pytest.mark.parametrize('failure', ['trial', 'start', 'second rename'])
def test_rollback(installed, failure, monkeypatch):
    work = prepared(installed)

    def fail(*args):
        raise OSError('simulated failure')

    if failure == 'second rename':
        cls = type(work)
        rename = cls.rename
        monkeypatch.setattr(cls, 'rename', lambda self, dest:
                            fail() if self.parent == work / 'new' else rename(self, dest))
    with pytest.raises(OSError):
        transaction.replace(work, WIN, NEW, probe=fail if failure == 'trial' else lambda *a: None, start=fail)
    assert (installed / WIN.executable).read_text() == VERSION_TEXT


def test_interrupted_between_moves(installed, monkeypatch):
    work = prepared(installed)
    cls = type(work)
    rename = cls.rename

    def interrupt(self, dest):
        if self.parent == work / 'new':
            raise KeyboardInterrupt()
        return rename(self, dest)

    monkeypatch.setattr(cls, 'rename', interrupt)
    with pytest.raises(KeyboardInterrupt):
        transaction.replace(work, WIN, NEW, probe=pytest.fail, start=pytest.fail)
    assert not installed.exists()
    backup = work / WIN.folder
    assert (backup / WIN.executable).read_text() == VERSION_TEXT
    backup.rename(installed)  # recovery instructions


def test_never_install_over_an_existing_copy(installed):
    with pytest.raises(HealthError):
        transaction.replace(prepared(installed), WIN, NEW, first_install=True, probe=pytest.fail, start=pytest.fail)
    assert (installed / WIN.executable).read_text() == VERSION_TEXT


def test_reject_user_data_overlap(installed, monkeypatch):
    with monkeypatch.context() as local:
        local.setenv(paths.ENV_OVERRIDE, str(installed / 'data'))
        with pytest.raises(HealthError):
            transaction.replace(prepared(installed), WIN, NEW, probe=pytest.fail, start=pytest.fail)
    assert (installed / WIN.executable).read_text() == VERSION_TEXT


@pytest.mark.parametrize('problem', ['cancel', 'corrupt', 'offline', 'trial'])
def test_failed_staging_leaves_old_app_and_no_partial_files(installed, problem, tmp_path, monkeypatch):
    job = SimpleNamespace(token=CancelToken(), report=lambda *a: None)
    data = packed(tmp_path).read_bytes()
    import hashlib
    release = releases.Release(NEW, 'offline', len(data), hashlib.sha256(data).hexdigest())

    def answer(url):
        if problem == 'offline':
            raise TimeoutError
        if problem == 'cancel':
            job.token.cancel()
        return io.BytesIO(data if problem != 'corrupt' else b'corrupt')

    def trial(*a):
        assert problem == 'trial'
        raise HealthError('app did not open')

    monkeypatch.setattr(releases, '_open', answer)
    monkeypatch.setattr(transaction, 'trial', trial)
    with pytest.raises(Cancelled if problem == 'cancel' else HealthError):
        stage.prepare(job, WIN, release)
    assert list(installed.parent.iterdir()) == [installed]
    assert (installed / WIN.executable).read_text() == VERSION_TEXT


def test_licence_files_exist_and_every_download_carries_them():
    """The licence must travel with the app: the files exist, and both the PyInstaller spec and the build use them."""
    root = Path(__file__).resolve().parent.parent
    assert LICENSE_FILES == ('LICENSE', 'THIRD-PARTY-NOTICES.md')
    for name in LICENSE_FILES:
        assert (root / name).stat().st_size > 1000
    assert 'GNU GENERAL PUBLIC LICENSE' in (root / 'LICENSE').read_text(encoding='utf-8')
    assert 'GPL' in (root / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    assert 'LICENSE_FILES' in (root / 'packaging' / 'Health.spec').read_text(encoding='utf-8')
    assert (root / 'build_app.py').read_text(encoding='utf-8').count('LICENSE_FILES') >= 3     # import, copy, check
