"""
Image looks: sharpen, posterize, threshold, solarize, mosaic, halftone, scanlines, vignette and noise.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ..._internal._constants import DEFAULT_PRECISION
from ...model.elements import (
    ColorMatrixType,
    CompositeOperator,
    FeColorMatrix,
    FeComponentTransfer,
    FeComposite,
    FeConvolveMatrix,
    FeFlood,
    FeFuncA,
    FeFuncB,
    FeFuncG,
    FeFuncR,
    FeGaussianBlur,
    FeMerge,
    FeMorphology,
    FeOffset,
    FeTile,
    FeTurbulence,
    Filter,
    MorphologyOperator,
    StandardInput,
    TransferType,
    TurbulenceType,
)
from ..registry import filter
from ._constants import (
    ALPHA_ROW,
    FALLBACK_INK,
    HALFTONE_EDGE,
    HALFTONE_PAPER,
    HALFTONE_SIZE,
    HALFTONE_SOFTNESS,
    INK_ROLE,
    MOSAIC_DOT,
    MOSAIC_SIZE,
    NOISE_AMOUNT,
    NOISE_FREQUENCY,
    POSTERIZE_LEVELS,
    REC709_LUMA,
    SCANLINE_GAP,
    SCANLINE_OPACITY,
    SHARPEN_AMOUNT,
    THRESHOLD_LEVEL,
    VIGNETTE_AMOUNT,
    VIGNETTE_SPREAD,
)
from ._parts import flood, region, staircase

if TYPE_CHECKING:
    from ..._internal._typing import Opacity
    from ...types import ColorLike

__all__ = ["halftone", "mosaic", "noise", "posterize", "scanlines", "sharpen", "solarize", "threshold", "vignette"]


def _tables(values: list[float], kwargs: dict[str, Any], **regions: Any) -> Filter:
    """A filter mapping red, green and blue through the same interpolated lookup table."""
    rounded = [round(value, 6) for value in values]
    red, green, blue = (kind(TransferType.TABLE, table_values=rounded) for kind in (FeFuncR, FeFuncG, FeFuncB))
    return region(FeComponentTransfer(red=red, green=green, blue=blue), **regions, **kwargs)


@filter
def sharpen(amount: float = SHARPEN_AMOUNT, **kwargs: Any) -> Filter:
    """Crisper detail: each pixel pushed away from the average of its four neighbors.

    Parameters
    ----------
    amount : float, optional
        Strength; 0 changes nothing, 1 is a strong unsharp kernel. Defaults to 1.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The sharpen filter.

    Notes
    -----
    The kernel works on device pixels in browsers and on user units in PNG and PDF output, so the
    strength looks a little different between them at large zoom.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sharpen = svg.filters.sharpen(2)
    >>> sharpen.children[0].get("kernelMatrix")[4]
    9
    """
    edge = -amount
    kernel = [0, edge, 0, edge, 1 + 4 * amount, edge, 0, edge, 0]
    return region(FeConvolveMatrix(kernel, 3, divisor=1, preserve_alpha=True), margin="0%", extent="100%",
                  **kwargs)


@filter
def posterize(levels: int = POSTERIZE_LEVELS, **kwargs: Any) -> Filter:
    """Flat bands of color: each channel rounded down to one of *levels* values, like a screen print.

    Parameters
    ----------
    levels : int, optional
        Values per channel, 2 or more. Defaults to 4.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The posterize filter.

    Notes
    -----
    The steps are a finely sampled ``table`` transfer rather than ``discrete``, which renderers disagree
    on; each riser between two steps spans a
    small fraction of the range.

    Examples
    --------
    >>> import svgwriter as svg
    >>> posterize = svg.filters.posterize(2)
    >>> values = posterize.children[0].children[0].get("tableValues")
    >>> values[0], values[-1]
    (0.0, 1.0)
    """
    return _tables(staircase(levels), kwargs)


@filter
def threshold(level: float = THRESHOLD_LEVEL, **kwargs: Any) -> Filter:
    """Black and white only: pixels brighter than *level* turn white, the rest black.

    Parameters
    ----------
    level : float, optional
        Brightness cut, ``0..1``. Defaults to 0.5.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The threshold filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> threshold = svg.filters.threshold()
    >>> str(threshold.children[0].get("type"))
    'matrix'
    """
    steep = 255.0
    row = [weight * steep for weight in REC709_LUMA] + [0.0, 0.5 - steep * level]
    return region(FeColorMatrix(ColorMatrixType.MATRIX, row * 3 + list(ALPHA_ROW)), margin="0%", extent="100%",
                  **kwargs)


@filter
def solarize(**kwargs: Any) -> Filter:
    """A darkroom solarization: shadows keep their tone while highlights turn back toward dark.

    Parameters
    ----------
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The solarize filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> solarize = svg.filters.solarize()
    >>> list(solarize.children[0].children[0].get("tableValues"))
    [0, 1, 0]
    """
    return _tables([0, 1, 0], kwargs, margin="0%", extent="100%")


@filter
def mosaic(size: float = MOSAIC_SIZE, **kwargs: Any) -> Filter:
    """Pixelated: square cells *size* units wide, each one flat color sampled from the element.

    Parameters
    ----------
    size : float, optional
        Cell width in user units. Defaults to 8.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The mosaic filter.

    Notes
    -----
    SVG has no averaging primitive, so each cell takes the color of one small sample (2 units square, so
    it still covers a whole pixel when the element sits between pixels) near its corner, tiled
    across the element and grown into a square: thin details between samples can disappear, and cells
    on the right and bottom edges may be cut off. The grid starts at the element's top left corner.

    Examples
    --------
    >>> import svgwriter as svg
    >>> mosaic = svg.filters.mosaic()
    >>> [child.tag for child in mosaic.children]
    ['feFlood', 'feComposite', 'feTile', 'feComposite', 'feOffset', 'feMorphology']
    """
    dot = FeFlood("black", width=MOSAIC_DOT, height=MOSAIC_DOT)
    cell = FeComposite(in_=dot, in2=dot, width=size, height=size)
    grid = FeTile(in_=cell)
    samples = FeComposite(CompositeOperator.IN, in_=StandardInput.SOURCE_GRAPHIC, in2=grid)
    centerd = FeOffset(size / 2, size / 2, in_=samples)
    cells = FeMorphology(MorphologyOperator.DILATE, (size - MOSAIC_DOT) / 2, in_=centerd)
    return region(dot, cell, grid, samples, centerd, cells, margin="0%", extent="100%", **kwargs)


def _coverage(offset: float, side: float, sigma: float) -> float:
    """Along one axis, how much of a *side*-wide square blurred by *sigma* reaches *offset* from its middle."""
    root = sigma * math.sqrt(2)
    return (math.erf((offset + side / 2) / root) - math.erf((offset - side / 2) / root)) / 2


def _field(x: float, y: float, gap: float, side: float, sigma: float) -> float:
    """The blurred dot grid's coverage at ``(x, y)`` from the nearest dot, its neighbors included."""
    near = range(-3, 4)
    return (sum(_coverage(x + index * gap, side, sigma) for index in near)
            * sum(_coverage(y + index * gap, side, sigma) for index in near))


