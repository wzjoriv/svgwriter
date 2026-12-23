"""
Boolean path operations (union, intersection, difference, xor).
"""

from __future__ import annotations

import enum
import warnings
from typing import TYPE_CHECKING

from .._internal._backend import lazy_backend
from ..model.pathdata.commands import ClosePath
from ..model.pathdata.data import PathData
from ._constants import OPEN_BOOLEAN_WARNING, UNION_TOLERANCE
from ._skia import filled_path, from_skia, geometry_data

if TYPE_CHECKING:
    import skia as sk

    from ..types import Geometry
else:
    sk = lazy_backend(globals(), "path geometry")

__all__ = ["BooleanOperation", "combine", "difference", "intersection", "simplify", "union", "xor"]


def _checked(result: PathData, operands: list[PathData], name: str) -> PathData:
    """*result*, warning when it is empty because an operand is an open path with no area."""
    if not len(result) and any(
        len(piece) > 1 and not isinstance(piece[-1], ClosePath) for data in operands for piece in data.subpaths()
    ):
        warnings.warn(OPEN_BOOLEAN_WARNING.format(name=name), stacklevel=3)
    return result



class BooleanOperation(enum.Enum):
    """How :func:`combine` merges two outlines.

    ``UNION``, ``INTERSECTION``, ``DIFFERENCE``, ``REVERSE_DIFFERENCE`` (what only the
    second outline covers) and ``XOR`` map to skia's path operations.

    Examples
    --------
    >>> from svgwriter.ops import BooleanOperation
    >>> BooleanOperation.XOR.name
    'XOR'
    """

    UNION = "kUnion_PathOp"
    INTERSECTION = "kIntersect_PathOp"
    DIFFERENCE = "kDifference_PathOp"
    REVERSE_DIFFERENCE = "kReverseDifference_PathOp"
    XOR = "kXOR_PathOp"


def combine(first: Geometry, second: Geometry, operation: BooleanOperation) -> PathData:
    """Combine two outlines with a boolean operation.

    The result has no self-intersections; the named helpers :func:`union`,
    :func:`intersection`, :func:`difference` and :func:`xor` call this.
    Boolean operations work on filled areas: an open path counts as closed by
    a straight line, so a lone line or polyline with no area adds nothing.
    When that leaves the result empty a warning says so.

    Parameters
    ----------
    first, second : shape, text, PathData or str
        Outlines in user units; each element's own ``transform`` and
        ``fill-rule`` are honored.
    operation : BooleanOperation
        The operation.

    Returns
    -------
    PathData
        The resulting outline (lines, quadratics and cubics).

    Raises
    ------
    ValueError
        If skia cannot compute the result.

    See Also
    --------
    union : Combine any number of outlines.

    Examples
    --------
    >>> from svgwriter.ops import BooleanOperation, combine
    >>> str(combine("M0 0H10V10H0Z", "M5 0H15V10H5Z", BooleanOperation.UNION))
    'M5 0 L0 0 L0 10 L15 10 L15 0 L5 0 Z'
    """
    a_data, a_evenodd = geometry_data(first)
    b_data, b_evenodd = geometry_data(second)
    a_path, b_path = filled_path(a_data, a_evenodd), filled_path(b_data, b_evenodd)
    if operation is BooleanOperation.UNION:
        result = _united(a_path, b_path)
    else:
        result = sk.Op(a_path, b_path, getattr(sk.PathOp, operation.value))
    if result is None:
        raise ValueError(f"skia could not compute the {operation.name.lower()} of these outlines")
    return _checked(from_skia(result), [a_data, b_data], operation.name.lower())


def union(first: Geometry, *others: Geometry) -> PathData:
    """Area covered by any of the outlines.

    With a single outline this simplifies it. Many outlines merge pairwise in a balanced tree,
    so the cost grows close to linearly with their number.

    Parameters
    ----------
    first : shape, text, PathData or str
        The first outline.
    *others : shape, text, PathData or str
        Further outlines to add.

    Returns
    -------
    PathData
        The merged outline.

    Raises
    ------
    ValueError
        If skia cannot compute the union.

    See Also
    --------
    combine : Apply any boolean operation to two outlines.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops import exact_bbox, union
    >>> merged = union(svg.Rect(0, 0, 10, 10), svg.Rect(5, 0, 10, 10))
    >>> (exact_bbox(merged).width, exact_bbox(merged).height)
    (15.0, 10.0)
    """
    if not others:
        return simplify(first)
    operands = []
    paths = []
    for item in (first, *others):
        data, evenodd = geometry_data(item)
        operands.append(data)
        paths.append(filled_path(data, evenodd))
    while len(paths) > 1:
        merged = [_united(a, b) for a, b in zip(paths[::2], paths[1::2], strict=False)]
        if any(path is None for path in merged):
            raise ValueError("skia could not compute the union of these outlines")
        paths = merged + paths[len(merged) * 2:]
    result = paths[0]
    return _checked(from_skia(result), operands, "union")


