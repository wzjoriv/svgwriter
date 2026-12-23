"""
The system clipboard: copy drawings so other applications paste them, paste what they copied.

Functions
---------
copy
    Put a drawing (or text) on the clipboard in every format that fits.
paste
    The clipboard as a :class:`Clip`: every format on offer, raw, read when first used.
paste_async
    :func:`paste`, awaited: how the browser pastes.
clear
    Empty the clipboard.

Classes
-------
Clip
    What :func:`paste` returns: ``clip.formats``, ``clip[mime]``, ``mime in clip``, ``clip.to(svg.Document)``.
ClipItem
    One entry of ``clip.formats``: MIME type, system name and size.
ClipboardFormat
    A registered format: its names per system, its writer and what it converts to.
ClipboardFormats
    The registry class behind ``svg.registry.clipboard_format``.

Attributes
----------
known
    Every registered clipboard format, read only (``svg.registry.clipboard_format`` adds one).

Notes
-----
Windows needs nothing extra; macOS needs the ``[clipboard]`` extra (pyobjc); Linux uses ``wl-copy`` and
``wl-paste`` (Wayland) or ``xclip`` (X11), whichever the session has. Without a display (a server,
``SVGWRITER_HEADLESS`` set) every call raises :class:`~svgwriter.errors.ClipboardError` at once. In Pyodide the
page's ``navigator.clipboard`` is the clipboard: copying works from a click or key press, and pasting waits on the
page, so ``await paste_async()`` there (``paste()`` works only where Pyodide can wait, with JavaScript Promise
Integration); the browser may ask the user to allow it first.

Examples
--------
>>> import svgwriter as svg
>>> "image/svg+xml" in svg.clipboard.known
True
>>> svg.clipboard.known.get("image/png").becomes()
['Image', 'Document']
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..._internal._registry import Catalog
    from ._api import clear, copy, paste, paste_async
    from ._clip import Clip, ClipItem
    from ._format import ClipboardFormat, ClipboardFormats

    known: Catalog[ClipboardFormat]

__all__ = ["Clip", "ClipItem", "ClipboardFormat", "ClipboardFormats", "clear", "copy", "known", "paste",
           "paste_async"]

_LAZY = {"clear": "_api", "copy": "_api", "paste": "_api", "paste_async": "_api", "Clip": "_clip",
         "ClipItem": "_clip", "ClipboardFormat": "_format", "ClipboardFormats": "_format"}


def __getattr__(name: str) -> Any:
    """Import the clipboard machinery on first use."""
    import importlib

    if name in _LAZY:
        value = getattr(importlib.import_module(f".{_LAZY[name]}", __name__), name)
    elif name == "known":
        from ..._internal._registry import Catalog
        from ._format import CLIPBOARD_FORMATS

        value = Catalog(CLIPBOARD_FORMATS)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(__all__)
