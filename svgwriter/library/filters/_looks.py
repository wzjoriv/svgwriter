"""
Image looks: sharpen, posterize, threshold, solarize, mosaic, vignette and noise.
"""

from __future__ import annotations

from typing import Any

from ...model.elements import (
    ColorMatrixType,
    CompositeOperator,
    FeColorMatrix,
    FeComponentTransfer,
    FeComposite,
    FeConvolveMatrix,
    FeFlood,
    FeFuncB,
    FeFuncG,
    FeFuncR,
    FeGaussianBlur,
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
    MOSAIC_DOT,
    MOSAIC_SIZE,
    NOISE_AMOUNT,
    NOISE_FREQUENCY,
    POSTERIZE_LEVELS,
    REC709_LUMA,
    SHARPEN_AMOUNT,
    STEP_SAMPLES,
    THRESHOLD_LEVEL,
    VIGNETTE_AMOUNT,
    VIGNETTE_SPREAD,
)
from ._parts import region

__all__ = ["mosaic", "noise", "posterize", "sharpen", "solarize", "threshold", "vignette"]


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
    >>> svg.filters.sharpen(2).children[0].get("kernelMatrix")[4]
    9
    """
    edge = -amount
    kernel = [0, edge, 0, edge, 1 + 4 * amount, edge, 0, edge, 0]
    return region(FeConvolveMatrix(kernel, 3, divisor=1, preserve_alpha=True), margin="0%", extent="100%",
                  **kwargs)


def _staircase(levels: int) -> list[float]:
    """A lookup table that is a staircase of *levels* flat steps, drawn with steep risers."""
    levels = max(int(levels), 2)
    samples = STEP_SAMPLES * levels
    return [min(int(i / samples * levels), levels - 1) / (levels - 1) for i in range(samples + 1)]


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
    >>> values = svg.filters.posterize(2).children[0].children[0].get("tableValues")
    >>> values[0], values[-1]
    (0.0, 1.0)
    """
    return _tables(_staircase(levels), kwargs)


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
    >>> str(svg.filters.threshold().children[0].get("type"))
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
    >>> list(svg.filters.solarize().children[0].children[0].get("tableValues"))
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
    >>> [child.tag for child in svg.filters.mosaic().children]
    ['feFlood', 'feComposite', 'feTile', 'feComposite', 'feOffset', 'feMorphology']
    """
    dot = FeFlood("black", width=MOSAIC_DOT, height=MOSAIC_DOT)
    cell = FeComposite(in_=dot, in2=dot, width=size, height=size)
    grid = FeTile(in_=cell)
    samples = FeComposite(CompositeOperator.IN, in_=StandardInput.SOURCE_GRAPHIC, in2=grid)
    centred = FeOffset(size / 2, size / 2, in_=samples)
    cells = FeMorphology(MorphologyOperator.DILATE, (size - MOSAIC_DOT) / 2, in_=centred)
    return region(dot, cell, grid, samples, centred, cells, margin="0%", extent="100%", **kwargs)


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
    >>> svg.filters.vignette().get("primitiveUnits")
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
    >>> svg.filters.noise(seed=2).children[0].get("seed")
    2
    """
    static = FeTurbulence(frequency, 1, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    vivid = FeColorMatrix(ColorMatrixType.MATRIX, [3, 0, 0, 0, -1, 0, 3, 0, 0, -1, 0, 0, 3, 0, -1, 0, 0, 0, 0, 1],
                          in_=static)
    mixed = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=vivid, k2=1, k3=amount,
                        k4=-amount / 2)
    inside = FeComposite(CompositeOperator.IN, in_=mixed, in2=StandardInput.SOURCE_ALPHA)
    return region(static, vivid, mixed, inside, margin="0%", extent="100%", **kwargs)
