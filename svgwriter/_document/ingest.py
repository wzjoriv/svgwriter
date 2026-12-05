"""
Turning figures, ``_repr_svg_`` objects and other documents into elements for ``Document.add``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, TypeVar

from ..model.elements.core import Element
from ..model.elements.structure import Group, Svg

if TYPE_CHECKING:
    pass


E = TypeVar("E", bound=Element)


class SupportsSVG(Protocol):
    """Anything with a ``_repr_svg_`` (the IPython display protocol).

    Plots, diagrams and formulas from other libraries usually qualify, and can
    be passed to :meth:`Document.add`.

    See Also
    --------
    Document.add : Accepts these objects.

    Examples
    --------
    >>> import svgwriter as svg
    >>> class Dot:
    ...     def _repr_svg_(self):
    ...         return '<svg xmlns="http://www.w3.org/2000/svg"><circle r="1"/></svg>'
    >>> doc = svg.Document(10, 10)
    >>> doc.add(Dot()) is not None
    True
    >>> "<circle" in str(doc)
    True
    """

    def _repr_svg_(self) -> str | None: ...


def to_element(item: Any) -> Any:
    """Turn anything :meth:`Document.add` accepts into an element.

    In order: elements pass through, except definitions with a picture (filters, gradients, patterns,
    markers: ``doc.add`` draws a sample using them, ``doc.define`` adds them undrawn); ``__svgwriter__()``
    (svgwriter's own protocol) is called and its result ingested; documents become a copy of their ``<svg>`` in a ``<g>``; anything else goes to the first
    converter in ``svg.registry.converter`` that reads it (graphs, numpy arrays, matplotlib figures, PIL
    images, skia pictures and paths, ``_repr_svg_`` / ``_repr_png_`` objects, and yours), whose ``<svg>``
    results are nested in a ``<g>``.
    """
    from .._internal._presets import CONVERTERS
    from ..document import Document

    if isinstance(item, Element) and not hasattr(type(item), "__svgwriter__"):
        return item
    if hasattr(type(item), "__svgwriter__"):
        result = item.__svgwriter__()
        if result is None or result is item:
            raise TypeError(f"{type(item).__name__}.__svgwriter__() must return an element, document or drawable")
        return to_element(result)
    if isinstance(item, Document):
        return _nested(_sized_root(item))
    if isinstance(item, str):
        raise TypeError("add() takes elements, not strings; parse markup first: doc.add(svg.parse('<rect .../>'))")
    converter = CONVERTERS.reader(item)
    if converter is None:
        return item
    result = converter.read(item)
    if isinstance(result, Document):
        result = result.root
    if isinstance(result, Svg):
        return _nested(result)
    if not isinstance(result, Element):
        raise TypeError(f"the {converter.name!r} converter read {type(item).__name__} as "
                        f"{type(result).__name__}, not an element or document")
    return result


def from_object(item: Any) -> Any:
    """A new document holding *item* (see :meth:`Document.from_object`)."""
    from .._internal._presets import CONVERTERS
    from ..document import Document

    if isinstance(item, Document):
        return Document(root=item.root.clone())
    if isinstance(item, Element):
        element = item.clone()
    elif hasattr(type(item), "__svgwriter__") or isinstance(item, str):
        element = to_element(item)
    else:
        converter = CONVERTERS.reader(item)
        if converter is None:
            raise TypeError(f"no converter reads {type(item).__name__}; svg.registry.converter adds one")
        result = converter.read(item)
        if isinstance(result, Document):
            return result
        if isinstance(result, Svg):
            return Document(root=result)
        element = result
    document = Document()
    document.add(element)
    return document.fit()


def _sized_root(document: Any) -> Svg:
    """A copy of *document*'s root with a ``width`` and ``height``, so it nests at its page size.

    An auto-sized document is fitted to its content; a root with only a ``viewBox`` takes its size.
    """
    from ..document import Document

    root = document.root.clone()
    copy = Document(root=root)
    if copy.auto_size:
        copy.fit()
    elif (root.get("width") is None or root.get("height") is None) and root.view_box is not None:
        box = root.view_box
        root.update(width=root.get("width") or box.width, height=root.get("height") or box.height)
    return root


def _nested(root: Element) -> Element:
    for key in ("version", "baseProfile"):
        root.attributes.pop(key, None)
    return Group(root)
