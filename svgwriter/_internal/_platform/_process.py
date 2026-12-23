"""
Running external programs so a hung one can never outlive its timeout: own process group, no inherited
stdin, and the whole tree stopped when time runs out.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
from collections.abc import Sequence
from typing import IO, Any

from ._constants import BROWSER_PLATFORM, KILL_TIMEOUT

__all__ = ["Watchdog", "kill_tree", "open_tree", "run_tree"]


def kill_tree(process: subprocess.Popen[Any]) -> None:
    """Stop *process* and every process it started, then reap it.

    Parameters
    ----------
    process : subprocess.Popen
        A process started by :func:`open_tree` or :func:`run_tree`.

    Examples
    --------
    >>> import sys
    >>> from svgwriter._internal._platform import kill_tree, open_tree
    >>> sleeper = open_tree([sys.executable, "-c", "import time; time.sleep(60)"])
    >>> kill_tree(sleeper)
    >>> sleeper.poll() is not None
    True
    """
    if process.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=KILL_TIMEOUT, check=False)
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
    if process.poll() is None:
        process.kill()
    process.wait()


def open_tree(command: Sequence[str], *, stdin: int | IO[bytes] | None = subprocess.DEVNULL,
              stdout: int | IO[bytes] | None = None, stderr: int | IO[bytes] | None = None) -> subprocess.Popen[bytes]:
    """Start *command* in its own process group, with stdin closed unless asked for.

    Parameters
    ----------
    command : sequence of str
        The program and its arguments.
    stdin, stdout, stderr : int or file, optional
        As for :class:`subprocess.Popen`. `stdin` defaults to ``subprocess.DEVNULL``.

    Returns
    -------
    subprocess.Popen
        The running process; stop it with :func:`kill_tree`.

    Raises
    ------
    OSError
        In Pyodide, which starts no programs.

    Examples
    --------
    >>> import subprocess, sys
    >>> from svgwriter._internal._platform import open_tree
    >>> echo = open_tree([sys.executable, "-c", "print(2)"], stdout=subprocess.PIPE)
    >>> echo.communicate(timeout=30)[0].strip()
    b'2'
    """
    if sys.platform == BROWSER_PLATFORM:
        raise OSError(f"{command[0]} cannot run in the browser: Pyodide starts no programs")
    windows = os.name == "nt"
    return subprocess.Popen(list(command), stdin=stdin, stdout=stdout, stderr=stderr, start_new_session=not windows,
                            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if windows else 0)


def run_tree(command: Sequence[str], *, timeout: float, input: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    """Run *command* to the end and capture its output; past *timeout* stop its whole process tree.

    Parameters
    ----------
    command : sequence of str
        The program and its arguments.
    timeout : float
        Seconds to wait.
    input : bytes, optional
        Data for its stdin. Defaults to None, which gives it no stdin at all.

    Returns
    -------
    subprocess.CompletedProcess
        The exit status with the captured stdout and stderr bytes.

    Raises
    ------
    subprocess.TimeoutExpired
        After stopping the tree, when it ran longer than *timeout*.

    Examples
    --------
    >>> import sys
    >>> from svgwriter._internal._platform import run_tree
    >>> run_tree([sys.executable, "-c", "print(1)"], timeout=30).stdout.strip()
    b'1'
    """
    process = open_tree(command, stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = process.communicate(input, timeout=timeout)
    except BaseException:
        kill_tree(process)
        raise
    return subprocess.CompletedProcess(list(command), process.returncode, out, err)


class Watchdog:
    """Stop a process tree when *seconds* pass after :meth:`feed` without :meth:`stop` or another feed.

    For programs that stream for an unknown time: arm it around each step that waits on the program.

    Parameters
    ----------
    process : subprocess.Popen
        The process to watch.
    seconds : float
        Longest quiet spell allowed.

    Attributes
    ----------
    fired : bool
        Whether the process was stopped for going quiet.

    Examples
    --------
    >>> import sys
    >>> from svgwriter._internal._platform import Watchdog, open_tree
    >>> sleeper = open_tree([sys.executable, "-c", "import time; time.sleep(60)"])
    >>> with Watchdog(sleeper, 0.2) as dog:
    ...     dog.feed()
    ...     _ = sleeper.wait(30)
    >>> dog.fired
    True
    """

    def __init__(self, process: subprocess.Popen[Any], seconds: float) -> None:
        self.process = process
        self.seconds = seconds
        self.fired = False
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def _fire(self) -> None:
        self.fired = True
        kill_tree(self.process)

    def feed(self) -> None:
        """Start, or restart, the clock."""
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self.seconds, self._fire)
            self._timer.daemon = True
            self._timer.start()

    def stop(self) -> None:
        """Stop the clock until the next :meth:`feed`."""
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def __enter__(self) -> Watchdog:
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()
