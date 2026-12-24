"""
Cached element boxes: ``bbox``, ``local_bbox``, ``visual_bbox`` and ``exact_bbox`` are properties that
remember their value until anything changes.

Each element keeps its boxes with the tree generation (:mod:`._generation`) and the context outside the tree
that measuring reads (the active theme and the static-fonts switch), as layout stamps do; a read with the same
generation and context returns the kept box. A box is kept only when computing it changed nothing (a first read
that arranges a layout moves the generation, so the next read keeps it). Inside a layout pass a box is also
reused from the same generation; one measured in the pass is kept apart and reused only in that pass.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

from ._errors import RelativeLengthError
from ._generation import LAYOUT_PASS, generation, shape_generation

if TYPE_CHECKING:
    from ..model.elements.core import Element

__all__ = ["BOXES", "PASS_BOXES", "SHAPE_BOXES", "cached_box", "cached_shape_box", "measured_box", "shape_bounded"]

T = TypeVar("T")

BOXES = "_boxes"
"""The instance field holding an element's kept boxes: ``(generation, theme, static_fonts, {kind: box}, None)``."""
PASS_BOXES = "_pass_boxes"
"""Boxes measured inside a layout pass, kept apart and reused only in that pass: ``(..., pass)``."""
SHAPE_BOXES = "_shape_boxes"
"""The instance field holding a shape's boxes in its own coordinates: ``(shape generation, theme, static_fonts,
{kind: box})``."""
LEAF_TAGS = frozenset({"rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "image", "text"})
"""Tags whose boxes in their own coordinates can rest on their own state alone (see :func:`shape_bounded`)."""

_CONTEXT: list[Any] = []
"""Readers of the layout pass, the active theme and the static-fonts switch, bound on first use."""


def measured_box(box: Any) -> Any:
    """*box* when it measures something; None for None, a missing box or an empty one (:attr:`BBox.empty`).

    Internal measuring keeps None for "nothing here"; this turns the always-present public boxes back into that.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._boxes import measured_box
    >>> measured_box(svg.group().bbox) is None, measured_box(svg.rect(0, 0, 1, 1).bbox)
    (True, BBox(x=0.0, y=0.0, width=1.0, height=1.0))
    """
    return None if box is None or getattr(box, "empty", False) else box


def _context() -> list[Any]:
    if not _CONTEXT:
        from ..model.theme.theme import active_theme
        from ._typography._font_match import STATIC_FONTS

        _CONTEXT.extend((LAYOUT_PASS.get, active_theme, STATIC_FONTS.get))
    return _CONTEXT


def _measure(compute: Callable[[], T]) -> T:
    """*compute*'s box, or None when it rests on a percentage with no viewport to resolve against."""
    try:
        return compute()
    except RelativeLengthError:
        return None  # type: ignore[return-value]


def cached_box(element: Element, kind: str, compute: Callable[[], T]) -> T:
    """*element*'s box of *kind*, kept until the tree or the measuring context changes.

    Parameters
    ----------
    element : Element
        The measured element.
    kind : str
        Which box (``"bbox"``, ``"local"``, ``"visual"``, ``"exact"``).
    compute : callable
        Computes the box when it is not kept.

    Returns
    -------
    object
        The box.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._boxes import cached_box
    >>> calls = []
    >>> dot = svg.circle(0, 0, 1)
    >>> first = cached_box(dot, "test", lambda: calls.append(1) or len(calls))
    >>> cached_box(dot, "test", lambda: calls.append(1) or len(calls)), len(calls)
    (1, 1)
    >>> dot.r = 2
    >>> cached_box(dot, "test", lambda: calls.append(1) or len(calls))
    2
    """
    layout, theme, static = _context()
    marker, active, fonts, open_pass = generation(), theme(), static(), layout()
    fields = element.__dict__
    for field in (BOXES, PASS_BOXES) if open_pass is not None else (BOXES,):
        kept = fields.get(field)
        if (kept is not None and kept[0] is marker and kept[1] is active and kept[2] is fonts
                and (field == BOXES or kept[4] is open_pass) and kind in kept[3]):
            return kept[3][kind]  # type: ignore[no-any-return]
    value = _measure(compute)
    if generation() is marker:
        field = BOXES if open_pass is None else PASS_BOXES
        kept = fields.get(field)
        if (kept is not None and kept[0] is marker and kept[1] is active and kept[2] is fonts
                and (field == BOXES or kept[4] is open_pass)):
            kept[3][kind] = value
        else:
            fields[field] = (marker, active, fonts, {kind: value}, open_pass)
    return value


def shape_bounded(element: Element) -> bool:
    """Whether *element*'s boxes in its own coordinates rest only on what the shape generation tracks.

    That holds for the built-in shapes, images and texts (a text without ``<textPath>`` or transformable
    content): their own attributes and children, their ancestors' styles, the style sheets, and the markers and
    filters they name, but no other element's transform. Classes that measure themselves differently do not count.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._boxes import shape_bounded
    >>> shape_bounded(svg.rect(0, 0, 1, 1)), shape_bounded(svg.group()), shape_bounded(svg.text("a"))
    (True, False, True)
    """
    if element.tag not in LEAF_TAGS or not _measured_plainly(type(element)):
        return False
    if element.tag != "text":
        return True
    return not any(node.tag == "textPath" or hasattr(type(node), "_transform_attribute")
                   for node in element.iter() if node is not element)


def cached_shape_box(element: Element, kind: str, compute: Callable[[], T]) -> T:
    """*element*'s box of *kind* in its own coordinates, kept until anything but a move changes.

    For elements :func:`shape_bounded` accepts: moving elements (their transforms) and arranging layouts leave
    the shape generation alone, so a shape keeps its own box while the layouts around it place things.

    Parameters
    ----------
    element : Element
        A shape that :func:`shape_bounded` accepts.
    kind : str
        Which box.
    compute : callable
        Computes the box when it is not kept.

    Returns
    -------
    object
        The box.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._boxes import cached_shape_box
    >>> calls = []
    >>> dot = svg.circle(0, 0, 1)
    >>> first = cached_shape_box(dot, "test", lambda: calls.append(1) or len(calls))
    >>> _ = dot.translate(4, 0)
    >>> cached_shape_box(dot, "test", lambda: calls.append(1) or len(calls)), len(calls)
    (1, 1)
    >>> dot.r = 2
    >>> cached_shape_box(dot, "test", lambda: calls.append(1) or len(calls))
    2
    """
    _, theme, static = _context()
    marker, active, fonts = shape_generation(), theme(), static()
    fields = element.__dict__
    kept = fields.get(SHAPE_BOXES)
    if kept is not None and kept[0] is marker and kept[1] is active and kept[2] is fonts:
        boxes = kept[3]
        if kind in boxes:
            return boxes[kind]  # type: ignore[no-any-return]
    value = _measure(compute)
    if shape_generation() is marker:
        kept = fields.get(SHAPE_BOXES)
        if kept is not None and kept[0] is marker and kept[1] is active and kept[2] is fonts:
            kept[3][kind] = value
        else:
            fields[SHAPE_BOXES] = (marker, active, fonts, {kind: value})
    return value


_PLAIN: dict[type, bool] = {}
"""Whether each class measures itself with the built-in shape, image and text methods."""


def _measured_plainly(cls: type) -> bool:
    """Whether *cls* computes its own and its visual box with svgwriter's element methods, unchanged."""
    known = _PLAIN.get(cls)
    if known is None:
        local, visual = getattr(cls, "_local_bbox", None), getattr(cls, "_visual_bbox", None)
        known = _PLAIN[cls] = (getattr(local, "__module__", "").startswith("svgwriter.model.elements.")
                               and getattr(visual, "__module__", "") == "svgwriter.model.elements._behavior._convert")
    return known
