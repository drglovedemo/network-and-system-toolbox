"""Only stable releases in this repository, verified against GitHub's asset metadata."""
from __future__ import annotations

import hashlib
import http.client
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlsplit

from core import VERSION_TEXT
from core.errors import HealthError
from core.install import CHUNK, TIMEOUT, USER_AGENT
from . import texts

REPO = 'drglovedemo/network-and-system-toolbox'
LATEST = f'https://api.github.com/repos/{REPO}/releases/latest'
MAX_DOWNLOAD = 500 * 1024**2


@dataclass(frozen=True)
class Release:
    tag: str
    url: str
    size: int
    sha256: str


def version(tag):
    if not isinstance(tag, str) or not re.fullmatch(r'v\.(?:0|[1-9]\d{0,8})(?:\.(?:0|[1-9]\d{0,8})){2}', tag, re.ASCII):
        raise HealthError(texts.BAD_RELEASE)
    return tuple(map(int, tag[2:].split('.')))


def select(info, layout, current=VERSION_TEXT):
    if not isinstance(info, dict) or info.get('draft') is not False or info.get('prerelease') is not False:
        raise HealthError(texts.BAD_RELEASE)
    tag = info.get('tag_name')
    if version(tag) <= version(current):
        return None
    name = layout.archive(tag)
    url = f'https://github.com/{REPO}/releases/download/{tag}/{name}'
    assets = info.get('assets')
    if not isinstance(assets, list):
        raise HealthError(texts.BAD_RELEASE)
    matches = [a for a in assets if isinstance(a, dict) and a.get('name') == name]
    if len(matches) != 1:
        raise HealthError(texts.NO_PACKAGE)
    asset = matches[0]
    size, digest = asset.get('size'), asset.get('digest')
    if (asset.get('state') != 'uploaded' or asset.get('browser_download_url') != url
            or type(size) is not int or not 0 < size <= MAX_DOWNLOAD
            or not isinstance(digest, str) or not re.fullmatch('sha256:[a-f0-9]{64}', digest)):
        raise HealthError(texts.BAD_RELEASE)
    return Release(tag, url, size, digest[7:])


class _GitHubRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        if parsed.scheme != 'https' or parsed.netloc not in ('release-assets.githubusercontent.com',
                                                              'objects.githubusercontent.com'):
            raise HealthError(texts.BAD_RELEASE)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url):
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    return urllib.request.build_opener(_GitHubRedirects()).open(request, timeout=TIMEOUT)


def check(job, layout):
    job.report(None, texts.CHECKING)
    try:
        with _open(LATEST) as response:
            data = response.read(1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise HealthError(texts.NO_RELEASES) from exc
        raise HealthError(texts.NETWORK) from exc
    except (OSError, http.client.HTTPException) as exc:
        raise HealthError(texts.NETWORK) from exc
    job.token.check()
    try:
        if len(data) > 1024 * 1024:
            raise ValueError
        return select(json.loads(data), layout)
    except (ValueError, RecursionError) as exc:
        raise HealthError(texts.BAD_RELEASE) from exc


def download(release, path, job):
    job.report(0, texts.DOWNLOADING)
    digest = hashlib.sha256()
    received = 0
    try:
        with path.open('xb') as out, _open(release.url) as response:
            while True:
                job.token.check()
                block = response.read(CHUNK)
                if not block:
                    break
                received += len(block)
                if received > release.size:
                    raise HealthError(texts.DAMAGED)
                digest.update(block)
                out.write(block)
                job.report(80 * received / release.size, texts.DOWNLOADING)
    except (urllib.error.URLError, ConnectionError, TimeoutError, http.client.HTTPException) as exc:
        raise HealthError(texts.NETWORK) from exc
    job.token.check()
    if received != release.size or digest.hexdigest() != release.sha256:
        raise HealthError(texts.DAMAGED)
