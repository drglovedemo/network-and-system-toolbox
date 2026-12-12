"""Starting other programs, the same way on Windows and Mac: never through a shell, never with a console window, and
a program that is too slow or cancelled is stopped together with everything it started. No Qt.
"""
from __future__ import annotations

import os
import signal
import subprocess
import threading
from dataclasses import dataclass

from .. import texts
from ..errors import ProgramProblem

IS_WINDOWS = os.name == 'nt'
_EXTRA = {'creationflags': subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {'start_new_session': True}


@dataclass(frozen=True)
class Result:
    code: int
    out: str
    err: str


def _name(args) -> str:
    return os.path.basename(str(args[0]))


def kill_tree(process: subprocess.Popen):
    """Stop a program and every program it started."""
    if process.poll() is not None:
        return
    try:
        if IS_WINDOWS:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(process.pid)], capture_output=True, **_EXTRA)
        else:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except OSError:
        pass
    if process.poll() is None:
        process.kill()


def run(args, timeout: float = 10.0) -> Result:
    """Run a program to the end and return what it printed. Raises ProgramProblem if it can't start or is too slow."""
    args = [str(a) for a in args]
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, encoding='utf-8', errors='replace', **_EXTRA)
    except OSError as error:
        raise ProgramProblem(texts.CANNOT_START.format(program=_name(args), reason=error.strerror or error)) from error
    try:
        out, err = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        process.communicate()
        raise ProgramProblem(texts.TOO_SLOW.format(program=_name(args), seconds=f'{timeout:g}')) from None
    return Result(process.returncode, out, err)


def stream(args, *, on_stdout=None, on_stderr=None, cancel=None, cwd=None) -> int:
    """Run a program, calling on_stdout / on_stderr with each line as it comes. Returns the exit code; raises
    Cancelled when ``cancel`` (a core.cancel.CancelToken) is pressed."""
    args = [str(a) for a in args]
    if cancel:
        cancel.check()
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   cwd=cwd, text=True, encoding='utf-8', errors='replace', bufsize=1, **_EXTRA)
    except OSError as error:
        raise ProgramProblem(texts.CANNOT_START.format(program=_name(args), reason=error.strerror or error)) from error

    def stop():
        # Cancel is pressed on the window's thread, and stopping a program tree (taskkill) takes about 0.15 s:
        # do it on a thread of its own so the window never waits for it.
        threading.Thread(target=kill_tree, args=(process,), name='stop program', daemon=True).start()

    if cancel:
        cancel.attach(stop)

    def pump(pipe, callback):
        for line in pipe:
            if callback:
                callback(line.rstrip('\r\n'))

    reader = threading.Thread(target=pump, args=(process.stderr, on_stderr), daemon=True)
    reader.start()
    try:
        pump(process.stdout, on_stdout)
        process.wait()
    finally:
        if process.poll() is None:
            kill_tree(process)
            process.wait()
        reader.join(timeout=5)
        process.stdout.close()
        process.stderr.close()
        if cancel:
            cancel.detach(stop)
    if cancel:
        cancel.check()
    return process.returncode
