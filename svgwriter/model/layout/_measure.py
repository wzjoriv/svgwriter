"""
Measuring, moving and stretching the children of a layout group.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any

from ..._internal._boxes import measured_box
from ..._internal._constants import DEFAULT_FONT_SIZE
from ..._internal._typography._fonts import font_size, font_weight, resolve_font
from ..._internal._visual import filter_box, painted_box
from ..elements import Transformable
from ..elements.core import Element
from ..pathdata.data import BBox
from ..transform.matrix import Matrix
from ._constants import RESIZABLE_TAGS, TOLERANCE, VISUAL

if TYPE_CHECKING:
    from ...types import SizingMode

__all__ = ["measuring", "move", "release", "resizable", "resize", "text_box"]

ASSIGNED = "_layout_assigned"
SIDES = ("width", "height")
_TEXT_BOXES: ContextVar[dict[int, tuple[Element, BBox | None]] | None] = ContextVar(
    "svgwriter_text_boxes", default=None)


@contextmanager
def measuring() -> Generator[None, None, None]:
    """Measure each text once for the block, a layout pass in which no text changes (joins an open block).

    Yields
    ------
    None

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._measure import measuring, text_box
    >>> label = svg.text("7", font_size=20)
    >>> with measuring():
    ...     text_box(label) is text_box(label)
    True
    """
    if _TEXT_BOXES.get() is not None:
        yield
        return
    token = _TEXT_BOXES.set({})
    try:
        yield
    finally:
        _TEXT_BOXES.reset(token)


def _transformed(box: BBox, matrix: Matrix) -> BBox:
    if matrix.is_identity:
        return box
    corners = ((box.x, box.y), (box.x + box.width, box.y), (box.x, box.y + box.height),
               (box.x + box.width, box.y + box.height))
    return BBox.from_points(matrix.map(*corner) for corner in corners)


def text_box(text: Element) -> BBox | None:
    """The line box of a ``<text>`` in local coordinates: advances across, ascent to descent down.

    Unlike the tight glyph box, it does not depend on which letters are set, so ``"7"`` and ``"-"``
    labels of one size line up and take the same height.

    Parameters
    ----------
    text : Element
        A ``<text>`` element.

    Returns
    -------
    BBox or None
        The box, or None for empty text.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._measure import text_box
    >>> text_box(svg.text("7", font_size=20)).height == text_box(svg.text("-", font_size=20)).height
    True
    """
    cache = _TEXT_BOXES.get()
    if cache is None:
        return _text_box(text)
    known = cache.get(id(text))
    if known is None or known[0] is not text:
        known = cache[id(text)] = (text, _text_box(text))
    return known[1]


def _text_box(text: Element) -> BBox | None:
    from ..._internal._typography._variations import run_axes
    from ..theme.plain import text_family

    boxes = text.glyph_boxes()  # type: ignore[attr-defined]
    if not boxes:
        return None
    metrics: dict[int, tuple[float, float]] = {}
    left = top = float("inf")
    right = bottom = float("-inf")
    for glyph in boxes:
        source = glyph.source if glyph.source is not None else text
        if id(source) not in metrics:
            size = font_size(source.computed("font-size", DEFAULT_FONT_SIZE))
            font = resolve_font(text_family(source), size,
                                font_weight(source.computed("font-weight", "normal")),
                                str(source.computed("font-style", "")) in ("italic", "oblique"), run_axes(source, size))
            measured = font.getMetrics()
            metrics[id(source)] = (-measured.fAscent, measured.fDescent)
        ascent, descent = metrics[id(source)]
        left, right = min(left, glyph.x), max(right, glyph.x + glyph.advance)
        top, bottom = min(top, glyph.y - ascent), max(bottom, glyph.y + descent)
    return BBox(left, top, right - left, bottom - top)


def _child_bbox(child: Element, measure: SizingMode = VISUAL) -> BBox | None:
    """The box a layout gives *child*, in the group's coordinates.

    Text counts by its line box (:func:`text_box`), everything else by its
    :attr:`~svgwriter.model.elements.Transformable.bbox`; a nested ``<svg>`` by its viewport (``x``, ``y``,
    ``width``, ``height``), which also clips what it paints. With *measure* ``"visual"`` the box also takes in
    what paints outside the geometry (stroke, markers, filter effects such as shadows and glows),
    like :attr:`~svgwriter.model.elements.Convertible.visual_bbox`. A layout group with a box
    or a fixed width or height counts by its own box on those axes, so its children's effects paint
    outside it without taking room.

    Parameters
    ----------
    child : Element
        A child of a layout group.
    measure : {"visual", "geometry"}, optional
        ``"visual"`` counts the stroke, markers and filter effects; ``"geometry"`` counts the
        geometry alone. Defaults to ``"visual"``.

    Returns
    -------
    BBox or None
        The box, or None for children without extent (animations, titles), which the layout skips.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._measure import _child_bbox
    >>> _child_bbox(svg.rect(0, 0, 4, 2).translate(1, 1)), _child_bbox(svg.Title("x"))
    (BBox(x=1.0, y=1.0, width=4.0, height=2.0), None)
    >>> ringed = svg.rect(0, 0, 4, 2, stroke="black", stroke_width=2)
    >>> _child_bbox(ringed), _child_bbox(ringed, "geometry")
    (BBox(x=-1.0, y=-1.0, width=6.0, height=4.0), BBox(x=0.0, y=0.0, width=4.0, height=2.0))
    >>> _child_bbox(svg.group(svg.Svg(x=2, width=8, height=6))[0])
    BBox(x=2.0, y=0.0, width=8.0, height=6.0)
    """
    if child.tag == "svg":
        return measured_box(child.bbox)  # type: ignore[attr-defined]
    if not isinstance(child, Transformable):
        return None
    if child.tag == "text":
        box = text_box(child)
        if box is not None and measure == VISUAL:
            box = filter_box(child, box, painted_box(child, box))
        return None if box is None else _transformed(box, child.matrix)
    if measure != VISUAL:
        return measured_box(child.bbox)  # type: ignore[attr-defined]
    return measured_box(child.layout_bbox)  # type: ignore[attr-defined]


def move(child: Element, box: BBox, x: float, y: float) -> None:
    """Translate *child*, measured at *box*, so the box's top-left corner lands on ``(x, y)``.

    A nested ``<svg>``, which takes no transform in SVG 1.1, moves by its ``x`` and ``y``.

    Parameters
    ----------
    child : Element
        A transformable child.
    box : BBox
        Its current :func:`_child_bbox`.
    x, y : float
        The target corner in the group's coordinates.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._measure import move
    >>> r = svg.rect(0, 0, 4, 2)
    >>> move(r, r.bbox, 5, 6)
    >>> r.bbox
    BBox(x=5.0, y=6.0, width=4.0, height=2.0)
    >>> view = svg.group(svg.Svg(width=4, height=2))[0]
    >>> move(view, view.bbox, 5, 6)
    >>> view.bbox
    BBox(x=5.0, y=6.0, width=4.0, height=2.0)
    """
    dx, dy = x - box.x, y - box.y
    if abs(dx) <= TOLERANCE and abs(dy) <= TOLERANCE:
        return
    if child.tag == "svg":
        child.update(x=_number(box.x + dx), y=_number(box.y + dy))
    else:
        child.translate(dx, dy)  # type: ignore[attr-defined]


def _number(value: float) -> float | int:
    """*value* as an int when whole, so positions write without a trailing ``.0``."""
    rounded = round(value, 9)
    return int(rounded) if rounded == int(rounded) else rounded


def resizable(child: Element) -> bool:
    """Whether a layout can stretch *child*: rects, images and layout groups.

    Parameters
    ----------
    child : Element
        A child of a layout group.

    Returns
    -------
    bool
        True when stretching sets its size.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._measure import resizable
    >>> resizable(svg.rect(0, 0, 1, 1)), resizable(svg.circle(0, 0, 1))
    (True, False)
    """
    return child.tag in RESIZABLE_TAGS or hasattr(child, "_stretch")


def release(child: Element) -> None:
    """Undo an earlier stretch so *child* is measured at its own size.

    A size the user changed since the stretch is kept as the new natural size.

    Parameters
    ----------
    child : Element
        A child of a layout group.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._measure import release, resize
    >>> r = svg.rect(0, 0, 4, 2)
    >>> resize(r, r.bbox, 10, None)
    >>> release(r)
    >>> r.get("width")
    4
    """
    if hasattr(child, "_stretch"):
        child._stretch = (None, None)
        return
    assigned: dict[str, tuple[Any, float]] | None = child.__dict__.pop(ASSIGNED, None)
    for key, (natural, value) in (assigned or {}).items():
        if child.attributes.get(key) == value:
            child.attributes[key] = natural


def resize(child: Element, box: BBox, width: float | None, height: float | None) -> None:
    """Stretch a :func:`resizable` *child*, measured at *box*, to *width* and/or *height* in group units.

    When *box* is larger than the child's geometry (a visual box with stroke or shadow), the
    geometry stretches so the whole box takes the new size.

    Parameters
    ----------
    child : Element
        A resizable child.
    box : BBox
        Its current :func:`_child_bbox`.
    width, height : float or None
        The new size along each axis; None leaves that axis alone.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._measure import resize
    >>> r = svg.rect(0, 0, 4, 2).scale(2, about="top_left")
    >>> resize(r, r.bbox, 20, None)
    >>> r.get("width"), r.bbox.width
    (10.0, 20.0)
    """
    geometry = child.bbox or box  # type: ignore[attr-defined]
    margins = (box.width - geometry.width, box.height - geometry.height)
    width = None if width is None else max(width - margins[0], 0.0)
    height = None if height is None else max(height - margins[1], 0.0)
    if hasattr(child, "_stretch"):
        child._stretch = (width, height)
        return
    local = child.local_bbox  # type: ignore[attr-defined]
    if local.empty:
        return
    assigned = dict(child.__dict__.get(ASSIGNED, {}))
    for key, target, measured, own in zip(SIDES, (width, height), (geometry.width, geometry.height),
                                          (local.width, local.height), strict=True):
        if target is None:
            continue
        value = target * own / measured if measured > TOLERANCE else target
        assigned.setdefault(key, (child.attributes.get(key), value))
        assigned[key] = (assigned[key][0], value)
        child.attributes[key] = value
    object.__setattr__(child, ASSIGNED, assigned)
