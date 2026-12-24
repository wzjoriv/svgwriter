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
    from collections.abc import Callable

    from ...formats import Format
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
    :class:`~svgwriter.formats.Format` with its MIME type. A format svgwriter does not know is still there
    under the system's name for it.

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

        A format becomes a Document through the :class:`~svgwriter.formats.Format` with its MIME type (after
        the entry's ``unwrap``), an Image when that Format is a raster one, and a ``str`` when it is text.
        Text in a slot several formats share (the plain-text slot Excalidraw and draw.io data travel in)
        becomes a Document through the format its content shows (``svg.formats.detect``). An entry with a
        ``read`` of its own gives what that returns.

        Parameters
        ----------
        target : type
            What to make: ``svg.Document``, ``svg.Image``, ``str``, what an entry's ``read`` returns, or a base
            class of one.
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
        if mime is not None:
            self[mime]  # noqa: B018 - raises KeyError naming what is on offer
        names = [mime] if mime is not None else list(self._entries)
        failures = []
        for name in names:
            entry = self._entries[name][1]
            convert = None if entry is None else _converter(entry, target, self._backend.platform)
            if convert is None:
                continue
            try:
                return convert(self[name])  # type: ignore[no-any-return]
            except ClipboardError:
                raise
            except Exception as error:  # noqa: BLE001 - try the next format, report every failure at the end
                failures.append(f"{name} failed ({error})")
        offer = "; ".join(f"{name} -> {', '.join(entry.becomes() if entry else ()) or 'raw bytes only'}"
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


def _converter(entry: ClipboardFormat, target: type, platform: str) -> Callable[[bytes], Any] | None:
    """How *entry*'s bytes become *target* (or a subclass of it), or None when they can't."""
    from ...document import Document
    from ...model.elements.structure import Image

    def makes(kind: type) -> bool:
        return isinstance(target, type) and issubclass(kind, target)

    if makes(str) and entry.textual:
        return _text
    read = entry.read
    if read is not None:
        return lambda data: _made(read(data), target)
    if not (makes(Document) or makes(Image)):
        return None
    pictures = not makes(Document)
    fmt = entry.target
    if fmt is not None:
        if not fmt.readable or (pictures and not fmt.raster):
            return None
        return lambda data: _made(_read(fmt, entry, data), target)
    if not entry.textual:
        return None
    return lambda data: _made(_recognized(entry, data, platform, pictures), target)


def _text(data: bytes) -> str:
    return data.decode("utf-8-sig", "replace").rstrip("\x00")


def _made(made: Any, target: type) -> Any:
    """*made* as *target*: itself, the first page of a list, or the picture a document holds."""
    from ...model.elements.structure import Image

    if isinstance(made, list) and made:
        made = made[0]
    if isinstance(made, target):
        return made
    if isinstance(target, type) and issubclass(Image, target):
        root = getattr(made, "root", None)
        found = next((child for child in getattr(root, "children", ()) if isinstance(child, Image)), None)
        if found is not None:
            return found
    raise TypeError(f"it gives {type(made).__name__}, not {getattr(target, '__name__', target)}")


def _read(fmt: Format, entry: ClipboardFormat, data: bytes) -> Any:
    """What *fmt* reads from *data*, taken out of *entry*'s envelope."""
    from ...document import Document

    if entry.unwrap is not None:
        data = entry.unwrap(data)
    if not fmt.binary:
        data = data.rstrip(b"\x00")
    return Document.from_string(data, fmt.name)


def _recognized(entry: ClipboardFormat, data: bytes, platform: str, pictures: bool) -> Any:
    """The drawing in a slot several formats share: a variant whose unwrapped bytes its Format recognizes,
    else the format the content shows."""
    from ...document import Document
    from ...formats import detect
    from ._format import CLIPBOARD_FORMATS

    text = data.rstrip(b"\x00")
    shared = set(entry.names(platform))
    for variant in CLIPBOARD_FORMATS.ranked():
        fmt = variant.target
        if (variant.unwrap is None or fmt is None or not fmt.readable or (pictures and not fmt.raster)
                or not shared.intersection(variant.names(platform))):
            continue
        try:
            inner = variant.unwrap(text)
        except Exception:  # noqa: BLE001, S112 - bytes of another format in the shared slot
            continue
        if fmt.recognizes(inner):
            return Document.from_string(inner, fmt.name)
    fmt = detect(text, mime=entry.mime)
    if fmt is None or (pictures and not fmt.raster):
        raise ValueError("no format recognizes it")
    return _read(fmt, entry, text)