@filter
def halftone(size: float = HALFTONE_SIZE, *, color: ColorLike | None = None,
             paper: ColorLike | None = HALFTONE_PAPER, **kwargs: Any) -> Filter:
    """A halftone print: a grid of round dots of *color*, larger where the picture is darker, on *paper*.

    Parameters
    ----------
    size : float, optional
        Distance between two dots, in user units. Defaults to 6.
    color : Color or str, optional
        Dot color. Defaults to None, the theme's ink (``"filter.ink"``, black without a theme).
    paper : Color or str or None, optional
        Color between the dots; None leaves it clear. Defaults to white.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The halftone filter.

    Notes
    -----
    Each dot is a blurred square of a grid tiled across the element, cut sharp where its falloff meets the
    darkness, so the dots grow into one another in the darkest parts. The grid starts at the element's top left
    corner.

    Examples
    --------
    >>> import svgwriter as svg
    >>> look = svg.filters.halftone(8, color="navy", paper=None)
    >>> [child.tag for child in look][:5]
    ['feFlood', 'feComposite', 'feTile', 'feOffset', 'feGaussianBlur']
    """
    sigma = round(HALFTONE_SOFTNESS * size, DEFAULT_PRECISION)
    middle, corner = _field(0, 0, size, MOSAIC_DOT, sigma), _field(size / 2, size / 2, size, MOSAIC_DOT, sigma)
    slope = round(1 / (middle - corner), DEFAULT_PRECISION)
    dot = FeFlood("black", width=MOSAIC_DOT, height=MOSAIC_DOT)
    cell = FeComposite(in_=dot, in2=dot, width=size, height=size)
    grid = FeTile(in_=cell)
    centred = FeOffset((size - MOSAIC_DOT) / 2, (size - MOSAIC_DOT) / 2, in_=grid)
    spots = FeGaussianBlur(sigma, in_=centred)
    falloff = FeComponentTransfer(alpha=FeFuncA(TransferType.LINEAR, slope=slope,
                                                intercept=round(-corner * slope, DEFAULT_PRECISION)), in_=spots)
    dark = FeColorMatrix(ColorMatrixType.MATRIX, [0.0] * 15 + [-weight for weight in REC709_LUMA] + [0.0, 1.0],
                         in_=StandardInput.SOURCE_GRAPHIC)
    both = FeComposite(CompositeOperator.ARITHMETIC, in_=falloff, in2=dark, k2=0.5, k3=0.5)
    cut = FeComponentTransfer(alpha=FeFuncA(TransferType.LINEAR, slope=HALFTONE_EDGE,
                                            intercept=0.5 - HALFTONE_EDGE / 2), in_=both)
    ink = flood(color, 1.0, INK_ROLE, FALLBACK_INK)
    dots = FeComposite(CompositeOperator.IN, in_=ink, in2=cut)
    printed = FeComposite(CompositeOperator.IN, in_=dots, in2=StandardInput.SOURCE_ALPHA)
    parts: list[Any] = [dot, cell, grid, centred, spots, falloff, dark, both, cut, ink, dots, printed]
    if paper is not None:
        sheet = FeFlood(paper)
        page = FeComposite(CompositeOperator.IN, in_=sheet, in2=StandardInput.SOURCE_ALPHA)
        parts += [sheet, page, FeMerge(page, printed)]
    return region(*parts, margin="0%", extent="100%", **kwargs)


