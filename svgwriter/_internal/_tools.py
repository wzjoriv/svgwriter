"""
External command-line tools: finding them, running them and reading the SVG they write.
"""

from __future__ import annotations

import math
import os
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

from ._constants import TIMEOUT_SECONDS, TIMEOUT_VARIABLE
from ._errors import DiagramToolError
from ._platform import capability_of, find_executable, missing, run_tree

if TYPE_CHECKING:
    from ..document import Document

__all__ = ["find_tool", "run_tool", "svg_document", "tool_timeout"]


def find_tool(name: str) -> str:
    """The executable for *name*, from ``SVGWRITER_<NAME>`` or ``PATH``."""
    found = find_executable(name)
    if not found:
        raise missing(capability_of(name), f"running `{name}`", DiagramToolError)
    return found


def run_tool(command: list[str], data: bytes | None = None, *, timeout: float | None = None) -> bytes:
    """Run a tool, returning its standard output or raising with its error text.

    Parameters
    ----------
    command : list of str
        The program and its arguments.
    data : bytes, optional
        Its standard input. Defaults to None (no input).
    timeout : float, optional
        Seconds it may run. Defaults to None, which takes :func:`tool_timeout`.

    Returns
    -------
    bytes
        What it wrote to standard output.

    Raises
    ------
    DiagramToolError
        If it cannot start, fails, or runs past the timeout (the message says how to allow more time).

    Examples
    --------
    >>> import sys
    >>> from svgwriter._internal._tools import run_tool
    >>> run_tool([sys.executable, "-c", "print(1)"]).strip()
    b'1'
    """
    name = Path(command[0]).name
    seconds = tool_timeout(timeout)
    try:
        done = run_tree(command, timeout=seconds, input=data)
    except subprocess.TimeoutExpired as error:
        raise DiagramToolError(f"{name} did not finish in {seconds:g} s and was stopped; pass timeout= with more "
                               f"seconds, or set {TIMEOUT_VARIABLE} for every call") from error
    except OSError as error:
        raise DiagramToolError(f"{name} failed: {error}") from error
    if done.returncode != 0:
        message = done.stderr.decode("utf-8", "replace").strip() or f"exit status {done.returncode}"
        raise DiagramToolError(f"{name}: {message}")
    return done.stdout


def tool_timeout(timeout: float | None = None) -> float:
    """The seconds an external tool may run: *timeout*, else ``SVGWRITER_TOOL_TIMEOUT``, else 60.

    Parameters
    ----------
    timeout : float, optional
        Seconds given for one call. Defaults to None.

    Returns
    -------
    float
        A positive number of seconds.

    Raises
    ------
    ValueError
        If *timeout* or the environment variable is not a positive number.

    Examples
    --------
    >>> from unittest import mock
    >>> from svgwriter._internal._tools import tool_timeout
    >>> tool_timeout(), tool_timeout(5)
    (60.0, 5.0)
    >>> with mock.patch.dict("os.environ", {"SVGWRITER_TOOL_TIMEOUT": "180"}):
    ...     tool_timeout()
    180.0
    """
    if timeout is not None:
        return _seconds(timeout, "timeout")
    raw = os.environ.get(TIMEOUT_VARIABLE, "").strip()
    return _seconds(raw, TIMEOUT_VARIABLE) if raw else float(TIMEOUT_SECONDS)


def svg_document(svg_text: bytes) -> Document:
    from ..document import Document

    return Document.from_string(svg_text.decode("utf-8"))


def _seconds(value: object, source: str) -> float:
    """*value* as a positive number of seconds, or a ValueError naming where it came from."""
    try:
        seconds = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        seconds = math.nan
    if not seconds > 0:
        raise ValueError(f"{source} takes a positive number of seconds, got {value!r}")
    return seconds
