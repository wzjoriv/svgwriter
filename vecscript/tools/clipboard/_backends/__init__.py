"""
The system clipboard of the running platform, picked once per call; tests swap in a fake with :func:`using`.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from typing import TypeVar

from ...._internal._errors import ClipboardError
from ...._internal._platform import has_display, system
from ._base import Backend
from ._memory import MemoryBackend

__all__ = ["Backend", "MemoryBackend", "current", "using"]

_B = TypeVar("_B", bound=Backend)
_override: list[Backend] = []


def current() -> Backend:
    """The backend for this machine, or the one :func:`using` installed.

    Raises
    ------
    ClipboardError
        Without a display (``VECSCRIPT_HEADLESS`` set, a server) or a way to reach the clipboard (in Pyodide, a
        page without ``navigator.clipboard``, such as a Web Worker).
    """
    if _override:
        return _override[-1]
    found = system().os
    if found == "pyodide":
        from ._browser import BrowserBackend

        return BrowserBackend()
    if not has_display():
        raise ClipboardError("no clipboard here: there is no display (VECSCRIPT_HEADLESS is set, or no "
                             "desktop session is running)")
    if found == "windows":
        from ._windows import WindowsBackend

        return WindowsBackend()
    if found == "macos":
        from ._macos import MacBackend

        return MacBackend()
    if found == "linux":
        from ._linux import LinuxBackend

        return LinuxBackend()
    raise ClipboardError(f"no clipboard support on {found}")


@contextlib.contextmanager
def using(backend: _B) -> Iterator[_B]:
    """Use *backend* instead of the system clipboard inside the block (for tests and other hosts)."""
    _override.append(backend)
    try:
        yield backend
    finally:
        _override.remove(backend)
