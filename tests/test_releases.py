"""GitHub contract and offline streaming. No test connects to GitHub."""
import hashlib
import io
import json
import urllib.error
from types import SimpleNamespace

import pytest

from core.cancel import CancelToken
from core.errors import Cancelled, HealthError
from core.platform.bundle import MAC, WIN
from core.updates import releases as r, texts


@pytest.fixture
def job():
    return SimpleNamespace(token=CancelToken(), report=lambda *args: None)


NEWER = 'v.99.0.0'                      # a made-up release always newer than this app's own version


def info(tag=NEWER, data=b'zip'):
    def asset(layout):
        name = layout.archive(tag)
        return dict(name=name, browser_download_url=f'https://github.com/{r.REPO}/releases/download/{tag}/{name}',
                    size=len(data), state='uploaded', digest='sha256:' + hashlib.sha256(data).hexdigest())
    return dict(tag_name=tag, draft=False, prerelease=False, assets=[asset(WIN), asset(MAC)])


@pytest.mark.parametrize('layout', [WIN, MAC])
def test_latest_is_numeric_and_platform_specific(layout, monkeypatch, job):
    def respond(url):
        assert url == r.LATEST
        return io.BytesIO(json.dumps(info()).encode())
    monkeypatch.setattr(r, '_open', respond)
    assert r.check(job, layout).url.endswith(layout.archive(NEWER))
    assert r.select(info('v.0.10.0'), layout, 'v.0.9.99').tag == 'v.0.10.0'      # compared as numbers, not text
    assert r.select(info('v.0.10.0'), layout, 'v.0.10.0') is None
    assert r.select(info('v.0.10.0'), layout, 'v.1.0.0') is None


@pytest.mark.parametrize('tag', ['V8.4.2', 'v0.9.0', 'v.0.6', 'v.00.6.1', 'v.0.6.0-beta', 'v.1.0.1\n', None, 4])
def test_bad_versions(tag):
    with pytest.raises(HealthError):
        r.version(tag)


@pytest.mark.parametrize('bad', [dict(name='other.zip'), dict(size=0), dict(size=True),
                                 dict(size=r.MAX_DOWNLOAD + 1), dict(state='open'), dict(digest=None),
                                 dict(digest='sha256:123'), dict(browser_download_url='https://example.org/other')])
def test_rejects_wrong_or_unverifiable_asset(bad):
    release = info()
    release['assets'][0].update(bad)
    with pytest.raises(HealthError):
        r.select(release, WIN)


@pytest.mark.parametrize('change', [dict(draft=True), dict(prerelease=True), dict(assets=None),
                                    dict(assets=info()['assets'] * 2)])
def test_rejects_unpublished_or_ambiguous(change):
    with pytest.raises(HealthError):
        r.select(info() | change, WIN)


@pytest.mark.parametrize('target', ['http://release-assets.githubusercontent.com/a', 'https://example.org/',
                                    'https://release-assets.githubusercontent.com@example.org/file'])
def test_reject_redirect(target):
    with pytest.raises(HealthError):
        r._GitHubRedirects().redirect_request(None, None, 302, '', {}, target)


def test_no_releases(monkeypatch, job, in_language):
    def missing(url):
        raise urllib.error.HTTPError(url, 404, 'missing', {}, None)
    monkeypatch.setattr(r, '_open', missing)
    with pytest.raises(HealthError) as exc:
        r.check(job, WIN)
    assert str(exc.value) == texts.NO_RELEASES


@pytest.mark.parametrize('data', [b'z', b'ziP', b'zip-more'])
def test_tamper_truncation_and_excess(monkeypatch, job, tmp_path, data):
    monkeypatch.setattr(r, '_open', lambda url: io.BytesIO(data))
    with pytest.raises(HealthError) as exc:
        r.download(r.select(info(), WIN), tmp_path / 'part', job)
    assert str(exc.value) == texts.DAMAGED


def test_download_cancel(monkeypatch, job, tmp_path):
    data = b'x' * (r.CHUNK + 5)
    monkeypatch.setattr(r, '_open', lambda url: io.BytesIO(data))
    job.report = lambda progress, message: job.token.cancel() if progress else None
    with pytest.raises(Cancelled):
        r.download(r.select(info(data=data), MAC), tmp_path / 'part', job)
    assert (tmp_path / 'part').stat().st_size == r.CHUNK
