"""
Clipboard entries: where a format travels on each system, and which file format (or writer of its own) fills it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final

from ..._internal._pictured import Pictured
from ..._internal._registry import Registry
from ._constants import MOVED_KEYWORDS, PLATFORMS, TEXT_SUFFIXES

if TYPE_CHECKING:
    from ...formats import Format
    from ...types import ClipboardPlatform

__all__ = ["CLIPBOARD_FORMATS", "ClipboardFormat", "ClipboardFormats"]


@dataclass(frozen=True, init=False)
class ClipboardFormat(Pictured):
    """One clipboard entry: a MIME type, its names on each system, and what fills it.

    An entry is transport: copying fills it and pasting reads it through one of three sources.

    - A file format's own bytes (PNG, SVG, PDF, EMF): the entry names no source and the
      :class:`~svgwriter.formats.Format` with its MIME type writes and reads it (``doc.export``,
      ``Document.from_string``).
    - A file format in another envelope (Excalidraw's clipboard JSON around the ``.excalidraw`` scene,
      draw.io's URL-encoded cells): *format* names the Format by MIME type, *options* go to its writer, and
      *wrap* / *unwrap* turn its bytes into the envelope and back.
    - Content with no file format (HTML for mail, plain text, Office drawing data): *write* (and *read*) of
      its own.

    Registered in ``svg.registry.clipboard_format`` and listed (read only) in ``svg.clipboard.known``.
    A Format with a MIME type travels under that type even with no entry; an entry adds the names other
    systems give it.

    Parameters
    ----------
    mime : str
        The MIME type it is known by (``"image/png"``); the key of ``clip[mime]``.
    windows : tuple of str, optional
        Its Windows clipboard names, preferred first: registered names (``"PNG"``) or standard ``CF_*``
        constants (``"CF_UNICODETEXT"``). Defaults to None, which is the MIME type itself.
    macos : tuple of str, optional
        Its macOS pasteboard types (uniform type identifiers such as ``"public.png"``). Defaults to None, which
        is none: the format does not travel on macOS.
    linux : tuple of str, optional
        Its Wayland and X11 targets. Defaults to None, which is the MIME type itself.
    format : str, optional
        The MIME type of the Format whose data it holds. Defaults to None, which is *mime*.
    options : mapping, optional
        Write options for that Format (``{"container": "clipboard"}``). Defaults to none.
    wrap : callable, optional
        ``wrap(data) -> bytes``: the Format's bytes in the clipboard envelope. Defaults to None, which keeps them.
    unwrap : callable, optional
        ``unwrap(data) -> bytes``: the envelope back to bytes the Format reads. Defaults to None, which keeps them.
    write : callable, optional
        For content with no file format: ``write(source) -> bytes | None``, the bytes for a
        :class:`~svgwriter.Document` or a ``str``, or None when the source does not fit. Defaults to None.
    read : callable, optional
        For content with no file format: ``read(data) -> object``, what the bytes become. Defaults to None;
        text then still becomes a ``str``, and a drawing a Format recognizes in it a Document.
    rank : int, optional
        Order for :func:`~svgwriter.tools.clipboard.copy` and :meth:`Clip.to
        <svgwriter.tools.clipboard.Clip.to>`, highest first; a system name several entries share is listed
        under the highest. Defaults to 0.
    platforms : tuple of str, optional
        The systems :func:`~svgwriter.tools.clipboard.copy` writes it on by default (``"windows"``,
        ``"macos"``, ``"linux"``, ``"browser"``, where its name is its MIME type); ``()`` writes it only when
        named in ``formats=``. Named, it is written wherever it has names, and it is read wherever they appear.
        Defaults to None, which is every system it has names for.

    Raises
    ------
    TypeError
        If given ``converts=`` or ``opt_in=``, which moved (the message says where).
    ValueError
        If *mime* is not ``type/subtype``, a platform is unknown, or *write* / *read* come with a *format*,
        *options*, *wrap* or *unwrap*.

    Examples
    --------
    >>> import svgwriter as svg
    >>> png = svg.clipboard.known.get("image/png")
    >>> png.names("windows"), png.names("macos"), png.target.name
    (('PNG', 'CF_DIBV5'), ('public.png',), 'png')
    >>> svg.clipboard.known.get("application/vnd.excalidraw.clipboard+json").target.name
    'excalidraw'
    """

    mime: str
    windows: tuple[str, ...] | None
    macos: tuple[str, ...] | None
    linux: tuple[str, ...] | None
    format: str | None
    options: Mapping[str, Any] = field(hash=False)
    wrap: Callable[[bytes], bytes] | None
    unwrap: Callable[[bytes], bytes] | None
    write: Callable[[Any], bytes | None] | None
    read: Callable[[bytes], Any] | None
    rank: int
    platforms: tuple[ClipboardPlatform, ...] | None

    def __init__(self, mime: str, *, windows: tuple[str, ...] | None = None, macos: tuple[str, ...] | None = None,
                 linux: tuple[str, ...] | None = None, format: str | None = None,
                 options: Mapping[str, Any] | None = None, wrap: Callable[[bytes], bytes] | None = None,
                 unwrap: Callable[[bytes], bytes] | None = None, write: Callable[[Any], bytes | None] | None = None,
                 read: Callable[[bytes], Any] | None = None, rank: int = 0,
                 platforms: tuple[ClipboardPlatform, ...] | None = None, **moved: Any) -> None:
        for keyword in moved:
            if keyword in MOVED_KEYWORDS:
                raise TypeError(f"ClipboardFormat({keyword}=) is gone: {MOVED_KEYWORDS[keyword]}")
            raise TypeError(f"ClipboardFormat() got an unexpected keyword argument {keyword!r}")
        if "/" not in mime:
            raise ValueError(f"a clipboard format is named by its MIME type (type/subtype), not {mime!r}")
        for system in platforms or ():
            if system not in PLATFORMS:
                raise ValueError(f"unknown platform {system!r}; it is one of {', '.join(PLATFORMS)}")
        if (write or read) and (format or options or wrap or unwrap):
            raise ValueError(f"{mime}: an entry holds a Format's data (format=, options=, wrap=, unwrap=) "
                             f"or writes its own (write=, read=), not both")
        values = {"mime": mime.lower(), "windows": windows, "macos": macos, "linux": linux,
                  "format": format.lower() if format else None, "options": MappingProxyType(dict(options or {})),
                  "wrap": wrap, "unwrap": unwrap, "write": write, "read": read, "rank": rank, "platforms": platforms}
        for key, value in values.items():
            object.__setattr__(self, key, value)

    @property
    def name(self) -> str:
        """The name it is registered under: its MIME type."""
        return self.mime

    @property
    def target(self) -> Format | None:
        """The :class:`~svgwriter.formats.Format` whose data it holds, or None for content with its own writer.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.clipboard.known.get("image/svg+xml").target.name, svg.clipboard.known.get("text/html").target
        ('svg', None)
        """
        if self.write is not None or self.read is not None:
            return None
        from ...formats import find

        return find(mime=self.format or self.mime)

    @property
    def textual(self) -> bool:
        """Whether its bytes are text (``text/*``, ``+xml``, ``+json`` or a text Format), so it becomes a ``str``."""
        target = self.target
        return (self.mime.startswith("text/") or self.mime.endswith(TEXT_SUFFIXES)
                or (target is not None and not target.binary))

    def names(self, platform: ClipboardPlatform | str) -> tuple[str, ...]:
        """Its clipboard names on *platform* (``"windows"``, ``"macos"``, ``"linux"`` or ``"browser"``).

        Parameters
        ----------
        platform : str
            The system.

        Returns
        -------
        tuple of str
            The names, preferred first.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.clipboard.known.get("text/plain").names("linux")
        ('text/plain;charset=utf-8', 'UTF8_STRING', 'text/plain', 'STRING')
        """
        given = getattr(self, platform, None) if platform in PLATFORMS else ()
        if given is None:
            return () if platform == "macos" else (self.mime,)
        return tuple(given)

    def writable(self, platform: ClipboardPlatform | str) -> bool:
        """Whether copying can write it on *platform* when named: something fills it and it has names there.

        Examples
        --------
        >>> import svgwriter as svg
        >>> emf = svg.clipboard.known.get("image/emf")
        >>> emf.writable("windows"), emf.offered_on("windows")
        (True, False)
        """
        target = self.target
        fills = self.write is not None or (target is not None and target.writable)
        return fills and bool(self.names(platform))

    def offered_on(self, platform: ClipboardPlatform | str) -> bool:
        """Whether copying writes it on *platform* by default: it is writable there and the platform is allowed.

        Examples
        --------
        >>> import svgwriter as svg
        >>> pdf = svg.clipboard.known.get("application/pdf")
        >>> pdf.offered_on("macos"), pdf.offered_on("windows")
        (True, False)
        """
        allowed = self.platforms is None or platform in self.platforms
        return allowed and self.writable(platform)

    def becomes(self) -> list[str]:
        """The names of the types pasting it gives (``["Document", "str"]``).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.clipboard.known.get("image/svg+xml").becomes(), svg.clipboard.known.get("image/png").becomes()
        (['Document', 'str'], ['Image', 'Document'])
        """
        target = self.target
        kinds = []
        if target is not None and target.readable:
            kinds += ["Image", "Document"] if target.raster else ["Document"]
        elif self.read is not None:
            returned = getattr(self.read, "__annotations__", {}).get("return")
            kinds.append(getattr(returned, "__name__", str(returned or "object")))
        elif self.textual:
            kinds.append("Document")
        if self.textual and "str" not in kinds:
            kinds.append("str")
        return kinds

    def __svgwriter__(self) -> Any:
        """A card: the MIME type, its names per system and what it becomes."""
        from ._previews import format_picture

        return format_picture(self)


class ClipboardFormats(Registry[ClipboardFormat]):
    """Clipboard entries by MIME type; register one with a call, ``svg.registry.clipboard_format(mime, ...)``.

    Built in, richest first: ``image/svg+xml``; ``image/x-inkscape-svg`` (Inkscape's own name for SVG, when
    named); Office drawing data (``application/x-office-drawing``, the Windows ``Art::GVML ClipFormat`` that
    pastes editable shapes into PowerPoint and Word); ``application/pdf`` (macOS); ``image/emf`` (a Windows
    metafile, when named); ``image/png`` (also ``CF_DIBV5`` on Windows); ``image/jpeg``, ``image/tiff``,
    ``image/gif`` and ``image/webp`` (when named); ``text/html``; ``text/plain``; Excalidraw elements
    (``application/vnd.excalidraw.clipboard+json``) and draw.io cells (``application/vnd.jgraph.mxfile``), both
    in the plain-text slot when named. Any other Format with a MIME type travels under that type. Packages add
    entries through the ``svgwriter.clipboard_format`` entry-point group, whose object is a
    :class:`ClipboardFormat`.

    Examples
    --------
    >>> import svgwriter as svg
    >>> fmt = svg.registry.clipboard_format("application/x-note", write=lambda s: str(s).encode(), read=bytes.decode)
    >>> fmt.names("windows"), "application/x-note" in svg.clipboard.known
    (('application/x-note',), True)
    >>> _ = svg.registry.clipboard_format.unregister("application/x-note")
    """

    def __call__(self, mime: str, *, replace: bool = False,  # type: ignore[override]
                 **fields: Any) -> ClipboardFormat:
        """Register the clipboard entry *mime* and return it.

        Parameters
        ----------
        mime : str
            Its MIME type.
        replace : bool, optional
            Replace an entry registered under the MIME type, a built-in one included. Defaults to False.
        **fields
            The rest of :class:`ClipboardFormat`: ``windows=``, ``macos=``, ``linux=``, ``format=``,
            ``options=``, ``wrap=``, ``unwrap=``, ``write=``, ``read=``, ``rank=``, ``platforms=``.

        Returns
        -------
        ClipboardFormat
            The registered entry.

        Raises
        ------
        ValueError
            If the MIME type is taken and *replace* is False, or a field is invalid.
        """
        return self.register(ClipboardFormat(mime, **fields), replace=replace)

    def _prepare(self, name: str, item: ClipboardFormat) -> ClipboardFormat:
        if not isinstance(item, ClipboardFormat):
            raise TypeError(f"a clipboard format is a ClipboardFormat, not {type(item).__name__}")
        return item

    def ranked(self) -> list[ClipboardFormat]:
        """Every entry, highest rank first (ties keep registration order)."""
        return sorted((self.get(name) for name in self.list()), key=lambda entry: -entry.rank)

    def entry(self, mime: str) -> ClipboardFormat:
        """The entry for *mime*: the registered one, or one made for a Format with that MIME type.

        Parameters
        ----------
        mime : str
            A MIME type.

        Returns
        -------
        ClipboardFormat
            The entry; one made for a Format is written only when named.

        Raises
        ------
        UnknownNameError
            If neither an entry nor a Format has the MIME type.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.registry.clipboard_format.entry("application/geo+json").target.name
        'geojson'
        """
        found = self.find(mime.lower())
        if found is not None:
            return found
        from ...formats import find

        found = find(mime=mime)
        if found is None:
            return self.get(mime)
        return _made(found.mime or mime.lower())

    def __svgwriter__(self) -> Any:
        """A table of the entries: MIME type, rank, what each becomes and where it is offered."""
        from ._previews import formats_picture

        return formats_picture(self.ranked())


def _made(mime: str) -> ClipboardFormat:
    return _MADE.setdefault(mime, ClipboardFormat(mime, platforms=()))


_MADE: dict[str, ClipboardFormat] = {}


def _builtins() -> None:
    # Import to register clipboard formats
    from . import _builtin  # noqa: F401


CLIPBOARD_FORMATS: Final = ClipboardFormats("clipboard_format", _builtins)