@filter
def scanlines(gap: float = SCANLINE_GAP, *, opacity: Opacity = SCANLINE_OPACITY, **kwargs: Any) -> Filter:
    """The dark horizontal lines of an old screen across the element, every *gap* units.

    Parameters
    ----------
    gap : float, optional
        Distance between two lines, in user units; each line is half of it. Defaults to 3.
    opacity : float, optional
        Darkness of the lines. Defaults to 0.35.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The scanlines filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> scanlines = svg.filters.scanlines(4)
    >>> line = scanlines.children[0]
    >>> line.get("height"), line.get("flood-opacity")
    (2.0, 0.35)
    """
    line = FeFlood("black", opacity, width=gap, height=gap / 2)
    cell = FeComposite(in_=line, in2=line, width=gap, height=gap)
    lines = FeTile(in_=cell)
    inside = FeComposite(CompositeOperator.IN, in_=lines, in2=StandardInput.SOURCE_ALPHA)
    return region(line, cell, lines, inside, FeMerge(StandardInput.SOURCE_GRAPHIC, inside), margin="0%",
                  extent="100%", **kwargs)


@filter
def vignette(amount: float = VIGNETTE_AMOUNT, *, spread: float = VIGNETTE_SPREAD, **kwargs: Any) -> Filter:
    """Darkened edges that fade toward the middle, like an old lens; follows the element's outline.

    Parameters
    ----------
    amount : float, optional
        Darkness at the very edge, ``0..1``. Defaults to 0.6.
    spread : float, optional
        How far in the shading reaches, as a fraction of the element's size. Defaults to 0.35.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The vignette filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> vignette = svg.filters.vignette()
    >>> vignette.get("primitiveUnits")
    'objectBoundingBox'
    """
    edge = FeGaussianBlur(spread / 2, in_=StandardInput.SOURCE_ALPHA)
    shade = FeColorMatrix(ColorMatrixType.MATRIX, [0, 0, 0, 1, 0] * 3 + [0, 0, 0, 0, 1], in_=edge)
    darkened = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=shade, k1=amount,
                           k2=1 - amount)
    kwargs.setdefault("primitive_units", "objectBoundingBox")
    return region(edge, shade, darkened, margin="0%", extent="100%", **kwargs)


@filter
def noise(amount: float = NOISE_AMOUNT, *, frequency: float = NOISE_FREQUENCY, seed: int = 0,
          **kwargs: Any) -> Filter:
    """Colored digital noise: speckles of red, green and blue mixed into the element, inside its shape.

    Parameters
    ----------
    amount : float, optional
        Strength of the noise, ``0..1``. Defaults to 0.35.
    frequency : float, optional
        Noise frequency; higher is finer. Defaults to 0.25, coarser than :func:`grain`.
    seed : int, optional
        Noise seed; equal seeds give equal noise. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The noise filter.

    See Also
    --------
    grain : Fine gray film grain.

    Examples
    --------
    >>> import svgwriter as svg
    >>> noise = svg.filters.noise(seed=2)
    >>> noise.children[0].get("seed")
    2
    """
    static = FeTurbulence(frequency, 1, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    vivid = FeColorMatrix(ColorMatrixType.MATRIX, [3, 0, 0, 0, -1, 0, 3, 0, 0, -1, 0, 0, 3, 0, -1, 0, 0, 0, 0, 1],
                          in_=static)
    mixed = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=vivid, k2=1, k3=amount,
                        k4=-amount / 2)
    inside = FeComposite(CompositeOperator.IN, in_=mixed, in2=StandardInput.SOURCE_ALPHA)
    return region(static, vivid, mixed, inside, margin="0%", extent="100%", **kwargs)
