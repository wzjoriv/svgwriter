"""Shared plumbing of the svgwriter Inkscape extensions: Inkscape's calling convention only.

Inkscape runs an extension as ``python <script> --param=value ... <drawing.svg>``
and reads the result from standard output. This module finds svgwriter
(re-running the script with ``SVGWRITER_PYTHON`` when Inkscape's own Python
lacks it), parses the arguments and turns svgwriter's ``HostError`` into
Inkscape's error dialog. The actions themselves live in ``svgwriter.tools.host``,
shared with every other app.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from typing import NoReturn

__all__ = ["PYTHON_VARIABLE", "fail", "multiline", "parser", "require_svgwriter", "run"]

PYTHON_VARIABLE = "SVGWRITER_PYTHON"
RELAUNCHED = "SVGWRITER_RELAUNCHED"
NEWLINE_ESCAPE = "\\n"
INSTALL_HELP = (
    "svgwriter is not installed for the Python that Inkscape runs ({python}).\n"
    "Install it there (python -m pip install pysvgwriter), point Inkscape's python-interpreter "
    "preference at a Python that has it, or set the {variable} environment variable to such a "
    "Python. See plugins/inkscape/README.md."
)


def fail(message: str) -> NoReturn:
    """Show *message* in Inkscape's error dialog and stop."""
    sys.stderr.write(message.rstrip() + "\n")
    raise SystemExit(1)


def require_svgwriter() -> None:
    """Import svgwriter, or re-run this script with the Python named by ``SVGWRITER_PYTHON``."""
    try:
        import svgwriter  # noqa: F401
    except ImportError:
        python = os.environ.get(PYTHON_VARIABLE)
        if python and not os.environ.get(RELAUNCHED):
            completed = subprocess.run([python, *sys.argv], env={**os.environ, RELAUNCHED: "1"}, check=False)
            raise SystemExit(completed.returncode) from None
        fail(INSTALL_HELP.format(python=sys.executable, variable=PYTHON_VARIABLE))


def parser(description: str) -> argparse.ArgumentParser:
    """An argument parser for Inkscape's calling convention.

    Unknown options are ignored, so Inkscape's own (``--tab``, notebook pages) do
    not break older scripts.
    """
    arguments = argparse.ArgumentParser(description=description)
    arguments.add_argument("input_file", nargs="?", help="the drawing; standard input when missing")
    arguments.add_argument("--id", action="append", default=[], dest="ids", help="ids of the selected objects")
    return arguments


def multiline(text: str) -> str:
    """Undo Inkscape's escaping of newlines in multiline text boxes."""
    return text.replace(NEWLINE_ESCAPE, "\n")


def run(main: Callable[[], None]) -> None:
    """Run an extension's *main* with svgwriter found, warnings listed and errors shown in Inkscape."""
    require_svgwriter()
    from svgwriter.errors import HostError
    from svgwriter.tools import host

    with host.reported_warnings():
        try:
            main()
        except HostError as error:
            fail(str(error))
