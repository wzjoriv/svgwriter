"""
``Document``: a root ``<svg>`` plus a cursor for nested building.
"""

from __future__ import annotations

import difflib
from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, TypeVar

from ._document.access import Access
from ._document.aids import DrawingAids
from ._document.building import Building
from ._document.output import Output
from ._document.sizing import Sizing
from ._document.theming import Theming
from ._document.typography import Typography
from ._internal._constants import GZIP_MAGIC, SUGGESTIONS
from ._internal._tree import attach_cursor
from ._internal._typing import Stack
from .model.elements.core import Element, ElementFactory
from .model.elements.structure import Svg
from .model.units.sizes import PageSize, resolve_size

if TYPE_CHECKING:
    from .formats.io.parser import Strictness
    from .model.theme.roles import Role
    from .model.theme.theme import Theme
    from .types import LengthLike, PaintLike, PathLike

__all__ = ["Document"]


E = TypeVar("E", bound=Element)


_RENAMED_METHODS: dict[str, str] = {
    "render_png": 'doc.export("png") (or doc.rasterize() for the pixels)',
    "style": "doc.add_style(css)",
    "at": "doc.snapshot(seconds)",
    "to": "doc.to_object(name)",
    "connector": "doc.line(a, b) or doc.path(a, b, kind=) to join two elements",
}
"""Document methods of earlier versions and what to write instead."""


