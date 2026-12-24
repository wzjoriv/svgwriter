"""Converters: Python objects in and out of documents, and their registry."""

from __future__ import annotations

import builtins
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Any, TypeVar, overload

from .._registry import Registry

if TYPE_CHECKING:
    from ...document import Document
    from ...model.elements.core import Element


K = TypeVar("K", bound="type[Converter] | Converter")


class Converter:
    """Python objects in and out of documents, registered in ``svg.registry.converter``.

    Subclass it and override what the converter supports: :meth:`to` makes an object from a document
    (``doc.to_object(name, **options)``); :meth:`reads` says whether :meth:`read` takes an object, which
    ``doc.add(obj)``, ``group.add(obj)`` and ``svg.Document.from_object(obj)`` then turn into an element or
    document; :meth:`draws_on` says whether :meth:`draw_on` paints onto a target (a canvas, axes, ...),
    which ``doc.draw_on(target, **options)`` then does. File formats stay :class:`~svgwriter.formats.Format` subclasses (files and bytes); converters deal in
    live objects such as images, canvases and figures.

    Attributes
    ----------
    name : str
        The registered name (set by the registry; a class attribute gives the default).

    Examples
    --------
    >>> import svgwriter as svg
    >>> class Box:
    ...     def __init__(self, width):
    ...         self.width = width
    >>> @svg.registry.converter(name="box")
    ... class BoxConverter(svg.formats.Converter):
    ...     def reads(self, item):
    ...         return isinstance(item, Box)
    ...     def read(self, item):
    ...         return svg.rect(0, 0, item.width, 10)
    ...     def to(self, document):
    ...         return Box(document.root.width)
    >>> doc = svg.Document(40, 20)
    >>> doc.add(Box(30)).tag, doc.to_object("box").width
    ('rect', 40.0)
    >>> _ = svg.registry.converter.unregister("box")
    """

    name: str = ""

    def to(self, document: Document, **options: Any) -> Any:
        """The object made from *document* (``doc.to_object(name, **options)``).

        Raises
        ------
        TypeError
            If the converter only reads objects.
        """
        from . import CONVERTERS

        raise TypeError(f"the {self.name!r} converter only reads objects; "
                        f"converters that make objects: {', '.join(CONVERTERS.writers())}")

    def reads(self, item: object) -> bool:
        """Whether :meth:`read` takes *item*. Defaults to False (the converter only makes objects)."""
        return False

    def draws_on(self, target: object) -> bool:
        """Whether :meth:`draw_on` paints onto *target*. Defaults to False (the converter draws on nothing)."""
        return False

    def draw_on(self, document: Document, target: Any, **options: Any) -> Any:
        """Paint *document* onto *target* (``doc.draw_on(target, **options)``) and return what was drawn.

        Raises
        ------
        TypeError
            If the converter draws on nothing.
        """
        raise TypeError(f"the {self.name!r} converter draws on nothing")

    def read(self, item: Any) -> Element | Document:
        """*item* as an element (added as is) or a document (added as a ``<g>`` holding its ``<svg>``)."""
        raise TypeError(f"the {self.name!r} converter does not read objects")

    @property
    def writable(self) -> bool:
        """Whether the converter makes objects from documents (overrides :meth:`to`)."""
        return type(self).to is not Converter.to

    @property
    def readable(self) -> bool:
        """Whether the converter reads objects (overrides :meth:`read`)."""
        return type(self).read is not Converter.read

    @property
    def drawing(self) -> bool:
        """Whether the converter draws onto targets (overrides :meth:`draw_on`)."""
        return type(self).draw_on is not Converter.draw_on

    def __repr__(self) -> str:
        return f"<{self.name} converter>"


class ConverterPresets(Registry[Converter]):
    """Converters: Python objects in and out of documents, by name.

    Decorate a :class:`~svgwriter.formats.Converter` subclass (bare, or with ``name=`` and ``replace=``; the name
    defaults to its ``name`` attribute, else the class name in lower case); the registry keeps one instance
    and the decorator returns the class. ``doc.to_object(name, **options)`` calls its
    :meth:`~svgwriter.formats.Converter.to`; ``doc.add(obj)`` and ``svg.Document.from_object(obj)`` ask each
    converter whether it :meth:`~svgwriter.formats.Converter.reads` the object, and ``doc.draw_on(target)`` whether
    it :meth:`~svgwriter.formats.Converter.draws_on` the target, yours first (newest first), then the built-in ones
    in order. Built in: ``map`` (osmnx street graphs and geopandas data with a CRS in, as maps), ``graph``
    (networkx, igraph and rustworkx graphs in), ``numpy`` (RGBA array out,
    pixel arrays in), ``matplotlib`` (draws onto axes and figures as artists; figures in), ``pil``
    (``PIL.Image`` out and in), ``skia`` (``skia.Picture`` out; draws onto a ``skia.Canvas``;
    ``skia.Picture`` and ``skia.Path`` in) and ``ipython``
    (objects with ``_repr_svg_``, ``_repr_png_`` or ``_repr_jpeg_`` in). Packages add converters through
    the ``svgwriter.converter`` entry-point group.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.registry.converter.list()
    ['map', 'graph', 'numpy', 'matplotlib', 'pil', 'skia', 'shapely', 'ipython']
    >>> svg.Document(4, 2).to_object("numpy").shape
    (2, 4, 4)
    """

    @overload
    def register(self, item: K, /, *, name: str | None = None, replace: bool = False) -> K: ...

    @overload
    def register(self, /, *, name: str | None = None, replace: bool = False) -> Callable[[K], K]: ...

    def register(self, item: Any = None, /, *, name: str | None = None, replace: bool = False) -> Any:
        def decorate(entry: Any) -> Any:
            Registry.register(self, entry, name=name, replace=replace)
            return entry

        return decorate if item is None else decorate(item)

    __call__ = register

    def _name_of(self, item: object) -> str:
        label = getattr(item, "name", None)
        if isinstance(label, str) and label:
            return label
        if isinstance(item, type):
            return item.__name__.lower()
        raise TypeError(f"converter {item!r} has no name; pass name=")

    def _prepare(self, name: str, item: Any) -> Converter:
        converter = item() if isinstance(item, type) and issubclass(item, Converter) else item
        if not isinstance(converter, Converter):
            raise TypeError(f"converter {name!r} must be an svg.formats.Converter subclass or instance")
        converter.name = name
        return converter

    def writers(self) -> builtins.list[str]:
        """The names of the converters that make objects (``doc.to_object(name)``)."""
        return [name for name in self.list() if self.get(name).writable]

    def drawers(self) -> builtins.list[str]:
        """The names of the converters that draw onto targets (``doc.draw_on(target)``)."""
        return [name for name in self.list() if self.get(name).drawing]

    def _ordered(self) -> Iterator[Converter]:
        """Every converter, yours newest first, then the built-in ones in order."""
        names = self._names(plugins=True)
        ordered = [*reversed([label for label in names if label not in self.builtins]),
                   *(label for label in names if label in self.builtins)]
        for label in ordered:
            converter = self.user.get(label, self.builtins.get(label))
            if converter is not None:
                yield converter

    def reader(self, item: object) -> Converter | None:
        """The first converter that reads *item*: yours newest first, then the built-in ones in order."""
        return next((c for c in self._ordered() if c.readable and c.reads(item)), None)

    def drawer(self, target: object) -> Converter | None:
        """The first converter that draws onto *target*: yours newest first, then the built-in ones in order."""
        return next((c for c in self._ordered() if c.drawing and c.draws_on(target)), None)
