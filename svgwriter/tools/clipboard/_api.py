"""
Copy to, paste from and clear the system clipboard.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, Any

from ..._internal._errors import ClipboardError
from . import _backends
from ._clip import Clip
from ._format import CLIPBOARD_FORMATS, ClipboardFormat

if TYPE_CHECKING:
    from ...types import Copyable

__all__ = ["clear", "copy", "paste", "paste_async"]


def _source(item: Any) -> Any:
    """A document for drawable things, the text itself for a ``str``."""
    from ...document import Document
    from ...model.elements import Element
    from ...model.elements.structure import Group

    if isinstance(item, (str, Document)):
        return item
    if isinstance(item, (list, tuple)):
        group = Group()
        for part in item:
            group.add(part.copy() if isinstance(part, Element) else Document.from_object(part).root)
        return Document.from_object(group)
    return Document.from_object(item)


def copy(obj: Copyable, formats: Sequence[str] | None = None) -> list[str]:
    """Put *obj* on the system clipboard, in every format that fits so each application pastes its favorite.

    A drawing goes on as SVG, Office drawing data (editable shapes in PowerPoint and Word, on Windows),
    PDF (macOS), PNG, HTML (an image) and text (the SVG markup); a ``str`` as text. The Linux clipboard
    programs hold one format per copy, so there the richest one goes on. In the browser (Pyodide on a page) the
    page's clipboard takes the types it supports, PNG, HTML and text everywhere; call it from a click or key
    press, as browsers allow copying only then.

    Each format is written by the :class:`~svgwriter.formats.Format` with its MIME type (``doc.export``),
    or by its clipboard entry's own writer (HTML, text, Office data). Some go on only when named:
    ``formats=["application/vnd.excalidraw.clipboard+json"]`` copies elements Excalidraw pastes as its own
    shapes, ``formats=["application/vnd.jgraph.mxfile"]`` cells draw.io pastes as its own; both travel as plain
    text, and those apps take a picture first when one is there, so copy them alone. Any Format with a MIME
    type can be named (``"application/geo+json"``); it travels under that type.

    Parameters
    ----------
    obj : Document, Element, Image, str or list
        What to copy: a document, an element (an image included), anything
        :meth:`Document.from_object <svgwriter.Document.from_object>` reads, a list of those (copied
        together as one group), or text.
    formats : sequence of str, optional
        The MIME types to write (``["image/png"]``), in any order; ``svg.clipboard.known`` lists the entries,
        and any Format with a MIME type fits too. Defaults to None: every entry copied by default on this
        system, one per system name, highest rank first.

    Returns
    -------
    list of str
        The MIME types written, richest first.

    Raises
    ------
    ClipboardError
        If there is no clipboard (no display, ``SVGWRITER_HEADLESS`` set, no clipboard program), a named format
        does not fit *obj*, none does, or two named formats travel under the same system name.
    UnknownNameError
        If a name in *formats* is neither a clipboard entry nor the MIME type of a format.

    See Also
    --------
    paste : Read the clipboard back.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools.clipboard._backends import MemoryBackend, using
    >>> with using(MemoryBackend()):
    ...     svg.clipboard.copy(svg.rect(0, 0, 20, 10), formats=["text/plain", "image/svg+xml"])
    ['image/svg+xml', 'text/plain']
    >>> with using(MemoryBackend()):
    ...     svg.clipboard.copy(svg.rect(0, 0, 20, 10), formats=["application/vnd.excalidraw.clipboard+json"])
    ...     svg.clipboard.paste()["text/plain"][:32]
    ['application/vnd.excalidraw.clipboard+json']
    b'{"type": "excalidraw/clipboard",'
    """
    backend = _backends.current()
    platform = backend.platform
    chosen = None if formats is None else [CLIPBOARD_FORMATS.entry(mime) for mime in formats]
    entries = [entry for entry in CLIPBOARD_FORMATS.ranked() if entry.offered_on(platform) and _takes(entry, backend)]
    if chosen is not None:
        missing = [entry.mime for entry in chosen if not (entry.writable(platform) and _takes(entry, backend))]
        if missing:
            raise ClipboardError(f"{', '.join(missing)} can't be written on {platform}")
        entries = sorted(chosen, key=lambda entry: -entry.rank)
        _check_slots(entries, platform)
    source = _source(obj)
    items: list[tuple[str, bytes]] = []
    written: list[str] = []
    taken: set[str] = set()
    for entry in entries:
        names = entry.names(platform)
        if taken.intersection(names):
            continue
        data = _written(entry, source, strict=chosen is not None)
        if data is None:
            continue
        written.append(entry.mime)
        taken.update(names)
        items += [(name, data) for name in names]
        if backend.single:
            break
    if not items:
        raise ClipboardError(f"no clipboard format fits {type(obj).__name__}")
    backend.write(items)
    return written


def _takes(entry: ClipboardFormat, backend: _backends.Backend) -> bool:
    """Whether *backend* takes one of the names *entry* travels under."""
    return any(backend.accepts(name) for name in entry.names(backend.platform))


def _check_slots(entries: list[ClipboardFormat], platform: str) -> None:
    """Raise when two formats asked for would land under one system name, the second replacing the first."""
    taken: dict[str, str] = {}
    for entry in entries:
        for name in entry.names(platform):
            if name in taken and taken[name] != entry.mime:
                raise ClipboardError(f"{taken[name]} and {entry.mime} both travel as {name!r} on {platform}; "
                                     f"copy one of them")
            taken[name] = entry.mime


def _written(entry: ClipboardFormat, source: Any, *, strict: bool) -> bytes | None:
    """The bytes *entry* writes for *source*; a format that can't (a missing extra) is skipped unless named."""
    try:
        data = _encoded(entry, source)
    except ImportError:
        if strict:
            raise
        return None
    if data is None and strict:
        raise ClipboardError(f"{entry.mime} does not fit {type(source).__name__}")
    return data


