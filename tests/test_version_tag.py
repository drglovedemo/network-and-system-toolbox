"""The owner's rule: every code change gets its own version. This test fails when code was committed after the last
``v.X.Y.Z`` tag while ``core/__init__.py`` still says that tag's version. Doc-only changes (Markdown, docs/, LICENSE)
need no bump. It skips cleanly where there is no git or no tag to compare with: the packaged app, a download without
history, or a shallow clone (CI fetches the whole history for this)."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from core import VERSION_TEXT, __version__, paths

DOC_ONLY = ('.md',)                                  # file endings that never need a bump
DOC_FOLDERS = ('docs/',)
DOC_FILES = ('LICENSE', '.gitignore', '.gitattributes')


def _git(*args: str) -> str | None:
    """Run git in the project folder; its output, or None when git is missing or says no. No console window."""
    program = shutil.which('git')
    if program is None:
        return None
    extra = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    try:
        done = subprocess.run([program, *args], cwd=paths.code_dir(), capture_output=True, text=True, timeout=20,
                              stdin=subprocess.DEVNULL, **extra)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def _last_tag() -> str:
    if paths.packaged():
        pytest.skip('the packaged app has no git history')
    top = _git('rev-parse', '--show-toplevel')
    if top is None or Path(top).resolve() != paths.code_dir().resolve():
        pytest.skip('no git history for the project folder')
    if _git('rev-parse', '--is-shallow-repository') == 'true':
        pytest.skip('a shallow clone: the tags and history are not all here')
    tag = _git('describe', '--tags', '--abbrev=0', '--match', 'v.*', 'HEAD')
    if not tag:
        pytest.skip('no v.X.Y.Z tag to compare with')
    return tag


def _numbers(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.removeprefix('v.').split('.'))


def is_code(path: str) -> bool:
    return not (path.endswith(DOC_ONLY) or path.startswith(DOC_FOLDERS) or path in DOC_FILES)


def test_doc_files_need_no_bump_and_code_files_do():
    assert not is_code('README.md') and not is_code('docs/FLOWS.md') and not is_code('LICENSE')
    assert is_code('core/__init__.py') and is_code('features/storage/logic.py') and is_code('.github/workflows/tests.yml')


def test_code_changed_since_the_last_tag_has_a_new_version():
    tag = _last_tag()
    assert _numbers(VERSION_TEXT) >= _numbers(tag), f'The version {VERSION_TEXT} is older than the last tag {tag}.'
    if tag != VERSION_TEXT:
        return                                       # already bumped for the next release
    changed = _git('diff', '--name-only', f'{tag}..HEAD')
    assert changed is not None, f'git could not compare with {tag}'
    code = [name for name in changed.splitlines() if name and is_code(name)]
    assert not code, (f'Code changed since {tag} but the version is still {__version__}: bump it '
                      f'(release skill). Changed: {", ".join(code[:5])}')
