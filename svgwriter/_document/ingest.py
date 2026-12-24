"""
Turning figures, ``_repr_svg_`` objects and other documents into elements for ``Document.add``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, TypeVar

from .._internal._constants import ROLE_CLASS_PREFIX, SCOPE_CLASS_PREFIX, SCOPE_SCHEME_KEY, SCOPE_THEME_KEY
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
    (svgwriter's own protocol) is called and its result ingested; documents become a copy of their ``<svg>`` in a
    ``<g>``, with their theme's role styles written onto the elements so each keeps its own look; anything else goes to the first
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
        return _nested(_themed_root(item))
    if isinstance(item, str):
        raise TypeError("add() takes elements, not strings; parse markup first: doc.add(svg.io.parse('<rect .../>'))")
    converter = CONVERTERS.reader(item)
    if converter is None:
        raise TypeError(not_drawable(item))
    result = converter.read(item)
    if isinstance(result, Document):
        result = result.root
    if isinstance(result, Svg):
        return _nested(result)
    if not isinstance(result, Element):
        raise TypeError(f"the {converter.name!r} converter read {type(item).__name__} as "
                        f"{type(result).__name__}, not an element or document")
    return result


def to_elements(items: Any) -> list[Any]:
    """One drawable or an iterable of drawables (``doc += [a, b]``) as a list of elements, each through :func:`to_element`."""
    from .._internal._presets import CONVERTERS
    from ..document import Document

    if (isinstance(items, (Element, Document, str)) or hasattr(type(items), "__svgwriter__")
            or CONVERTERS.reader(items) is not None):
        return [to_element(items)]
    try:
        flat = list(items)
    except TypeError:
        raise TypeError(not_drawable(items)) from None
    return [to_element(item) for item in flat]


def not_drawable(item: object, method: str = "add") -> str:
    """The message for an object nothing can draw: what *method* takes, and the two ways to make *item* drawable.

    Examples
    --------
    >>> from svgwriter._document.ingest import not_drawable
    >>> print(not_drawable(3.5))
    cannot draw float objects: add() takes elements, documents, objects with an __svgwriter__() method and \
anything a converter in svg.registry.converter reads; give float an __svgwriter__() method returning an element, \
or register a converter for it
    """
    name = type(item).__name__
    return (f"cannot draw {name} objects: {method}() takes elements, documents, objects with an __svgwriter__() method and "
            f"anything a converter in svg.registry.converter reads; give {name} an __svgwriter__() method returning "
            "an element, or register a converter for it")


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
            raise TypeError(not_drawable(item, "from_object"))
        result = converter.read(item)
        if isinstance(result, Document):
            return result
        if isinstance(result, Svg):
            return Document(root=result)
        element = result
    document = Document()
    document.add(element)
    return document.fit_to_content()


def _sized_root(document: Any) -> Svg:
    """A copy of *document*'s root with a ``width`` and ``height``, so it nests at its page size.

    An auto-sized document is fitted to its content; a root with only a ``viewBox`` takes its size.
    """
    from ..document import Document

    root = document.root.clone()
    copy = Document(root=root)
    if copy.auto_size:
        copy.fit_to_content()
    elif (root.get("width") is None or root.get("height") is None) and root.view_box is not None:
        box = root.view_box
        root.update(width=root.get("width") or box.width, height=root.get("height") or box.height)
    return root


def _themed_root(document: Any) -> Svg:
    """A sized copy of *document*'s root with its theme's role styles inlined, so it keeps them when nested.

    Its theme scopes are inlined the same way, and the copy no longer opens them.

    A theme sheet is document-wide CSS: nested as it is, its rules would restyle the outer document's roles,
    and the outer sheet would restyle the copy's. So the copy's sheet is folded into the ``style`` of each
    element with a role (its own ``style`` still wins), and the ``role-`` classes and the sheet are dropped.
    """
    from ..model.attributes.cascade import css_declarations
    from ..model.attributes.rules import parse_css
    from ..model.elements.structure import StyleTag
    from ..model.theme.sheet import STYLE_ID, applied

    scheme = document.color_scheme
    if scheme == "auto":
        scheme = "light"
    with applied(document.theme, document.root, scheme):
        root = _sized_root(document)
    sheet = root.get_element_by_id(STYLE_ID)
    if not isinstance(sheet, StyleTag) or sheet.parent is None:
        return root
    rules = parse_css(sheet.css)
    sheet.parent.remove(sheet)
    for element in root.iter():
        for key in (SCOPE_THEME_KEY, SCOPE_SCHEME_KEY):
            element.attributes.pop(key, None)
        classes = str(element.attributes.get("class", "")).split()
        if not any(name.startswith(ROLE_CLASS_PREFIX) for name in classes):
            continue
        style = element.style
        for name, value in css_declarations(element, rules).items():
            if name not in style:
                style[name] = value
        element.style = style
        kept = [name for name in classes if not name.startswith((ROLE_CLASS_PREFIX, SCOPE_CLASS_PREFIX))]
        if kept:
            element.attributes["class"] = " ".join(kept)
        else:
            element.attributes.pop("class", None)
    return root


def _nested(root: Element) -> Element:
    for key in ("version", "baseProfile"):
        root.attributes.pop(key, None)
    return Group(root)