class Document(Building, Sizing, Theming, Typography, Output, Access, DrawingAids, ElementFactory):
    """An SVG document under construction.

    Shortcut methods (``doc.circle(...)``, ``doc.linear_gradient(...)``)
    build an element, add it and return it; definitions go into ``<defs>``.
    Containers returned by shortcuts nest when used with ``with``.

    Parameters
    ----------
    width, height : float or Length, optional
        Canvas size; a matching ``viewBox`` is added unless one is given.
        Defaults to None, which sizes the canvas from the content on output.
    size : str, PageSize or tuple, optional
        A ``(width, height)`` pair of numbers, lengths or length text (``(800, 600)``,
        ``(vs.mm(210), "297mm")``), a :class:`~vecscript.PageSize` (``vs.sizes.a4``), or a named size instead of `width` and `height`: ``"a4"``, ``"letter"``,
        ``"slide-16:9"``, ``"instagram-post"``, ... (see :data:`~vecscript.sizes`), with
        ``-landscape`` or ``-portrait`` appended to turn it. Paper sizes are in millimeters or
        inches, so the ``viewBox`` counts in those units. Defaults to None.
    root : Svg, optional
        Use an existing root instead of creating one. Defaults to None.
    theme : Theme or str, optional
        Styles elements marked with ``as_role``. Defaults to None, which keeps the theme that wrote
        the theme sheet of an existing `root`, else takes :meth:`Theme.current() <vecscript.Theme.current>`
        (``"default"`` outside a ``with theme:`` block).
    color_scheme : {"light", "dark", "auto"}, optional
        The side of the theme the output shows (see :attr:`color_scheme`): ``theme="paper", color_scheme="dark"``
        draws Noir. Defaults to None, the theme as it is.
    background : bool, str, Role, Color or paint, optional
        Paint the whole page under the content (see :attr:`background`): True in the theme's ``background``
        role, another role by name (``"surface"``) or read from a theme (``theme.roles.surface``), or a color
        or paint. It follows the page when it is resized.
        Defaults to None, no background.
    link_target : str, optional
        Where a browser opens the document's links that name no ``target`` of their own (:attr:`link_target`),
        such as ``"_top"`` for an SVG embedded in a page. Defaults to None.
    **kwargs
        Forwarded to :class:`~vecscript.model.elements.Svg`.

    Raises
    ------
    TypeError
        If `size` is given together with `width` or `height`, or is not a name, a PageSize or a
        ``(width, height)`` pair.
    ValueError
        If `size` is not a registered name.

    See Also
    --------
    vecscript.model.elements.Svg : The root element wrapped by a document.
    vecscript.library.registry.size : Add a named size.

    Notes
    -----
    ``doc += element`` (or a list) adds at the insertion point. Elements
    used as references (``fill=gradient``, ``clip_path=clip``) go into
    ``<defs>`` automatically; ``doc.define(x)`` or ``doc.defs += x`` does it
    explicitly. A definition used by several documents is shared: each writes
    its current state under its own ids. A drawn element lives in one document;
    add a ``clone()`` to another.

    Examples
    --------
    >>> from vecscript import Rect
    >>> doc = Document(100, 100)
    >>> glow = doc.radial_gradient(cx=0.5, cy=0.5, r=0.5)
    >>> with doc.group(fill="red") as g:
    ...     _ = doc.rect(10, 10, 20, 20)
    ...     _ = doc.circle(50, 50, 10, fill=glow)
    >>> len(g)
    2
    >>> doc += Rect(0, 0, 5, 5)
    >>> doc.root[-1].tag
    'rect'
    >>> page = Document(size="a4")
    >>> page.root.get("width"), page.view_box.width
    (Length(value=210.0, unit=<Unit.MM: 'mm'>), 210.0)
    """

    def __init__(self, width: LengthLike | None = None, height: LengthLike | None = None, *,
                 size: str | PageSize | tuple[LengthLike, LengthLike] | None = None, root: Svg | None = None, theme: Theme | str | None = None,
                 color_scheme: str | None = None, background: bool | PaintLike | Role = None,
                 link_target: str | None = None, **kwargs: Any) -> None:
        from .model.theme.plain import release_plain
        from .model.theme.scopes import release_scopes
        from .model.theme.sheet import release_role_filters, sheet_theme
        from .model.theme.theme import Theme, set_document_theme

        if size is not None:
            if width is not None or height is not None:
                raise TypeError("give either size= or width and height, not both")
            width, height = size if isinstance(size, (tuple, list)) and len(size) == 2 else resolve_size(size).lengths  # noqa: PLR2004
        opened = root is not None
        if root is None:
            if width is not None and height is not None:
                root = Svg.with_size(width, height, **kwargs)
            else:
                root = Svg(width=width, height=height, **kwargs)
        else:
            release_scopes(root)
            release_role_filters(root)
        self.root: Svg = root
        if link_target is not None:
            self.link_target = link_target
        chosen = Theme.of(theme) if theme is not None else sheet_theme(root)
        self.theme = chosen or Theme.current()
        if chosen is None:
            set_document_theme(root, self.theme, chosen=False)
        if color_scheme is not None:
            self.color_scheme = color_scheme
        if opened:
            release_plain(root)
        self._stack: Stack[Element] = Stack([root])
        attach_cursor(root, self._stack)
        if background is not None and background is not False:
            self.background = background

    def __getattr__(self, name: str) -> Any:
        """Only reached for a missing attribute: raise AttributeError suggesting the closest public names.

        Examples
        --------
        >>> import vecscript as vs
        >>> try:
        ...     vs.Document(10, 10).sav
        ... except AttributeError as error:
        ...     print(error)
        'Document' object has no attribute 'sav'; did you mean 'save' or 'save_all' or 'save_async'?
        """
        message = f"{type(self).__name__!r} object has no attribute {name!r}"
        if name in _RENAMED_METHODS:
            raise AttributeError(f"{message}; use {_RENAMED_METHODS[name]}", name=name)
        if not name.startswith("_"):
            names = [member for member in dir(type(self)) if not member.startswith("_")]
            close = [member for member in names if member.startswith(name)][:SUGGESTIONS] \
                or difflib.get_close_matches(name, names, n=SUGGESTIONS)
            if close:
                raise AttributeError(f"{message}; did you mean {' or '.join(map(repr, close))}?", name=name)
        raise AttributeError(message, name=name, obj=self)

    def clone(self) -> Document:
        """A deep copy of the document: content, definitions, theme, metadata and Inkscape data.

        The copy is independent: changing one leaves the other as it was. Building continues at the copy's
        root.

        Returns
        -------
        Document
            The copy.

        See Also
        --------
        vecscript.model.elements.Element.clone : Copy one element.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(60, 40, color_scheme="dark")
        >>> _ = doc.circle(20, 20, 10, fill=doc.linear_gradient())
        >>> twin = doc.clone()
        >>> twin.to_string() == doc.to_string(), twin.theme is doc.theme
        (True, True)
        >>> _ = twin.rect(0, 0, 5, 5)
        >>> len(twin.root) - len(doc.root)
        1
        """
        import copy

        twin = type(self)(root=self.root.clone(), theme=self.theme)
        for name, value in vars(self).items():
            if name not in vars(twin):
                setattr(twin, name, copy.deepcopy(value))
        return twin

    copy = clone

    def __copy__(self) -> Document:
        return self.clone()

    def __deepcopy__(self, memo: dict[int, object]) -> Document:
        return self.clone()

    @classmethod
    def from_object(cls, item: Any) -> Document:
        """A new document holding a Python object, read by the first converter in ``vs.registry.converter`` that takes it.

        Built in: matplotlib figures, networkx, igraph and rustworkx graphs, objects with ``_repr_svg_``
        (or only ``_repr_png_`` / ``_repr_jpeg_``), PIL images, numpy pixel arrays, ``skia.Picture`` and
        ``skia.Path``; elements, documents (copied) and objects with ``__vecscript__`` work too. Objects
        that bring their own ``<svg>`` (figures, ``_repr_svg_``, pictures) keep its size; the others are
        fitted to their content. :meth:`add` takes the same objects into an existing document.

        Parameters
        ----------
        item : object
            What to read.

        Returns
        -------
        Document
            A new document.

        Raises
        ------
        TypeError
            If no converter reads *item*.

        See Also
        --------
        to : The other direction: a Python object from a document.
        from_string : Parse text in a file format.

        Examples
        --------
        >>> import numpy as np
        >>> import vecscript as vs
        >>> doc = vs.Document.from_object(np.zeros((2, 3, 4)))
        >>> doc.root.width, doc.root.height
        (3.0, 2.0)
        >>> vs.Document.from_object(vs.circle(5, 5, 5)).root.view_box
        ViewBox(min_x=0.0, min_y=0.0, width=10.0, height=10.0)
        """
        from ._document.ingest import from_object

        return from_object(item)  # type: ignore[no-any-return]

    @classmethod
    def from_string(cls, text: str | bytes, format: str | None = None, *, strictness: Strictness | None = None,
                    plain: bool = False, **options: Any) -> Document:
        """Parse text or bytes in any registered format into a document: SVG, Mermaid, DOT, TikZ, PNG, ...

        Text formats that are usually files (``"mermaid"``, ``"dot"``, ``"tikz"``, ``"markdown"``,
        ``"txt"``, ``"eps"``, ...) are read from the string itself, with the same importer as
        :meth:`open`.

        Parameters
        ----------
        text : str or bytes
            The source; ``str`` is encoded as UTF-8 for formats read as bytes.
        format : str, optional
            A format name or extension (see ``vs.formats.readers()``). Defaults to None: the format
            the content shows (``vs.formats.detect``), and SVG for markup no format recognizes.
        strictness : Strictness, optional
            How SVG treats unknown elements and unsupported attributes. Defaults to
            ``Strictness.LENIENT``. SVG only.
        plain : bool, optional
            Open components (saved subclasses of element classes) as the plain SVG elements they draw.
            Defaults to False, which rebuilds each one as its class when that class is loaded. SVG only.
        **options : Any
            Options of the importer (for example ``theme=`` for Mermaid). SVG takes only ``theme=``, the
            theme to restyle the document with (by default the one that wrote it is kept).

        Returns
        -------
        Document
            A document wrapping the parsed root.

        Raises
        ------
        SvgParseError
            If the text is malformed or, when strict, unsupported.
        ValueError
            If the root element is not ``<svg>``, *format* is not a registered importer, or no format
            recognizes the content when *format* is omitted.
        TypeError
            If *strictness* is given for a format other than SVG, or SVG is given an option other
            than ``theme``.

        See Also
        --------
        open : Read a file in any registered format.

        Examples
        --------
        >>> doc = Document.from_string('<svg xmlns="http://www.w3.org/2000/svg"><rect width="4" height="4"/></svg>')
        >>> [element.tag for element in doc]
        ['rect']
        >>> chart = Document.from_string("flowchart LR\\n  A --> B")
        >>> len(chart.root.children) > 0
        True
        """
        from .formats import detect, reader
        from .formats.io.parser import Strictness, parse
        from .library.registry import format as formats

        data = text.encode("utf-8") if isinstance(text, str) else text
        if format is None:
            found = detect(data)
            if found is None and not data.lstrip().startswith(b"<"):
                found = formats.identify(data)
            format = "svg" if found is None else found.name
        if format.lower() != "svg":
            if strictness is not None or plain:
                raise TypeError(f"{'strictness' if strictness is not None else 'plain'}= applies to SVG only")
            return reader(format).read(data, **options)  # type: ignore[return-value]
        if data[:2] == GZIP_MAGIC:
            import gzip

            text = gzip.decompress(data)
        theme = options.pop("theme", None)
        if options:
            raise TypeError(f"SVG takes no option {', '.join(map(repr, sorted(options)))}; only theme=")
        root = parse(text, strictness=strictness or Strictness.LENIENT, plain=plain)
        if not isinstance(root, Svg):
            raise ValueError(f"root element is <{root.tag}>, not <svg>")
        return cls(root=root, theme=theme)

    @classmethod
    @contextmanager
    def writing(cls, path: PathLike, **kwargs: Any) -> Generator[Document, None, None]:
        """Build a document and save it to *path* when the block exits.

        Parameters
        ----------
        path : str or os.PathLike
            Where to save the document.
        **kwargs
            The constructor's keywords (``width=``, ``height=``, ``size=``, ...); ``options`` (a
            :class:`~vecscript.formats.io.SerializeOptions`) is used when saving.

        Yields
        ------
        Document
            The document to draw into.

        See Also
        --------
        save : Save an existing document.

        Examples
        --------
        >>> import tempfile, pathlib
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     path = pathlib.Path(folder) / "a.svg"
        ...     with Document.writing(path, width=10, height=10) as doc:
        ...         _ = doc.circle(5, 5, 2)
        ...     print("<circle" in path.read_text(encoding="utf-8"))
        True
        """
        options = kwargs.pop("options", None)
        doc = cls(**kwargs)
        yield doc
        doc.save(path, options=options)


from ._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
