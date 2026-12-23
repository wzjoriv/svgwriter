"""
How to install a missing capability on a given system.
"""

from __future__ import annotations

import os

from ._constants import (
    BROWSER_UNAVAILABLE,
    COMMANDS,
    PYODIDE,
    PYODIDE_UNAVAILABLE,
    PYTHON_CAPABILITIES,
    SUDO,
    SYSTEM_FONTS,
    TOOL_CAPABILITIES,
)
from ._system import System, system

__all__ = ["install_hint", "layouts_hint", "system_packages_hint"]


def install_hint(name: str, on: System | None = None) -> str:
    """The command (or page) that installs capability *name* on *on*.

    Parameters
    ----------
    name : str
        A capability name (``"ffmpeg"``, ``"latex"``, ``"harfbuzz"``, ...).
    on : System, optional
        The target system. Defaults to the running one.

    Returns
    -------
    str
        A shell command for this OS and package manager, ``pip install ...`` for Python libraries,
        or the download page when no package is known. In Pyodide, programs and the libraries without a
        Pyodide wheel (skia) say they are not available.

    Raises
    ------
    KeyError
        If *name* is not a known capability.

    Examples
    --------
    >>> from svgwriter._internal._platform import System, install_hint
    >>> install_hint("graphviz", System("linux", "arch", "Arch Linux", "pacman", None))
    'sudo pacman -S graphviz'
    >>> install_hint("fonttools", System("windows", None, "Windows 11", "winget", None))
    "pip install 'pysvgwriter[fonts]'"
    """
    on = on or system()
    if on.os == PYODIDE and name in PYODIDE_UNAVAILABLE:
        return f"{BROWSER_UNAVAILABLE}; drawing goes through CanvasKit there, fetched on first use"
    if name in PYTHON_CAPABILITIES:
        return f"pip install {PYTHON_CAPABILITIES[name]['pip']}"
    spec = TOOL_CAPABILITIES[name]
    if on.os == PYODIDE:
        return f"{BROWSER_UNAVAILABLE} ({spec['url']})"
    package = spec["packages"].get(on.manager or "")
    if package is None:
        return f"see {spec['url']}" + (f", then {spec['then']}" if "then" in spec else "")
    command = _command(on, package)
    if "then" in spec and on.manager not in spec.get("complete", ()):
        command = f"{command}, then {spec['then']}"
    note = spec.get("notes", {}).get(on.manager)
    return f"{command} ({note})" if note else command


def _command(on: System, packages: str) -> str:
    """The install command; the running machine's own root user needs no ``sudo`` (containers often lack it)."""
    command = COMMANDS[on.manager or ""].format(packages)
    return command.removeprefix(SUDO) if on is system() and _is_root() else command


def _is_root() -> bool:
    geteuid = getattr(os, "geteuid", None)
    return geteuid is not None and geteuid() == 0


def layouts_hint(on: System | None = None) -> str:
    """How to add Graphviz's layout engines (``neato``, ``fdp``, ``circo``, ...) when only ``dot`` is there.

    Parameters
    ----------
    on : System, optional
        The target system. Defaults to the running one.

    Returns
    -------
    str
        The package to install where a distribution ships the engines apart from Graphviz, then the
        command that registers Graphviz's plugins.

    Examples
    --------
    >>> from svgwriter._internal._platform import System, layouts_hint
    >>> layouts_hint(System("linux", "ubuntu", "Ubuntu 26.04", "apt", None))
    'install them with: sudo apt install libgvplugin-neato-layout8, then run `sudo dot -c`'
    >>> layouts_hint(System("windows", None, "Windows 11", "winget", None))
    'reinstall Graphviz with all its plugins, then run `dot -c` as administrator'
    """
    on = on or system()
    spec = TOOL_CAPABILITIES["graphviz"]
    package = spec["layouts"].get(on.manager or "")
    if package is None:
        return f"reinstall Graphviz with all its plugins, then run `{spec['register']}` as administrator"
    register = spec["register"] if on is system() and _is_root() else f"{SUDO}{spec['register']}"
    return f"install them with: {_command(on, package)}, then run `{register}`"


def system_packages_hint(on: System | None = None) -> str | None:
    """The command that installs skia's system libraries and baseline fonts on a Linux distribution.

    Parameters
    ----------
    on : System, optional
        The target system. Defaults to the running one.

    Returns
    -------
    str or None
        The command, or None outside Linux or for an unknown package manager.

    Examples
    --------
    >>> from svgwriter._internal._platform import System, system_packages_hint
    >>> system_packages_hint(System("linux", "debian", "Debian", "apt", None)).split()[:3]
    ['sudo', 'apt', 'install']
    """
    on = on or system()
    packages = SYSTEM_FONTS.get(on.manager or "")
    return _command(on, packages) if packages else None
