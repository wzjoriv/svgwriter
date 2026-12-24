"""
Print art for cutter files: flattened items as plain filled paths, strokes outlined, trimmed to a cut line.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item
    from ....model.color.color import Color
    from ....model.elements import Image, Path
    from ....model.pathdata.data import PathData
    from ....model.transform.matrix import Matrix

__all__ = ["filled", "painted", "picture", "stroke_outline"]


def painted(item: Item, to_user: Matrix, trim: PathData | None = None) -> list[Path]:
    """*item* as filled paths in the file's units: its fill, then the outline of its stroke.

    Parameters
    ----------
    item : Item
        A flattened item, in page coordinates.
    to_user : Matrix
        From page coordinates to the file's user units.
    trim : PathData, optional
        A cut line (page coordinates) to trim the paint to. Defaults to None.

    Returns
    -------
    list of Path
        One path per painted part, in paint order; none when nothing shows.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> from svgwriter.formats.export._cutter._art import painted
    >>> doc = svg.Document(20, 20)
    >>> _ = doc.rect(5, 5, 10, 10, fill="gold", stroke="navy", stroke_width=2)
    >>> [path.get("fill") for path in painted(flatten(doc).items[0], svg.Matrix())]
    ['#ffd700', '#000080']
    """
    from ....model.elements import Path
    from ....ops import intersection

    parts: list[tuple[PathData, bool, Color, float]] = []
    if item.fill is not None and item.fill_opacity > 0:
        parts.append((item.data, item.evenodd, item.fill, item.fill_opacity))
    if item.stroke is not None and item.stroke_opacity > 0 and item.stroke_width > 0:
        parts.append((stroke_outline(item), False, item.stroke, item.stroke_opacity))
    shapes = []
    for data, evenodd, color, opacity in parts:
        if trim is not None:
            data = intersection(Path(d=data, fill_rule="evenodd" if evenodd else None), trim)
            evenodd = False
        if len(data):
            shapes.append(filled(data.transformed(to_user), color, opacity, evenodd=evenodd))
    return shapes


def filled(data: PathData, color: Color | str, opacity: float = 1.0, *, evenodd: bool = False,
           **attributes: Any) -> Path:
    """A path filled with *color* at *opacity* (the color's own alpha included), nothing else set.

    Parameters
    ----------
    data : PathData
        The outline, in the file's units.
    color : Color or str
        The fill.
    opacity : float, optional
        Fill opacity. Defaults to 1.0.
    evenodd : bool, optional
        Fill by the even-odd rule. Defaults to False.
    **attributes
        Further attributes (``id``).

    Returns
    -------
    Path
        The path.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._cutter._art import filled
    >>> str(filled(svg.PathData("M0 0 H4 V4 Z"), svg.Color("red").with_alpha(0.5)))
    '<path d="M0 0 H4 V4 Z" fill="#ff0000" fill-opacity="0.5"/>'
    """
    from ....model.color.color import Color
    from ....model.elements import Path

    paint = Color(color) if isinstance(color, str) else color
    alpha = paint.alpha * opacity
    return Path(d=data, fill=paint.with_alpha(1).hex, fill_opacity=alpha if alpha < 1 else None,
                fill_rule="evenodd" if evenodd else None, **attributes)


def stroke_outline(item: Item) -> PathData:
    """The area *item*'s stroke paints, dashes included, in page coordinates.

    Parameters
    ----------
    item : Item
        A flattened item with a stroke.

    Returns
    -------
    PathData
        The stroke as an outline to fill.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> from svgwriter.formats.export._cutter._art import stroke_outline
    >>> doc = svg.Document(20, 20)
    >>> _ = doc.line(0, 10, 20, 10, stroke="black", stroke_width=2)
    >>> stroke_outline(flatten(doc).items[0]).bbox
    BBox(x=0.0, y=9.0, width=20.0, height=2.0)
    """
    from ....ops import dash, stroked

    data = dash(item.data, *item.dashes, offset=item.dash_offset) if item.dashes else item.data
    cap = item.linecap if item.linecap in ("butt", "round", "square") else "butt"
    join = item.linejoin if item.linejoin in ("miter", "round", "bevel") else "miter"
    return stroked(data, item.stroke_width, cap=cap, join=join, miter_limit=item.miter_limit)  # type: ignore[arg-type]


def picture(image: Image, matrix: Matrix, to_user: Matrix) -> Image:
    """*image* as a new ``<image>`` placed by *matrix* (its pixel grid to the page), in the file's units.

    Parameters
    ----------
    image : Image
        An embedded picture of the flattened page.
    matrix : Matrix
        From the picture's pixels to page coordinates.
    to_user : Matrix
        From page coordinates to the file's user units.

    Returns
    -------
    Image
        The picture, one user unit per pixel before its transform.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._cutter._art import picture
    >>> placed = picture(svg.Image(np.zeros((2, 4, 4))), svg.Matrix.translate(5, 0), svg.Matrix.scale(2))
    >>> placed.get("width"), placed.bbox
    (4, BBox(x=10.0, y=0.0, width=8.0, height=4.0))
    """
    from ....model.elements import Image

    rows, columns = image.shape
    return Image(image.pixels, 0, 0, columns, rows, transform=to_user @ matrix)