def intersection(first: Geometry, second: Geometry) -> PathData:
    """Area covered by both outlines.

    Parameters
    ----------
    first, second : shape, text, PathData or str
        The outlines to intersect.

    Returns
    -------
    PathData
        The overlapping area.

    See Also
    --------
    combine : The general operation behind this function.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops import exact_bbox, intersection
    >>> overlap = intersection(svg.Rect(0, 0, 10, 10), svg.Rect(5, 0, 10, 10))
    >>> exact_bbox(overlap).width
    5.0
    """
    return combine(first, second, BooleanOperation.INTERSECTION)


def difference(first: Geometry, second: Geometry) -> PathData:
    """Area of *first* not covered by *second*.

    Parameters
    ----------
    first, second : shape, text, PathData or str
        The outline to keep and the outline to subtract.

    Returns
    -------
    PathData
        What remains of *first*.

    See Also
    --------
    combine : The general operation behind this function.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops import exact_bbox, difference
    >>> rest = difference(svg.Rect(0, 0, 10, 10), svg.Rect(5, 0, 10, 10))
    >>> exact_bbox(rest).width
    5.0
    """
    return combine(first, second, BooleanOperation.DIFFERENCE)


def xor(first: Geometry, second: Geometry) -> PathData:
    """Area covered by exactly one of the outlines.

    Parameters
    ----------
    first, second : shape, text, PathData or str
        The outlines to compare.

    Returns
    -------
    PathData
        The non-overlapping parts of both outlines.

    See Also
    --------
    combine : The general operation behind this function.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops import contains, xor
    >>> both = xor(svg.Rect(0, 0, 10, 10), svg.Rect(5, 0, 10, 10))
    >>> contains(both, 2, 5), contains(both, 7, 5)
    (True, False)
    """
    return combine(first, second, BooleanOperation.XOR)


def simplify(item: Geometry) -> PathData:
    """Equivalent outline with no self-intersections or overlaps.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to clean up.

    Returns
    -------
    PathData
        An outline that fills the same area.

    Raises
    ------
    ValueError
        If skia cannot simplify the outline.

    See Also
    --------
    union : Merge several outlines.

    Examples
    --------
    >>> from svgwriter.ops import simplify
    >>> str(simplify("M0 0H10V10H0Z"))
    'M0 0 L10 0 L10 10 L0 10 Z'
    """
    data, evenodd = geometry_data(item)
    result = sk.Simplify(filled_path(data, evenodd))
    if result is None:
        raise ValueError("skia could not simplify this outline")
    return from_skia(result)


def _united(first: sk.Path, second: sk.Path) -> sk.Path | None:
    """The union of two skia paths, or None when skia cannot compute it.

    Where two curves only touch, skia's path operation can return part of the answer without an error. A
    union spans the bounds of both operands, so a result that falls short of them is computed again as the
    simplified sum of the operands turned to the nonzero rule, and that is kept when it spans them.
    """
    result = sk.Op(first, second, sk.PathOp.kUnion_PathOp)
    if result is not None and _spans(result, first, second):
        return result
    summed = sk.Path()
    for path in (first, second):
        summed.addPath(sk.AsWinding(path) or path)
    summed.setFillType(sk.PathFillType.kWinding)
    retry = sk.Simplify(summed)
    if retry is not None and (result is None or _spans(retry, first, second)):
        return retry
    return result


def _spans(result: sk.Path, first: sk.Path, second: sk.Path) -> bool:
    """Whether *result* reaches the bounds of *first* and *second* together."""
    bounds = [path.computeTightBounds() for path in (result, first, second)]
    left = min(box.left() for box in bounds[1:])
    top = min(box.top() for box in bounds[1:])
    right = max(box.right() for box in bounds[1:])
    bottom = max(box.bottom() for box in bounds[1:])
    tolerance = UNION_TOLERANCE * max(right - left, bottom - top, 1.0)
    box = bounds[0]
    return (box.left() <= left + tolerance and box.top() <= top + tolerance and box.right() >= right - tolerance
            and box.bottom() >= bottom - tolerance)


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
