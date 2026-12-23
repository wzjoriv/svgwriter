"""
Silhouettes: the area a drawing paints, its fills and strokes merged, with its edges turned one way.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._internal._backend import lazy_backend
from ..model.elements import Element, GraphicsContainer, PathOperand
from ..model.pathdata.data import PathData
from ..model.units.lengths import Length
from ._constants import CAPS, JOINS, SILHOUETTE_HIDDEN
from ._skia import geometry_data, to_skia
from .boolean import simplify, union
from .offset import _area, _contours, _reversed, _to_data

if TYPE_CHECKING:
    import skia as sk

    from ..types import Geometry
else:
    sk = lazy_backend(globals(), "path geometry")

__all__ = ["silhouette"]


def silhouette(item: Element | Geometry, *, holes: bool = True) -> PathData:
    """The area *item* paints: every fill and stroke in it merged into one outline.

    A group gives the union of what its shapes paint, each stroke as the area it covers with its caps and
    joins, in the group's coordinates; shapes that are hidden (``display="none"``, ``visibility="hidden"``)
    or paint nothing are left out. The edges come out turned one way: outer edges run clockwise on screen
    and the edges of holes counter-clockwise, so :func:`offset` with a positive distance grows the whole
    area (a sticker's cut line) and a negative one shrinks it.

    Parameters
    ----------
    item : Element, PathData or str
        A shape, text, group or any element that paints, or path data (its filled area).
    holes : bool, optional
        Keep the holes. Defaults to True; False keeps only the outer edges, filling every hole and what
        lies in it, as the backing behind a die-cut sticker.

    Returns
    -------
    PathData
        The outline as lines, quadratics and cubics; empty when *item* paints nothing.

    See Also
    --------
    offset : Grow or shrink the silhouette.
    union : Merge outlines.
    stroked : The area one stroke covers.

    Examples
    --------
    >>> import svgwriter as svg
    >>> ring = svg.circle(0, 0, 10, fill="none", stroke="black", stroke_width=4)
    >>> face = svg.group(ring, svg.circle(0, 0, 3, fill="red"))
    >>> svg.ops.silhouette(face).bbox
    BBox(x=-12.0, y=-12.0, width=24.0, height=24.0)
    >>> len(svg.ops.silhouette(face, holes=False).subpaths()), len(svg.ops.silhouette(face).subpaths())
    (1, 3)
    >>> str(svg.ops.offset(svg.ops.silhouette("M0 0 V10 H10 V0 Z"), 2))
    'M-2 -2 L12 -2 L12 12 L-2 12 Z'
    """
    parts = _painted(item) if isinstance(item, Element) else [geometry_data(item)[0]]
    parts = [part for part in parts if len(part)]
    if not parts:
        return PathData()
    merged = union(*parts) if len(parts) > 1 else simplify(parts[0])
    return _turned(merged, holes)


def _painted(element: Element) -> list[PathData]:
    """The outlines *element* paints in its parent's coordinates: fills as they are, strokes as areas."""
    if element.computed("display") == "none" or element.computed("visibility") in SILHOUETTE_HIDDEN:
        return []
    if isinstance(element, GraphicsContainer):
        parts = [part for child in element if isinstance(child, Element) for part in _painted(child)]
        return [part.transformed(element.matrix) for part in parts] if not element.matrix.is_identity else parts
    if not isinstance(element, PathOperand):
        return []
    outline = element.outline()
    parts = [outline] if _paints(element, "fill", "black") else []
    if _paints(element, "stroke", None):
        from .measure import stroked

        width = Length.from_string(element.computed("stroke-width") or 1).to_user_units()
        cap, join = str(element.computed("stroke-linecap")), str(element.computed("stroke-linejoin"))
        parts.append(stroked(outline, width, cap=cap if cap in CAPS else "butt",
                             join=join if join in JOINS else "miter"))
    return parts


def _paints(element: Element, name: str, default: str | None) -> bool:
    value = element.computed(name)
    value = default if value is None else str(value)
    return value is not None and value != "none"


def _turned(data: PathData, holes: bool) -> PathData:
    """*data*'s closed contours with outer edges clockwise and holes counter-clockwise; without *holes* only
    the outer edges of the outermost contours."""
    contours = [segments for segments, closed in _contours(data) if closed]
    paths = [to_skia(_to_data(segments, True)) for segments in contours]
    turned = PathData()
    for index, segments in enumerate(contours):
        x, y = segments[0][0]
        depth = sum(path.contains(x, y) for other, path in enumerate(paths) if other != index)
        if depth and not holes:
            continue
        if (_area(segments) >= 0) != (depth % 2 == 0):
            segments = _reversed(segments)
        turned += _to_data(segments, True)
    return turned


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
