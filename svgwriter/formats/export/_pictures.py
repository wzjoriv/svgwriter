"""
Embedded pictures for vector exports: the box, turn, mirror, clip and opacity a picture is drawn with on the page.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..._internal._backend import lazy_backend
from ..._internal._constants import HALF_TURN, VISIBLE_OVERFLOW

if TYPE_CHECKING:
    import numpy as np
    import skia as sk

    from ...model.elements.core import Element
    from ...model.elements.structure import Image
    from ...model.pathdata.data import BBox, PathData
    from ...model.transform.matrix import Matrix
else:
    sk = lazy_backend(globals(), "picture clipping")

__all__ = ["Picture", "place_picture"]

_RIGHT_ANGLE_TOLERANCE = 1e-6
"""Largest cosine between a picture's placed sides that still counts as square (no skew)."""
_FULL_TURN = 360.0


@dataclass(frozen=True)
class Picture:
    """An embedded image as placed on the page, for formats that position pictures by a box.

    Attributes
    ----------
    image : Image
        The picture; for a skewed placement, an upright picture of how it looks.
    x, y, width, height : float
        The picture's box before turning, in page units.
    angle : float
        Clockwise turn about the box center, in degrees from 0 to 360.
    flip_x, flip_y : bool
        Whether the picture is mirrored left to right or top to bottom inside its box, before turning.
    clip : PathData or None
        The visible region on the page (clip paths and a sliced viewport), None when all of it shows.
    opacity : float
        The picture's opacity, its ancestors' included.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._pictures import place_picture
    >>> from svgwriter._internal._render._layers import image_matrix
    >>> doc = svg.Document(100, 100)
    >>> image = doc.add(svg.Image(np.zeros((4, 8, 4)), 10, 10, 40, 20)).rotate(90, about=(30, 20))
    >>> placed = place_picture(image, image.matrix @ image_matrix(image))
    >>> (placed.x, placed.y, placed.width, placed.height, placed.angle)
    (10.0, 10.0, 40.0, 20.0, 90.0)
    """

    image: Image
    x: float
    y: float
    width: float
    height: float
    angle: float = 0.0
    flip_x: bool = False
    flip_y: bool = False
    clip: PathData | None = None
    opacity: float = 1.0

    @property
    def placement(self) -> Matrix:
        """The map from the box's own coordinates (0 to width, 0 to height) to the page.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> from svgwriter.formats.export._pictures import Picture
        >>> Picture(svg.Image(np.zeros((1, 1, 4))), 10, 0, 4, 2, flip_x=True).placement.map(0, 0)
        Point(x=14.0, y=0.0)
        """
        from ...model.transform.matrix import Matrix

        center = (self.x + self.width / 2, self.y + self.height / 2)
        mirror = Matrix.scale(-1.0 if self.flip_x else 1.0, -1.0 if self.flip_y else 1.0)
        return (Matrix.translate(*center) @ Matrix.rotate(self.angle) @ mirror
                @ Matrix.translate(-self.width / 2, -self.height / 2))

    @property
    def local_clip(self) -> PathData | None:
        """:attr:`clip` in the box's own coordinates, as a picture's custom outline takes it; None without a clip.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> from svgwriter.formats.export._pictures import Picture
        >>> picture = Picture(svg.Image(np.zeros((1, 1, 4))), 10, 10, 20, 20, clip=svg.PathData("M10 10 H20 V20 Z"))
        >>> picture.local_clip.bbox
        BBox(x=0.0, y=0.0, width=10.0, height=10.0)
        """
        if self.clip is None:
            return None
        return self.clip.transformed(self.placement.inverse())

    @property
    def bbox(self) -> BBox:
        """The upright page box the turned picture covers.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> from svgwriter.formats.export._pictures import Picture
        >>> Picture(svg.Image(np.zeros((1, 1, 4))), 0, 0, 20, 10, angle=90).bbox
        BBox(x=5.0, y=-5.0, width=10.0, height=20.0)
        """
        from ...model.pathdata.data import BBox

        corners = [self.placement.map(x, y) for x in (0, self.width) for y in (0, self.height)]
        xs, ys = [round(point[0], 9) for point in corners], [round(point[1], 9) for point in corners]
        return BBox(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def upright(self, scale: float | None = None) -> tuple[Image, BBox]:
        """The picture drawn into its upright page box, turned, mirrored, clipped and faded: for formats that only stretch.

        Parameters
        ----------
        scale : float, optional
            Pixels per page unit. Defaults to the picture's own resolution, at least one pixel per unit.

        Returns
        -------
        tuple of (Image, BBox)
            The pixels and the page box they cover.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> from svgwriter.formats.export._pictures import Picture
        >>> image, box = Picture(svg.Image(np.ones((2, 4, 4))), 0, 0, 40, 20, angle=90).upright()
        >>> image.shape, (box.width, box.height)
        ((40, 20), (20.0, 40.0))
        """
        from ...model.elements.structure import Image
        from ...model.transform.matrix import Matrix

        box = self.bbox
        rows, columns = self.image.shape
        density = scale or max(columns / (self.width or 1.0), rows / (self.height or 1.0), 1.0)
        unit = Matrix.scale(self.width / (columns or 1), self.height / (rows or 1))
        pixels = _drawn(self.image, self.placement @ unit, self.clip, self.opacity, box, density)
        return Image(pixels), box


def place_picture(image: Image, matrix: Matrix) -> Picture:
    """Where and how *image* is drawn on the page, from the pixel-to-page *matrix* of a flattened scene.

    Turns and mirrors are kept as the box's angle and flips; a skewed picture is drawn upright into
    its page box instead. The clip paths of the image and its ancestors, and its viewport when the
    picture overflows it (``preserveAspectRatio`` with ``slice``), become :attr:`Picture.clip`.

    Parameters
    ----------
    image : Image
        An ``<image>`` holding pixels, in the tree it is drawn from.
    matrix : Matrix
        Pixel coordinates to page coordinates.

    Returns
    -------
    Picture
        The placement.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._pictures import place_picture
    >>> from svgwriter._internal._render._layers import image_matrix
    >>> image = svg.Image(np.zeros((4, 4, 4)), 0, 0, 20, 20).scale(-1, 1)
    >>> placed = place_picture(image, image.matrix @ image_matrix(image))
    >>> (placed.x, placed.flip_x, placed.angle)
    (0.0, True, 0.0)
    """
    from ..._internal._render._layers import ancestry, image_matrix

    rows, columns = image.shape
    a, b, c, d = matrix.a, matrix.b, matrix.c, matrix.d
    across, down = math.hypot(a, b), math.hypot(c, d)
    width, height = across * columns, down * rows
    center = matrix.map(columns / 2, rows / 2)
    top = image
    while top.parent is not None:
        top = top.parent
    placement, opacity = ancestry(image, top)
    to_page = matrix @ (placement @ image_matrix(image)).inverse()
    clip = _clip(image, top, to_page)
    square = across and down and abs(a * c + b * d) <= _RIGHT_ANGLE_TOLERANCE * across * down
    if not square:
        skewed = Picture(image, 0.0, 0.0, columns, rows, clip=clip, opacity=opacity)
        return _sheared(skewed, matrix)
    angle = math.degrees(math.atan2(b, a))
    flip_x = flip_y = False
    if a * d - b * c < 0:
        flip_y = True
        if abs(_signed(angle)) > HALF_TURN / 2:
            angle, flip_x, flip_y = angle + HALF_TURN, True, False
    placed = Picture(image, center[0] - width / 2, center[1] - height / 2, width, height, _normal(angle),
                     flip_x, flip_y, opacity=opacity)
    if clip is not None and _covers(clip, placed):
        clip = None
    return Picture(placed.image, placed.x, placed.y, width, height, placed.angle, flip_x, flip_y, clip, opacity)


def _sheared(picture: Picture, matrix: Matrix) -> Picture:
    """A skewed picture redrawn upright into its page box, the clip applied to the pixels."""
    from ...model.elements.structure import Image
    from ...model.pathdata.data import BBox

    rows, columns = picture.image.shape
    corners = [matrix.map(x, y) for x in (0, columns) for y in (0, rows)]
    left, top = min(p[0] for p in corners), min(p[1] for p in corners)
    width = max(p[0] for p in corners) - left
    height = max(p[1] for p in corners) - top
    density = max(max(columns, rows) / max(width, height, 1e-6), 1.0)
    pixels = _drawn(picture.image, matrix, picture.clip, 1.0, BBox(left, top, width, height), density)
    return Picture(Image(pixels), left, top, width, height, opacity=picture.opacity)


def _clip(image: Image, top: Element, to_page: Matrix) -> PathData | None:
    """The page region the clip paths of *image* and its ancestors, and its overflowing viewport, leave visible."""
    from ..._internal._render._layers import ancestry, image_viewport
    from ..._internal._tree import clip_outline
    from ...model.elements.shapes import Rect
    from ...ops import from_skia, to_skia

    regions = []
    node: Element | None = image
    while node is not None:
        try:
            outline = clip_outline(node)
        except TypeError:
            outline = None
        if outline is not None:
            regions.append(outline.transformed(to_page @ ancestry(node, top)[0]))
        node = node.parent
    viewport = image_viewport(image)
    if viewport is not None and str(image.get("overflow", "hidden")) not in VISIBLE_OVERFLOW:
        regions.append(Rect(viewport.x, viewport.y, viewport.width, viewport.height).local_outline()
                       .transformed(to_page @ ancestry(image, top)[0]))
    if not regions:
        return None
    region = to_skia(regions[0])
    for other in regions[1:]:
        region = sk.Op(region, to_skia(other), sk.PathOp.kIntersect_PathOp) or region
    return from_skia(region)


def _covers(clip: PathData, picture: Picture) -> bool:
    """Whether *clip* leaves the whole of *picture* visible."""
    from ...model.elements.shapes import Rect
    from ...ops import to_skia

    box = Rect(0, 0, picture.width, picture.height).local_outline().transformed(picture.placement)
    outside = sk.Op(to_skia(box), to_skia(clip), sk.PathOp.kDifference_PathOp)
    if outside is None:
        return False
    bounds = outside.computeTightBounds()
    return outside.isEmpty() or bounds.width() * bounds.height() <= 1e-9


def _signed(angle: float) -> float:
    """*angle* in degrees, from -180 to 180."""
    return (angle + HALF_TURN) % _FULL_TURN - HALF_TURN


def _normal(angle: float) -> float:
    """*angle* in degrees, from 0 to 360, without rounding noise near whole degrees."""
    value = round(angle % _FULL_TURN, 9) % _FULL_TURN
    return 0.0 if value == 0 else value


def _drawn(image: Image, matrix: Matrix, clip: PathData | None, opacity: float, box: BBox, density: float) -> np.ndarray:
    """The pixels of *image*, mapped to the page by *matrix*, clipped and faded, drawn into the page *box*."""
    import numpy as np

    from ..._internal._constants import CHANNEL_MAX
    from ...ops import to_skia

    pixels_wide, pixels_high = max(1, round(box.width * density)), max(1, round(box.height * density))
    surface = sk.Surface(pixels_wide, pixels_high)
    canvas = surface.getCanvas()
    canvas.scale(pixels_wide / max(box.width, 1e-6), pixels_high / max(box.height, 1e-6))
    canvas.translate(-box.x, -box.y)
    if clip is not None:
        canvas.clipPath(to_skia(clip), doAntiAlias=True)
    source = np.clip(np.rint(image.to_array(mode="rgba") * CHANNEL_MAX), 0, CHANNEL_MAX).astype(np.uint8)
    picture = sk.Image.fromarray(np.ascontiguousarray(source), colorType=sk.kRGBA_8888_ColorType,
                                 alphaType=sk.kUnpremul_AlphaType)
    canvas.concat(sk.Matrix.MakeAll(matrix.a, matrix.c, matrix.e, matrix.b, matrix.d, matrix.f, 0, 0, 1))
    paint = sk.Paint(AntiAlias=True, Alphaf=opacity)
    canvas.drawImageRect(picture, sk.Rect.MakeWH(source.shape[1], source.shape[0]),
                         sk.Rect.MakeWH(source.shape[1], source.shape[0]),
                         sk.SamplingOptions(sk.FilterMode.kLinear), paint)
    drawn = surface.makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType, alphaType=sk.kUnpremul_AlphaType)
    return drawn.astype(np.float32) / CHANNEL_MAX
