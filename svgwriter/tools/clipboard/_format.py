"""
Clipboard formats by MIME type: what each is called on every system, how to write it and what it can become.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final

from ..._internal._pictured import Pictured
from ..._internal._registry import Registry
from ._constants import PLATFORMS

if TYPE_CHECKING:
    from ...types import ClipboardPlatform

__all__ = ["CLIPBOARD_FORMATS", "ClipboardFormat", "ClipboardFormats"]


@dataclass(frozen=True)
class ClipboardFormat(Pictured):
    """One clipboard format: its MIME type, its name on each system, its writer and what it converts to.

    Registered in ``svg.registry.clipboard_format`` and listed (read only) in ``svg.clipboard.known``.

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
    write : callable, optional
        ``write(source) -> bytes | None``: the bytes for a :class:`~svgwriter.Document` or a ``str``, or None
        when the source does not fit this format. Defaults to None, for formats that are only read.
    converts : mapping, optional
        Target type to ``function(data) -> object``: what the raw bytes can become (``{svg.Document:
        read_svg, str: decode}``). Defaults to an empty mapping.
    rank : int, optional
        Order for :func:`~svgwriter.tools.clipboard.copy` and :meth:`Clip.to
        <svgwriter.tools.clipboard.Clip.to>`, highest first. Defaults to 0.
    platforms : tuple of str, optional
        The systems :func:`~svgwriter.tools.clipboard.copy` offers it on (``"windows"``, ``"macos"``,
        ``"linux"``, ``"browser"``, where its name is its MIME type); it is read wherever its names appear.
        Defaults to None, which is every system it has names for.
    opt_in : bool, optional
        Whether :func:`~svgwriter.tools.clipboard.copy` writes it only when named in ``formats=``. A format
        that travels under another format's system names (the Excalidraw and draw.io data ride on the
        plain-text slot) is opt-in: copied by default it would push the other out. On paste, a shared name
        is listed under the format that is not opt-in, whose converters recognize the content. Defaults to
        False.

    Examples
    --------
    >>> import svgwriter as svg
    >>> png = svg.clipboard.known.get("image/png")
    >>> png.names("windows"), png.names("macos")
    (('PNG', 'CF_DIBV5'), ('public.png',))
    >>> svg.Image in png.converts
    True
    """

    mime: str
    windows: tuple[str, ...] | None = None
    macos: tuple[str, ...] | None = None
    linux: tuple[str, ...] | None = None
    write: Callable[[Any], bytes | None] | None = None
    converts: Mapping[type, Callable[[bytes], Any]] = field(default_factory=dict)
    rank: int = 0
    platforms: tuple[ClipboardPlatform, ...] | None = None
    opt_in: bool = False

    def __post_init__(self) -> None:
        if "/" not in self.mime:
            raise ValueError(f"a clipboard format is named by its MIME type (type/subtype), not {self.mime!r}")
        object.__setattr__(self, "converts", MappingProxyType(dict(self.converts)))
        for system in self.platforms or ():
            if system not in PLATFORMS:
                raise ValueError(f"unknown platform {system!r}; it is one of {', '.join(PLATFORMS)}")

    @property
    def name(self) -> str:
        """The name it is registered under: its MIME type."""
        return self.mime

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

    def offered_on(self, platform: ClipboardPlatform | str) -> bool:
        """Whether copying writes it on *platform*: it has a writer, names there, and the platform is allowed.

        Examples
        --------
        >>> import svgwriter as svg
        >>> pdf = svg.clipboard.known.get("application/pdf")
        >>> pdf.offered_on("macos"), pdf.offered_on("windows")
        (True, False)
        """
        allowed = self.platforms is None or platform in self.platforms
        return allowed and self.write is not None and bool(self.names(platform))

    def becomes(self) -> list[str]:
        """The names of the types it converts to (``["Document", "str"]``).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.clipboard.known.get("image/svg+xml").becomes()
        ['Document', 'str']
        """
        return [target.__name__ for target in self.converts]

    def __svgwriter__(self) -> Any:
        """A card: the MIME type, its names per system and what it becomes."""
        from ._previews import format_picture

        return format_picture(self)


class ClipboardFormats(Registry[ClipboardFormat]):
    """Clipboard formats by MIME type; register one with a call, ``svg.registry.clipboard_format(mime, ...)``.

    Built in, richest first: ``image/svg+xml``; ``image/x-inkscape-svg`` (Inkscape's own name for SVG, opt-in);
    Office drawing data (``application/x-office-drawing``, the
    Windows ``Art::GVML ClipFormat`` that pastes editable shapes into PowerPoint and Word); ``application/pdf``
    (macOS); ``image/png`` (also ``CF_DIBV5`` on Windows); ``image/jpeg``, ``image/tiff``, ``image/gif`` and
    ``image/bmp`` (read only); ``image/emf`` (a Windows metafile, opt-in); Excalidraw elements (``application/vnd.excalidraw.clipboard+json``) and draw.io
    cells (``application/vnd.jgraph.mxfile``), both opt-in on the plain-text slot; ``text/html``;
    ``text/plain``. Packages add formats through the
    ``svgwriter.clipboard_format`` entry-point group, whose object is a :class:`ClipboardFormat`.

    Examples
    --------
    >>> import svgwriter as svg
    >>> fmt = svg.registry.clipboard_format("application/x-note", write=lambda s: str(s).encode(),
    ...                                     converts={str: bytes.decode})
    >>> fmt.names("windows"), "application/x-note" in svg.clipboard.known
    (('application/x-note',), True)
    >>> _ = svg.registry.clipboard_format.unregister("application/x-note")
    """

    def __call__(self, mime: str, *, windows: tuple[str, ...] | None = None,  # type: ignore[override]
                 macos: tuple[str, ...] | None = None, linux: tuple[str, ...] | None = None,
                 write: Callable[[Any], bytes | None] | None = None,
                 converts: Mapping[type, Callable[[bytes], Any]] | None = None, rank: int = 0,
                 platforms: tuple[ClipboardPlatform, ...] | None = None, opt_in: bool = False,
                 replace: bool = False) -> ClipboardFormat:
        """Register the clipboard format *mime* and return it.

        Parameters
        ----------
        mime : str
            Its MIME type.
        windows, macos, linux : tuple of str, optional
            Its names on each system (see :class:`ClipboardFormat`). Default to None.
        write : callable, optional
            ``write(source) -> bytes | None`` for a Document or a ``str``. Defaults to None (read only).
        converts : mapping, optional
            Target type to ``function(data) -> object``. Defaults to None, which is none.
        rank : int, optional
            Order for copying and converting, highest first. Defaults to 0.
        platforms : tuple of str, optional
            The systems it is offered on. Defaults to None, which is every system it has names for.
        opt_in : bool, optional
            Write it only when ``copy`` names it in ``formats=``. Defaults to False.
        replace : bool, optional
            Replace a format registered under the MIME type, a built-in one included. Defaults to False.

        Returns
        -------
        ClipboardFormat
            The registered format.

        Raises
        ------
        ValueError
            If the MIME type is taken and *replace* is False, or a platform is unknown.
        """
        entry = ClipboardFormat(mime, windows, macos, linux, write, converts or {}, rank, platforms, opt_in)
        return self.register(entry, replace=replace)

    def _prepare(self, name: str, item: ClipboardFormat) -> ClipboardFormat:
        if not isinstance(item, ClipboardFormat):
            raise TypeError(f"a clipboard format is a ClipboardFormat, not {type(item).__name__}")
        return item

    def ranked(self) -> list[ClipboardFormat]:
        """Every format, highest rank first (ties keep registration order)."""
        return sorted((self.get(name) for name in self.list()), key=lambda entry: -entry.rank)

    def __svgwriter__(self) -> Any:
        """A table of the formats: MIME type, rank, what each becomes and where it is offered."""
        from ._previews import formats_picture

        return formats_picture(self.ranked())


def _builtins() -> None:
    # Import to register clipboard formats
    from . import _builtin  # noqa: F401


CLIPBOARD_FORMATS: Final = ClipboardFormats("clipboard_format", _builtins)
