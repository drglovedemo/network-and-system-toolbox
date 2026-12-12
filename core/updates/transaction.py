"""Swap whole directories on one volume. The previous copy is retained, including on interruption."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from core import VERSION_TEXT, paths
from core.errors import HealthError
from core.platform import bundle
from . import archive, texts


def separate(root, data):
    app, user = root.resolve(), data.resolve()
    if (not root.is_absolute() or bundle.linked(root)
            or user.is_relative_to(app) or app.is_relative_to(user)):
        raise HealthError(texts.UNSAFE)


def trial(root, layout, tag):
    """Check the executable itself, with data isolated even when an existing override is in use."""
    with tempfile.TemporaryDirectory(prefix='hm-trial-') as temp:
        process = bundle.launch(root / layout.executable, '--package-check', tag,
                                HEALTH_MULTITOOL_DATA=temp, QT_QPA_PLATFORM='offscreen')
        try:
            code = process.wait(timeout=75)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.wait()
            raise HealthError(texts.TRIAL_FAILED) from exc
        if code != 0 or not (Path(temp) / 'passed').is_file():
            detail = Path(temp) / 'failure.txt'
            if detail.is_file() and not paths.packaged():
                raise RuntimeError(detail.read_text(encoding='utf-8'))
            raise HealthError(f'{texts.TRIAL_FAILED} ({code})')


def replace(work, layout, tag, *, first_install=False, probe=trial, start=bundle.launch):
    """Called only after the parent exits. The fixed work tree doubles as a recovery journal."""
    target = paths.installation(layout)
    staged = work / 'new' / layout.folder
    previous = work / layout.folder
    if (work.parent != target.parent or not work.name.startswith('Health Multitool recovery-')
            or previous.exists() or previous.is_symlink()):
        raise HealthError(texts.UNSAFE)
    for folder in (target, work, work / 'new', staged):
        separate(folder, paths.data_dir())
    archive.validate(staged, layout, tag)
    if first_install:
        if os.path.lexists(target):
            raise HealthError(texts.UNSAFE)
    else:
        archive.validate(target, layout, VERSION_TEXT)
        target.rename(previous)
    moved = False
    try:
        staged.rename(target)
        moved = True
        probe(target, layout, tag)
        start(target / layout.executable)
    except Exception:
        if moved:
            target.rename(work / ('failed-' + layout.folder))
        if not first_install and not os.path.lexists(target):
            previous.rename(target)
        raise
