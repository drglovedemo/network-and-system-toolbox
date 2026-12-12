"""Prepare in a fresh private folder beside the destination. Never write over the running app."""
from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path

from core import VERSION_TEXT, language, paths
from core.errors import HealthError
from core.platform import bundle
from . import archive, releases, texts, transaction


def prepare(job, layout, release):
    target = paths.installation(layout)
    current = layout.running_folder()
    for folder in (target, current):
        transaction.separate(folder, paths.data_dir())
    archive.validate(current, layout, VERSION_TEXT)
    tag = release.tag if release else VERSION_TEXT
    if release:
        if current != target or releases.version(tag) <= releases.version(VERSION_TEXT):
            raise HealthError(texts.UNSAFE)
    elif (layout != bundle.WIN or os.path.lexists(target) or target.resolve().is_relative_to(current.resolve())
          or current.resolve().is_relative_to(target.resolve()) or bundle.linked(current / layout.resources)):
        raise HealthError(texts.UNSAFE)
    job.report(None, texts.STAGING)
    target.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='Health Multitool recovery-', dir=target.parent))
    try:
        new = work / 'new'
        new.mkdir()
        if release:
            with tempfile.TemporaryDirectory(prefix='hm-download-') as temp:
                download = Path(temp) / 'release.zip'
                releases.download(release, download, job)
                job.report(85, texts.UNPACKING)
                staged = archive.unpack(download, new, layout, tag, job.token)
        else:
            # Windows portable folder. Copy just the packaged runtime and executable.
            staged = new / layout.folder
            staged.mkdir()

            def copy_file(src, dst):
                job.token.check()
                return shutil.copy2(src, dst)

            copy_file(current / layout.executable, staged / layout.executable)
            shutil.copytree(current / layout.resources, staged / layout.resources,
                            symlinks=True, copy_function=copy_file)
        job.token.check()
        job.report(92, texts.TRYING)
        transaction.trial(staged, layout, tag)
        job.token.check()
        helper = work / layout.helper
        shutil.copyfile(current / layout.resources / 'updater.bin', helper)
        helper.chmod(0o755)
        return work
    except Exception:
        shutil.rmtree(work)  # only this invocation's uncommitted temporary files
        raise


def handoff(job, layout, release):
    """The helper needs an explicit go signal. A failed start or cancellation cannot install later."""
    work = prepare(job, layout, release)
    tag = release.tag if release else VERSION_TEXT
    process = bundle.launch(work / layout.helper, os.getpid(), tag, language.current())
    until = time.monotonic() + 35
    while not (work / 'ready').exists():
        job.token.check()
        if process.poll() is not None or time.monotonic() >= until:
            raise HealthError(texts.TRIAL_FAILED)
        time.sleep(0.1)
    job.token.check()
    return work


def confirm(work):
    (work / 'go').touch(exist_ok=False)
    return True
