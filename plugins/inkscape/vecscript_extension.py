"""Shared plumbing of the vecscript Inkscape extensions: Inkscape's calling convention only.

Inkscape runs an extension as ``python <script> --param=value ... <drawing.svg>``
and reads the result from standard output. This module finds vecscript
(re-running the script with ``VECSCRIPT_PYTHON`` when Inkscape's own Python
lacks it), parses the arguments and turns vecscript's ``HostError`` into
Inkscape's error dialog. The actions themselves live in ``vecscript.tools.host``,
shared with every other app.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from typing import NoReturn

__all__ = ["PYTHON_VARIABLE", "fail", "missing_requirements", "multiline", "parser", "require_vecscript", "run"]

PYTHON_VARIABLE = "VECSCRIPT_PYTHON"
RELAUNCHED = "VECSCRIPT_RELAUNCHED"
NEWLINE_ESCAPE = "\\n"
DISTRIBUTION = "vecscript"
EXTRA_MARKER = "extra"
INSTALL_HELP = (
    "The vecscript extensions need vecscript, which the Python that Inkscape runs ({python}) does not have.\n"
    "Set the {variable} environment variable to a Python 3.10 or newer that has it "
    "(python -m pip install vecscript) and restart Inkscape, or point Inkscape's python-interpreter "
    "preference at such a Python. README.md in this extension's folder has the steps."
)
DEPENDENCY_HELP = (
    "The Python that Inkscape runs ({python}) has vecscript but not what it needs: {missing}.\n"
    "Run {python} -m pip install --upgrade vecscript, or set the {variable} environment variable to a "
    "Python 3.10 or newer where vecscript works and restart Inkscape. README.md in this extension's folder has "
    "the steps."
)


def fail(message: str) -> NoReturn:
    """Show *message* in Inkscape's error dialog and stop."""
    sys.stderr.write(message.rstrip() + "\n")
    raise SystemExit(1)


def require_vecscript() -> None:
    """Import vecscript, or re-run this script with the Python named by ``VECSCRIPT_PYTHON``.

    The Python running the script needs vecscript and every package it requires; when one is missing, the
    script runs again with ``VECSCRIPT_PYTHON``, or else says what to install.
    """
    try:
        import vecscript  # noqa: F401
    except ImportError:
        missing = None
    else:
        missing = missing_requirements()
        if not missing:
            return
    python = os.environ.get(PYTHON_VARIABLE)
    if python and not os.environ.get(RELAUNCHED):
        completed = subprocess.run([python, *sys.argv], env={**os.environ, RELAUNCHED: "1"}, check=False)
        raise SystemExit(completed.returncode)
    if missing is None:
        fail(INSTALL_HELP.format(python=sys.executable, variable=PYTHON_VARIABLE))
    fail(DEPENDENCY_HELP.format(python=sys.executable, missing=", ".join(missing), variable=PYTHON_VARIABLE))


def missing_requirements() -> list[str]:
    """The packages the installed vecscript requires (extras aside) that this Python does not have.

    Empty when vecscript is not installed as a package (a source checkout on the path): then nothing says
    what it needs.
    """
    from importlib import metadata

    try:
        requirements = metadata.requires(DISTRIBUTION) or []
    except metadata.PackageNotFoundError:
        return []
    missing = []
    for requirement in requirements:
        name, _, marker = requirement.partition(";")
        if not _applies(marker.strip()):
            continue
        project = _project_name(name)
        try:
            metadata.distribution(project)
        except metadata.PackageNotFoundError:
            missing.append(project)
    return missing


def _project_name(requirement: str) -> str:
    """The project name at the start of a requirement such as ``numpy>=1.24`` or ``pkg[extra]``."""
    end = next((index for index, char in enumerate(requirement) if char in "[<>=!~ ("), len(requirement))
    return requirement[:end].strip()


def _applies(marker: str) -> bool:
    """Whether a requirement with environment *marker* applies here; an extra's requirement never does."""
    if not marker:
        return True
    try:
        from packaging.markers import Marker
    except ImportError:
        return EXTRA_MARKER not in marker
    return Marker(marker).evaluate({EXTRA_MARKER: ""})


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
    """Run an extension's *main* with vecscript found, warnings listed and errors shown in Inkscape."""
    require_vecscript()
    from vecscript.errors import HostError
    from vecscript.tools import host

    with host.reported_warnings():
        try:
            main()
        except HostError as error:
            fail(str(error))
