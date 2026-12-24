"""
Making batches: circles, ellipses, dots, rects, lines, polylines, polygons, texts and instances of any element.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..._internal._lazy import lazy_numpy
from ..._internal._messages import count
from ..attributes.names import KNOWN_ATTRIBUTES, svg_name
from ..elements.core import Element
from ._batch import Batch
from ._columns import broadcast, frozen
from ._constants import DEFAULT_DOT_SIZE, HALF, IDENTITY_ROW
from ._kinds import CIRCLES, ELLIPSES, INSTANCES, LINES, POLYGONS, POLYLINES, RECTS, TEXTS
from ._transforms import compose

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import ArrayLike

else:
    np = lazy_numpy(globals())

__all__ = ["circles", "ellipses", "instances", "lines", "points", "polygons", "polylines", "rects", "texts"]


def _attributes(given: dict[str, Any], **named: Any) -> dict[str, Any]:
    for key in given:
        if svg_name(key) not in KNOWN_ATTRIBUTES:
            raise TypeError(f"unknown attribute keyword {key!r} for a batch")
    return {**named, **given}


def circles(cx: ArrayLike, cy: ArrayLike, r: ArrayLike = 1.0, *, fill: Any = None, stroke: Any = None,
            opacity: ArrayLike | None = None, **attributes: Any) -> Batch:
    """Many circles at once; every argument is a scalar or an array, broadcast with numpy rules.

    Parameters
    ----------
    cx, cy : float or array_like
        Centers.
    r : float or array_like, optional
        Radii. Defaults to 1.
    fill, stroke : paint, list of colors or array, optional
        One paint for all, a list of colors, an ``(N, 3|4)`` RGB(A) array (``0..1`` floats or
        ``0..255`` integers; alpha becomes ``fill-opacity``) or a :func:`colormap`. Default to None.
    opacity : float or array_like, optional
        Opacity of each item. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling, shared or one value per item.

    Returns
    -------
    Batch
        A compact batch of ``<circle>`` items.

    Raises
    ------
    ValueError
        If the arguments do not broadcast together.
    TypeError
        If a keyword is not an SVG attribute.

    See Also
    --------
    points : Dots of a given size.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> x, y = np.meshgrid(np.arange(4) * 10, np.arange(3) * 10)
    >>> grid = svg.batch.circles(x, y, 2, fill=svg.batch.colormap("viridis", x + y))
    >>> len(grid), grid.column("fill")[0]
    (12, '#440154')
    """
    columns = broadcast({"cx": cx, "cy": cy, "r": r}, _attributes(attributes, fill=fill, stroke=stroke,
                                                                     opacity=opacity))
    return Batch._create(CIRCLES, columns)


def ellipses(cx: ArrayLike, cy: ArrayLike, rx: ArrayLike, ry: ArrayLike, *, fill: Any = None, stroke: Any = None,
             opacity: ArrayLike | None = None, **attributes: Any) -> Batch:
    """Many ellipses at once, broadcast as in :func:`circles`.

    Parameters
    ----------
    cx, cy : float or array_like
        Centers.
    rx, ry : float or array_like
        Radii along x and y.
    fill, stroke : paint, list of colors or array, optional
        As for :func:`circles`. Default to None.
    opacity : float or array_like, optional
        Opacity of each item. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling, shared or one value per item.

    Returns
    -------
    Batch
        A compact batch of ``<ellipse>`` items.

    Raises
    ------
    ValueError
        If the arguments do not broadcast together.
    TypeError
        If a keyword is not an SVG attribute.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> petals = svg.batch.ellipses(np.zeros(6), -6, 2, 6, fill="orchid").rotate(np.arange(6) * 60, about=(0, 0))
    >>> len(petals), petals.item_markup()[1]
    (6, '<ellipse cx="0" cy="-6" rx="2" ry="6" transform="matrix(0.5 0.866 -0.866 0.5 0 0)"/>')
    """
    columns = broadcast({"cx": cx, "cy": cy, "rx": rx, "ry": ry},
                        _attributes(attributes, fill=fill, stroke=stroke, opacity=opacity))
    return Batch._create(ELLIPSES, columns)


def points(x: ArrayLike, y: ArrayLike, size: ArrayLike = DEFAULT_DOT_SIZE, *, fill: Any = None,
           opacity: ArrayLike | None = None, **attributes: Any) -> Batch:
    """Dots: circles of diameter *size* at ``(x, y)``, for scatter plots and particles.

    Parameters
    ----------
    x, y : float or array_like
        Positions.
    size : float or array_like, optional
        Diameters. Defaults to 2.
    fill : paint, list of colors or array, optional
        As for :func:`circles`. Defaults to None.
    opacity : float or array_like, optional
        Opacity of each dot. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling.

    Returns
    -------
    Batch
        A compact batch of ``<circle>`` items.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.batch.points([0, 5], [1, 2], 3).item_markup()
    ['<circle cx="0" cy="1" r="1.5"/>', '<circle cx="5" cy="2" r="1.5"/>']
    """
    return circles(x, y, np.asarray(size, dtype=float) * HALF, fill=fill, opacity=opacity, **attributes)


def rects(x: ArrayLike, y: ArrayLike, width: ArrayLike, height: ArrayLike, *, rx: ArrayLike | None = None,
          ry: ArrayLike | None = None, fill: Any = None, stroke: Any = None, opacity: ArrayLike | None = None,
          **attributes: Any) -> Batch:
    """Many rectangles at once, broadcast as in :func:`circles`.

    Parameters
    ----------
    x, y : float or array_like
        Top-left corners.
    width, height : float or array_like
        Sizes.
    rx, ry : float or array_like, optional
        Corner radii. Default to None.
    fill, stroke : paint, list of colors or array, optional
        As for :func:`circles`. Default to None.
    opacity : float or array_like, optional
        Opacity of each item. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling.

    Returns
    -------
    Batch
        A compact batch of ``<rect>`` items.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> heights = np.array([3, 7, 5])
    >>> bars = svg.batch.rects(np.arange(3) * 6, 10 - heights, 5, heights, fill="slateblue")
    >>> bars.bbox
    BBox(x=0.0, y=3.0, width=17.0, height=7.0)
    """
    geometry = {"x": x, "y": y, "width": width, "height": height}
    geometry.update({name: value for name, value in (("rx", rx), ("ry", ry)) if value is not None})
    columns = broadcast(geometry, _attributes(attributes, fill=fill, stroke=stroke, opacity=opacity))
    return Batch._create(RECTS, columns)


def lines(x1: ArrayLike, y1: ArrayLike, x2: ArrayLike, y2: ArrayLike, *, stroke: Any = None,
          opacity: ArrayLike | None = None, **attributes: Any) -> Batch:
    """Many line segments at once, broadcast as in :func:`circles`.

    Parameters
    ----------
    x1, y1, x2, y2 : float or array_like
        End points.
    stroke : paint, list of colors or array, optional
        As for :func:`circles`. Defaults to None.
    opacity : float or array_like, optional
        Opacity of each item. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling (``stroke_width`` arrays included).

    Returns
    -------
    Batch
        A compact batch of ``<line>`` items.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> angles = np.linspace(0, np.pi, 5)
    >>> rays = svg.batch.lines(0, 0, 10 * np.cos(angles), 10 * np.sin(angles), stroke="black")
    >>> len(rays)
    5
    """
    columns = broadcast({"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                        _attributes(attributes, stroke=stroke, opacity=opacity))
    return Batch._create(LINES, columns)


def _point_lists(points: Any, what: str) -> tuple[np.ndarray, np.ndarray]:
    vertices = [np.asarray(item, dtype=float).reshape(-1, 2) for item in points]
    if any(len(item) == 0 for item in vertices):
        raise ValueError(f"every {what} needs at least one vertex")
    counts = np.array([len(item) for item in vertices], dtype=np.int64)
    offsets = frozen(np.concatenate([[0], np.cumsum(counts)]))
    return frozen(np.concatenate(vertices) if vertices else np.zeros((0, 2))), offsets


def polylines(points: Any, *, fill: Any = None, stroke: Any = None, opacity: ArrayLike | None = None,
              **attributes: Any) -> Batch:
    """Many open polylines with any number of vertices each.

    Parameters
    ----------
    points : array_like or sequence of array_like
        An ``(N, K, 2)`` array, or a list of ``(K_i, 2)`` vertex arrays of different lengths.
    fill, stroke : paint, list of colors or array, optional
        As for :func:`circles`. Default to None.
    opacity : float or array_like, optional
        Opacity of each item. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling, shared or one value per item.

    Returns
    -------
    Batch
        A compact batch of ``<polyline>`` items.

    Raises
    ------
    ValueError
        If an item has no vertices or a vertex is not an ``(x, y)`` pair.

    See Also
    --------
    polygons : Closed outlines.

    Examples
    --------
    >>> import svgwriter as svg
    >>> marks = svg.batch.polylines([[(0, 0), (5, 5)], [(0, 5), (2, 0), (4, 5)]], stroke="black", fill="none")
    >>> marks.item_markup()
    ['<polyline points="0,0 5,5"/>', '<polyline points="0,5 2,0 4,5"/>']
    """
    flat, offsets = _point_lists(points, "polyline")
    columns = broadcast({}, _attributes(attributes, fill=fill, stroke=stroke, opacity=opacity), count=len(offsets) - 1)
    return Batch._create(POLYLINES, columns, points=flat, offsets=offsets)


def polygons(points: Any, *, fill: Any = None, stroke: Any = None, opacity: ArrayLike | None = None,
             **attributes: Any) -> Batch:
    """Many closed polygons with any number of vertices each.

    Parameters
    ----------
    points : array_like or sequence of array_like
        An ``(N, K, 2)`` array, or a list of ``(K_i, 2)`` vertex arrays of different lengths.
    fill, stroke : paint, list of colors or array, optional
        As for :func:`circles`. Default to None.
    opacity : float or array_like, optional
        Opacity of each item. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling, shared or one value per item.

    Returns
    -------
    Batch
        A compact batch of ``<polygon>`` items.

    Raises
    ------
    ValueError
        If an item has no vertices or a vertex is not an ``(x, y)`` pair.

    See Also
    --------
    polylines : Open outlines.

    Examples
    --------
    >>> import svgwriter as svg
    >>> tiles = svg.batch.polygons([[(0, 0), (4, 0), (2, 3)], [(6, 0), (9, 0), (9, 3), (6, 3)]], fill=["gold", "teal"])
    >>> tiles.item_markup()[1]
    '<polygon fill="#008080" points="6,0 9,0 9,3 6,3"/>'
    """
    flat, offsets = _point_lists(points, "polygon")
    columns = broadcast({}, _attributes(attributes, fill=fill, stroke=stroke, opacity=opacity), count=len(offsets) - 1)
    return Batch._create(POLYGONS, columns, points=flat, offsets=offsets)


def texts(text: Any, *, x: ArrayLike = 0.0, y: ArrayLike = 0.0, fill: Any = None, opacity: ArrayLike | None = None,
          **attributes: Any) -> Batch:
    """Many short texts at once, broadcast as in :func:`circles` (the strings too).

    Parameters
    ----------
    text : str or sequence of str
        The texts.
    x, y : float or array_like, optional
        Positions of each text's anchor point on its baseline, keywords as for
        :func:`svgwriter.text`. Default to 0.
    fill : paint, list of colors or array, optional
        As for :func:`circles`. Defaults to None.
    opacity : float or array_like, optional
        Opacity of each item. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling (``font_size``, ``text_anchor``...).

    Returns
    -------
    Batch
        A compact batch of ``<text>`` items.

    Examples
    --------
    >>> import svgwriter as svg
    >>> labels = svg.batch.texts(["a", "b<c"], x=[0, 20], y=10, font_size=8)
    >>> print(labels.to_string(pretty=False, xml_declaration=False))
    <g font-size="8"><text x="0" y="10">a</text><text x="20" y="10">b&lt;c</text></g>
    """
    strings = np.asarray(text, dtype=object)
    columns = broadcast({"x": x, "y": y}, _attributes(attributes, fill=fill, opacity=opacity),
                        shapes=(strings.shape,))
    content = frozen(np.broadcast_to(strings, columns.shape).reshape(columns.count).astype(str).astype(object))
    return Batch._create(TEXTS, columns, content=content)


def instances(shape: Element | Sequence[Element], x: ArrayLike, y: ArrayLike, *, angle: ArrayLike = 0.0,
              scale: ArrayLike = 1.0, pick: ArrayLike | None = None, fill: Any = None, opacity: ArrayLike | None = None, **attributes: Any) -> Batch:
    """Copies of any element, each placed, turned and scaled on its own, written as ``<use>``.

    Each element is copied once into the batch's ``<defs>``; each instance puts its element's
    anchor (its center unless set) at ``(x, y)``.

    Parameters
    ----------
    shape : Element or sequence of Element
        What to repeat: a shape, a group, a text... or several, one of which each copy places
        (see *pick*).
    x, y : float or array_like
        Where each copy's anchor goes.
    angle : float or array_like, optional
        Rotation of each copy in degrees, clockwise on screen. Defaults to 0.
    scale : float or array_like, optional
        Uniform scale of each copy. Defaults to 1.
    pick : int or array_like of int, optional
        Which of several shapes each copy places, by position in *shape*, broadcast like *x*.
        Defaults to None, the first shape for every copy.
    fill : paint, list of colors or array, optional
        As for :func:`circles`; it shows where the shape leaves ``fill`` unset. Defaults to None.
    opacity : float or array_like, optional
        Opacity of each copy. Defaults to None.
    **attributes
        Any other SVG attribute in Python spelling.

    Returns
    -------
    Batch
        A compact batch of ``<use>`` items.

    Raises
    ------
    ValueError
        If *shape* is empty or a *pick* is not a position in it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> arrow = svg.polygon([(0, -2), (6, 0), (0, 2)])
    >>> field = svg.batch.instances(arrow, [10, 30], 10, angle=[0, 90], fill=["red", "blue"])
    >>> field.item_markup()[1].replace(field.shape.id, "arrow")
    '<use xlink:href="#arrow" fill="#0000ff" transform="matrix(0 1 -1 0 30 7)"/>'

    Several shapes, each copy picking one:

    >>> stars = [svg.paths.star(0, 0, 4, 2, tips=count) for count in (5, 6, 8)]
    >>> sky = svg.batch.instances(stars, [0, 10, 20, 30], 0, scale=[1, 0.5, 1, 2], pick=[0, 2, 1, 2])
    >>> [use.href == sky.shapes[index].iri for use, index in zip(sky, [0, 2, 1, 2])]
    [True, True, True, True]
    """
    sources = [shape] if isinstance(shape, Element) else list(shape)
    if not sources:
        raise ValueError("instances() needs at least one shape")
    geometry = {"x": x, "y": y, "angle": angle, "scale": scale}
    if pick is not None:
        geometry["pick"] = pick
    columns = broadcast(geometry, _attributes(attributes, fill=fill, opacity=opacity))
    px, py, degrees, factor = (columns.items.pop(name) for name in ("x", "y", "angle", "scale"))
    picks = columns.items.pop("pick", None)
    if picks is not None:
        picks = picks.astype(np.int64)
        if picks.size and (picks.min() < 0 or picks.max() >= len(sources)):
            raise ValueError(f"pick must be a position among the {count(len(sources), 'shape')}, got {picks.min()}..{picks.max()}")
    copies = []
    for source in sources:
        copy = source.clone()
        copy.attributes.pop("id", None)
        copy.ensure_id()
        copies.append(copy)
    batch = Batch._create(INSTANCES, columns, shapes=tuple(copies))
    if picks is not None and len(copies) > 1:
        batch._pick = frozen(picks)
    anchors = batch._shape_anchors()
    ax, ay = anchors[:, 0], anchors[:, 1]
    radians = np.radians(degrees)
    cos, sin = np.cos(radians) * factor, np.sin(radians) * factor
    placed = np.stack([cos, sin, -sin, cos, px, py], axis=1)
    to_origin = np.tile(IDENTITY_ROW, (columns.count, 1))
    to_origin[:, 4], to_origin[:, 5] = -ax, -ay
    batch._matrix = frozen(compose(placed, to_origin))
    return batch
