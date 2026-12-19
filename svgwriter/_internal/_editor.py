"""
What drawing editors keep in an SVG tree: layers, object names (``inkscape:label``) and guides
(``<sodipodi:guide>`` inside ``<sodipodi:namedview>``), stored as Inkscape stores them.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from ._constants import (
    GUIDE_COLOR,
    GUIDE_LOCKED,
    GUIDE_ORIENTATION,
    GUIDE_POSITION,
    GUIDE_PRECISION,
    GUIDE_TAG,
    HALF_TURN,
    INKSCAPE_LABEL,
    NAMEDVIEW_TAG,
    SODIPODI_NS,
    XML_FALSE,
    XML_TRUE,
)
from ._numbers import format_number

if TYPE_CHECKING:
    from .._document.guides import Guide
    from ..model.elements.core import Element
    from ..model.elements.structure import Layer

__all__ = ["by_label", "guides", "layers", "namedview", "set_guides"]


def layers(root: Element) -> dict[str, Layer]:
    """Every layer and sublayer under *root*, in document order, by label.

    Parameters
    ----------
    root : Element
        Where to look, usually a document's ``<svg>``.

    Returns
    -------
    dict of str to Layer
        Layers by ``inkscape:label`` (their id when unlabeled); when two share a
        label, the first one is kept.

    Examples
    --------
    >>> import svgwriter as svg
    >>> root = svg.svg(svg.Layer(label="Back"), svg.Layer(label="Front"))
    >>> list(layers(root))
    ['Back', 'Front']
    """
    from ..model.elements.structure import Layer

    found: dict[str, Layer] = {}
    for element in root.iter("g"):
        if isinstance(element, Layer):
            found.setdefault(element.label or element.id or "", element)  # type: ignore[arg-type]
    return found


def by_label(root: Element, label: str) -> Element | None:
    """The element named *label* (``inkscape:label``, an editor's object name) under *root*, if exactly one has it.

    Parameters
    ----------
    root : Element
        Where to look.
    label : str
        The readable name.

    Returns
    -------
    Element or None
        The element, or None when no element has that label.

    Raises
    ------
    KeyError
        If several elements share the label.

    Examples
    --------
    >>> import svgwriter as svg
    >>> root = svg.svg(svg.rect(0, 0, 1, 1, inkscape_label="Logo"))
    >>> by_label(root, "Logo").tag
    'rect'
    """
    matches = [element for element in root.iter() if element.attributes.get(INKSCAPE_LABEL) == label]
    if len(matches) > 1:
        raise KeyError(f"{len(matches)} elements are labelled {label!r}; give them ids to tell them apart")
    return matches[0] if matches else None


def _frame(root: Element) -> tuple[float, float, float]:
    """The viewBox x, y and height that Inkscape measures guides against."""
    box = root.attributes.get("viewBox")
    if box is not None:
        values = [float(v) for v in str(box.svg_value() if hasattr(box, "svg_value") else box).replace(",", " ").split()]
        return values[0], values[1], values[3]
    height = root.attributes.get("height")
    number = getattr(height, "value", height)
    return 0.0, 0.0, float(number) if number is not None else 0.0


def namedview(root: Element, *, create: bool = False) -> Element | None:
    """The ``<sodipodi:namedview>`` holding Inkscape's view settings and guides.

    Parameters
    ----------
    root : Element
        A document's ``<svg>``.
    create : bool, optional
        Add an empty one when there is none. Defaults to False.

    Returns
    -------
    Element or None
        The element, or None when there is none and `create` is False.

    Examples
    --------
    >>> import svgwriter as svg
    >>> root = svg.svg()
    >>> from svgwriter.formats.inkscape import namedview
    >>> namedview(root) is None, namedview(root, create=True).tag
    (True, 'namedview')
    """
    from ..model.elements.core import UnknownElement

    for child in root.children:
        if isinstance(child, UnknownElement) and child.tag == NAMEDVIEW_TAG and child.namespace == SODIPODI_NS:
            return child
    if not create:
        return None
    view = UnknownElement(NAMEDVIEW_TAG, namespace=SODIPODI_NS)
    view.parent = root
    root.children.insert(0, view)
    return view


def guides(root: Element) -> list[Guide]:
    """The guides stored in a document's ``<sodipodi:namedview>``.

    Parameters
    ----------
    root : Element
        A document's ``<svg>``.

    Returns
    -------
    list of Guide
        In file order, in user units with y pointing down.

    Examples
    --------
    >>> import svgwriter as svg
    >>> root = svg.svg(view_box="0 0 100 50")
    >>> set_guides(root, [svg.Guide.horizontal(10)])
    >>> guides(root)[0].y
    10.0
    """
    from .._document.guides import Guide
    from ..model.elements.core import Element

    view = namedview(root)
    if view is None:
        return []
    left, top, height = _frame(root)
    found = []
    for child in view.children:
        if not isinstance(child, Element) or child.tag != GUIDE_TAG:
            continue
        attributes = child.attributes
        x, y = (float(v) for v in str(attributes.get(GUIDE_POSITION, "0,0")).split(","))
        nx, ny = (float(v) for v in str(attributes.get(GUIDE_ORIENTATION, "0,1")).split(","))
        angle = math.degrees(math.atan2(nx, ny)) % HALF_TURN
        color = attributes.get(GUIDE_COLOR)
        found.append(Guide(x + left, top + height - y, angle, child.label, None if color is None else str(color),
                           str(attributes.get(GUIDE_LOCKED, XML_FALSE)).lower() == XML_TRUE))
    return found


def set_guides(root: Element, lines: list[Guide]) -> None:
    """Replace the guides stored in a document's ``<sodipodi:namedview>``.

    Parameters
    ----------
    root : Element
        A document's ``<svg>``; a ``<sodipodi:namedview>`` is added if needed.
    lines : list of Guide
        The new guides.

    Examples
    --------
    >>> import svgwriter as svg
    >>> root = svg.svg(view_box="0 0 100 50")
    >>> set_guides(root, [svg.Guide.vertical(30)])
    >>> namedview(root).children[0].attributes["position"]
    '30,50'
    """
    from ..model.elements.core import Element, UnknownElement

    view = namedview(root, create=True)
    assert view is not None
    view.children = [child for child in view.children if not (isinstance(child, Element) and child.tag == GUIDE_TAG)]
    left, top, height = _frame(root)
    for line in lines:
        radians = math.radians(line.angle)
        guide = UnknownElement(GUIDE_TAG, namespace=SODIPODI_NS)
        guide.attributes.update({
            GUIDE_POSITION: f"{_text(line.x - left)},{_text(top + height - line.y)}",
            GUIDE_ORIENTATION: f"{_text(math.sin(radians))},{_text(math.cos(radians))}",
            GUIDE_LOCKED: XML_TRUE if line.locked else XML_FALSE,
        })
        if line.label is not None:
            guide.attributes[INKSCAPE_LABEL] = line.label
        if line.color is not None:
            guide.attributes[GUIDE_COLOR] = line.color
        guide.parent = view
        view.children.append(guide)


def _text(value: float) -> str:
    return format_number(value, GUIDE_PRECISION)
