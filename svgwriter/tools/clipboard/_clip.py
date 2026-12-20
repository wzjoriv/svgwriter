"""
What :func:`~svgwriter.tools.clipboard.paste` returns: every format on the clipboard, raw, read on first use.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, TypeVar

from ..._internal._errors import ClipboardError
from ..._internal._pictured import Pictured

if TYPE_CHECKING:
    from ._backends import Backend
    from ._format import ClipboardFormat

__all__ = ["Clip", "ClipItem"]

T = TypeVar("T")


@dataclass(frozen=True)
class ClipItem(Pictured):
    """One format on the clipboard: its MIME type, the system's name for it and its size in bytes.

    Parameters
    ----------
    mime : str
        The MIME type (``"image/png"``); for a format svgwriter does not know, the system's name.
    name : str
        The system's name for it (``"PNG"`` on Windows, ``"public.png"`` on macOS).
    size : int or None
        Its size in bytes, or None when the system holds it as something other than bytes (a Windows
        bitmap or metafile handle).

    Examples
    --------
    >>> from svgwriter.tools.clipboard import ClipItem
    >>> ClipItem("image/png", "PNG", 1234)
    ClipItem(mime='image/png', name='PNG', size=1234)
    """

    mime: str
    name: str
    size: int | None

    def __svgwriter__(self) -> Any:
        """One row of a clip's format table."""
        from ._previews import items_picture

        return items_picture([self])


class Clip(Pictured):
    """The clipboard as :func:`~svgwriter.tools.clipboard.paste` found it: every format on offer, raw.

    Nothing is read or converted until asked for: ``clip[mime]`` reads one format (once; later reads
    reuse it) and :meth:`to` converts the richest format that can become the type asked for, through the
    converters each :class:`~svgwriter.tools.clipboard.ClipboardFormat` registers. A format svgwriter does
    not know is still there under the system's name for it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools.clipboard._backends import MemoryBackend, using
    >>> with using(MemoryBackend()):
    ...     _ = svg.clipboard.copy(svg.circle(10, 10, 8, fill="teal"), formats=["image/svg+xml", "text/plain"])
    ...     clip = svg.clipboard.paste()
    ...     print(clip)
    ...     print("text/plain" in clip, clip["text/plain"][:5])
    ...     print(clip.to(svg.Document).root.width)
    Clip(image/svg+xml, text/plain)
    True b'<?xml'
    16.0
    """

    def __init__(self, backend: Backend, entries: list[tuple[str, str, ClipboardFormat | None]]) -> None:
        self._backend = backend
        self._entries = {mime: (name, entry) for mime, name, entry in entries}
        self._sequence = backend.sequence()
        self._cache: dict[str, bytes | None] = {}

    @property
    def formats(self) -> list[ClipItem]:
        """Every format on offer, richest known one first, then the rest in the system's order (reads each once).

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter.tools.clipboard._backends import MemoryBackend, using
        >>> with using(MemoryBackend()):
        ...     _ = svg.clipboard.copy("hello")
        ...     svg.clipboard.paste().formats
        [ClipItem(mime='text/plain', name='CF_UNICODETEXT', size=5)]
        """
        items = []
        for mime, (name, _) in self._entries.items():
            data = self._read(mime)
            items.append(ClipItem(mime, name, None if data is None else len(data)))
        return items

    def _read(self, mime: str) -> bytes | None:
        if mime not in self._cache:
            if self._sequence is not None and self._backend.sequence() != self._sequence:
                raise ClipboardError("the clipboard changed since paste(); paste again")
            self._cache[mime] = self._backend.read(self._entries[mime][0])
        return self._cache[mime]

    def __getitem__(self, mime: str) -> bytes:
        """The raw bytes of the format *mime* (or a system name for formats svgwriter does not know)."""
        if mime not in self._entries:
            on_offer = ", ".join(self._entries) or "nothing"
            raise KeyError(f"{mime!r} is not on the clipboard; on offer: {on_offer}")
        data = self._read(mime)
        if data is None:
            raise KeyError(f"{mime!r} is on the clipboard as a {self._backend.platform} handle, not as bytes")
        return data

    def __contains__(self, mime: object) -> bool:
        return mime in self._entries

    def __iter__(self) -> Iterator[str]:
        return iter(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def __bool__(self) -> bool:
        return bool(self._entries)

    def to(self, target: type[T], mime: str | None = None) -> T:
        """The clipboard as *target*: the richest format that converts to it (``svg.Document``, ``svg.Image``, ``str``).

        Parameters
        ----------
        target : type
            What to make: any type a clipboard format's ``converts`` names, or a base class of one.
        mime : str, optional
            Convert this format only. Defaults to None, which tries the formats on offer by rank.

        Returns
        -------
        object
            An instance of *target*.

        Raises
        ------
        ClipboardError
            If no format on offer converts to *target*; the message lists each format and what it becomes.
        KeyError
            If *mime* is given and not on the clipboard.

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter.tools.clipboard._backends import MemoryBackend, using
        >>> with using(MemoryBackend()):
        ...     _ = svg.clipboard.copy(svg.rect(0, 0, 30, 20, fill="gold"), formats=["image/png"])
        ...     clip = svg.clipboard.paste()
        ...     clip.to(svg.Image).shape
        (20, 30)
        """
        from ._format import CLIPBOARD_FORMATS

        if mime is not None:
            self[mime]  # noqa: B018 - raises KeyError naming what is on offer
            names = [mime]
        else:
            ranked = [entry.mime for entry in CLIPBOARD_FORMATS.ranked()]
            names = sorted(self._entries, key=lambda name: ranked.index(name) if name in ranked else len(ranked))
        failures = []
        for name in names:
            entry = self._entries[name][1]
            convert = _converter(entry, target)
            if convert is None:
                continue
            try:
                data = self[name]
                return convert(data)  # type: ignore[no-any-return]
            except ClipboardError:
                raise
            except Exception as error:  # noqa: BLE001 - try the next format, report every failure at the end
                failures.append(f"{name} failed ({error})")
        offer = "; ".join(f"{name} -> {', '.join(entry.becomes()) if entry and entry.converts else 'raw bytes only'}"
                          for name, (_, entry) in self._entries.items()) or "nothing"
        tried = f"; {'; '.join(failures)}" if failures else ""
        raise ClipboardError(f"nothing on the clipboard becomes {getattr(target, '__name__', target)}{tried}. "
                             f"On offer: {offer}")

    def as_dict(self) -> dict[str, int | None]:
        """Each format's MIME type with its size in bytes: plain data that prints and dumps to JSON.

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter.tools.clipboard._backends import MemoryBackend, using
        >>> with using(MemoryBackend()):
        ...     _ = svg.clipboard.copy("hi")
        ...     svg.clipboard.paste().as_dict()
        {'text/plain': 2}
        """
        return {item.mime: item.size for item in self.formats}

    def __svgwriter__(self) -> Any:
        """The format table, beside a thumbnail of the richest format that becomes a drawing."""
        from ._previews import clip_picture

        return clip_picture(self)

    def __repr__(self) -> str:
        return f"Clip({', '.join(self._entries)})"


def _converter(entry: ClipboardFormat | None, target: type) -> Any:
    """The converter of *entry* to *target* or to a subclass of it, or None."""
    if entry is None:
        return None
    for kind, convert in entry.converts.items():
        if kind is target or (isinstance(kind, type) and isinstance(target, type) and issubclass(kind, target)):
            return convert
    return None