def _encoded(entry: ClipboardFormat, source: Any) -> bytes | None:
    """*source* as *entry* holds it: its own writer's bytes, or its Format's export in the entry's envelope."""
    from ...document import Document

    if entry.write is not None:
        return entry.write(source)
    target = entry.target
    if target is None or not isinstance(source, Document):
        return None
    out = source.export(target.name, **entry.options)
    data = out.encode("utf-8") if isinstance(out, str) else bytes(out)  # type: ignore[arg-type]
    return entry.wrap(data) if entry.wrap is not None else data


def paste() -> Clip:
    """The clipboard now: every format on offer, raw, read when first used.

    In the browser the page hands the clipboard out only asynchronously, so there this works only where Pyodide can
    wait on the page (code run with ``pyodide.runPythonAsync`` in a browser with JavaScript Promise Integration);
    elsewhere use :func:`paste_async`.

    Returns
    -------
    Clip
        The formats (empty when the clipboard is); ``clip[mime]`` reads one and ``clip.to(svg.Document)``
        converts the richest that can.

    Raises
    ------
    ClipboardError
        If there is no clipboard (no display, ``SVGWRITER_HEADLESS`` set, no clipboard program), the browser
        refuses, or this is a browser where synchronous Python cannot wait (the message names :func:`paste_async`).

    See Also
    --------
    copy : Put a drawing on the clipboard.
    paste_async : The same, awaited, for the browser.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools.clipboard._backends import MemoryBackend, using
    >>> with using(MemoryBackend()):
    ...     _ = svg.clipboard.copy("hello")
    ...     svg.clipboard.paste().to(str)
    'hello'
    """
    return _clip(_backends.current())


async def paste_async() -> Clip:
    """:func:`paste`, awaited: the way to paste in the browser, where the page answers asynchronously.

    In the browser it awaits ``navigator.clipboard.read()`` and reads every format on offer before returning,
    so the :class:`Clip` it gives reads and converts without waiting again. The browser may ask the user to allow
    pasting first (Chromium shows a permission prompt, Firefox and Safari a "Paste" button); the call waits for
    the answer. On Windows, macOS and Linux it returns what :func:`paste` does.

    Returns
    -------
    Clip
        The formats (empty when the clipboard is), as :func:`paste` returns them.

    Raises
    ------
    ClipboardError
        If there is no clipboard (no display, a Web Worker, a page not served over HTTPS), or the user or the
        browser refuses pasting.

    See Also
    --------
    paste : The synchronous version.
    copy : Put a drawing on the clipboard.

    Examples
    --------
    >>> import asyncio
    >>> import svgwriter as svg
    >>> from svgwriter.tools.clipboard._backends import MemoryBackend, using
    >>> with using(MemoryBackend()):
    ...     _ = svg.clipboard.copy("hello")
    ...     clip = asyncio.run(svg.clipboard.paste_async())
    ...     clip.to(str)
    'hello'

    In a Pyodide page, from a click handler or any coroutine:

    >>> async def on_paste():
    ...     clip = await svg.clipboard.paste_async()
    ...     return clip.to(svg.Document)
    """
    backend = _backends.current()
    await backend.read_ahead()
    return _clip(backend)


def _unique(names: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(names))


def clear() -> None:
    """Empty the system clipboard.

    Raises
    ------
    ClipboardError
        If there is no clipboard (no display, ``SVGWRITER_HEADLESS`` set, no clipboard program).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools.clipboard._backends import MemoryBackend, using
    >>> with using(MemoryBackend()):
    ...     _ = svg.clipboard.copy("hello")
    ...     svg.clipboard.clear()
    ...     len(svg.clipboard.paste())
    0
    """
    _backends.current().clear()


def _clip(backend: _backends.Backend) -> Clip:
    """The clipboard *backend* holds now, each name under the highest-ranked entry it belongs to.

    A name no entry has but a Format's MIME type is read by that Format; the rest stay raw.
    """
    from ...formats import find

    known: dict[str, tuple[int, ClipboardFormat]] = {}
    for entry in CLIPBOARD_FORMATS.ranked():
        for preference, name in enumerate(entry.names(backend.platform)):
            known.setdefault(name, (preference, entry))
    best: dict[str, tuple[int, str, ClipboardFormat]] = {}
    unknown: list[tuple[str, str, None]] = []
    for name in _unique(backend.names()):
        found = known.get(name)
        if found is None and "/" in name and find(mime=name) is not None:
            found = (0, CLIPBOARD_FORMATS.entry(name))
        if found is None:
            unknown.append((name, name, None))
            continue
        preference, entry = found
        if entry.mime not in best or preference < best[entry.mime][0]:
            best[entry.mime] = (preference, name, entry)
    entries = sorted(((mime, name, entry) for mime, (_, name, entry) in best.items()), key=lambda row: -row[2].rank)
    return Clip(backend, [*entries, *unknown])
