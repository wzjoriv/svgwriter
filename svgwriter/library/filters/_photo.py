"""
Photo and artistic looks: faded, warm, cool, noir, chromatic_aberration, sketch, cartoon, frosted, neon, watercolor,
vintage, tint, night_vision, thermal and xray.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..._internal._constants import NEON_BLUR
from ..._internal._numbers import clamp01
from ...model.color.color import as_color
from ...model.elements import (
    BlendMode,
    Channel,
    ColorMatrixType,
    CompositeOperator,
    FeBlend,
    FeColorMatrix,
    FeComponentTransfer,
    FeComposite,
    FeConvolveMatrix,
    FeDisplacementMap,
    FeFuncB,
    FeFuncG,
    FeFuncR,
    FeGaussianBlur,
    FeMerge,
    FeOffset,
    FeTurbulence,
    Filter,
    StandardInput,
    TransferType,
    TurbulenceType,
)
from ...model.elements.core import Element
from ...model.elements.filters.base import FilterPrimitive
from ..registry import filter
from ._constants import (
    ABERRATION_SHIFT,
    ALPHA_ROW,
    CARTOON_EDGES,
    CARTOON_LEVELS,
    FADE_AMOUNT,
    FROST_AMOUNT,
    NIGHT_VISION_LIFT,
    NIGHT_VISION_NOISE,
    NIGHT_VISION_TINT,
    REC709_LUMA,
    SKETCH_STRENGTH,
    THERMAL_COLORS,
    TINT_AMOUNT,
    VINTAGE_AMOUNT,
    WATERCOLOR_SCALE,
    WIDE_EXTENT,
    WIDE_MARGIN,
    XRAY_TINT,
)
from ._parts import flood, region, staircase

if TYPE_CHECKING:
    from ...types import ColorLike

__all__ = ["cartoon", "chromatic_aberration", "cool", "faded", "frosted", "neon", "night_vision", "noir", "sketch", "thermal",
           "tint", "vintage", "warm", "watercolor", "xray"]


def _diagonal(scales: tuple[float, float, float], offsets: tuple[float, float, float],
              **kwargs: Any) -> FeColorMatrix:
    """A color matrix scaling each of red, green and blue and adding an offset, alpha unchanged."""
    rows: list[float] = []
    for index, (scale, offset) in enumerate(zip(scales, offsets, strict=True)):
        row = [0.0] * 5
        row[index], row[4] = round(scale, 6), round(offset, 6)
        rows += row
    return FeColorMatrix(ColorMatrixType.MATRIX, rows + list(ALPHA_ROW), **kwargs)


def _brightness_rows(tint: Sequence[float], offsets: Sequence[float] = (0.0, 0.0, 0.0), *,
                    invert: bool = False) -> list[float]:
    """Color-matrix rows making each of red, green and blue a factor of the brightness (or of its inverse)."""
    sign = -1 if invert else 1
    rows: list[float] = []
    for factor, offset in zip(tint, offsets, strict=True):
        rows += [round(sign * factor * weight, 6) for weight in REC709_LUMA] + [0.0, round(offset + factor * invert, 6)]
    return rows + list(ALPHA_ROW)


@filter
def faded(amount: float = FADE_AMOUNT, **kwargs: Any) -> Filter:
    """A warm faded photo: lifted blacks, softer contrast, muted colors and a touch of yellow.

    Parameters
    ----------
    amount : float, optional
        How faded, ``0..1``. Defaults to 0.6.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The faded filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> faded = svg.filters.faded()
    >>> [child.tag for child in faded.children]
    ['feColorMatrix', 'feColorMatrix']
    """
    lift = 0.2 * amount
    scale = 1 - 0.3 * amount
    tone = _diagonal((scale, scale, scale - 0.05 * amount), (lift + 0.04 * amount, lift + 0.02 * amount, lift))
    muted = FeColorMatrix(ColorMatrixType.SATURATE, round(1 - 0.35 * amount, 6), in_=tone)
    return region(tone, muted, margin="0%", extent="100%", **kwargs)


@filter
def warm(amount: float = TINT_AMOUNT, **kwargs: Any) -> Filter:
    """Golden-hour warmth: reds and yellows up, blues down.

    Parameters
    ----------
    amount : float, optional
        Strength, ``0..1``. Defaults to 0.5.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The warm filter.

    See Also
    --------
    cool : The opposite tint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> warm = svg.filters.warm(1)
    >>> warm.children[0].get("values")[0]
    1.15
    """
    shift = (1 + 0.15 * amount, 1 + 0.03 * amount, 1 - 0.2 * amount)
    return region(_diagonal(shift, (0.03 * amount, 0.01 * amount, 0)), margin="0%", extent="100%", **kwargs)


@filter
def cool(amount: float = TINT_AMOUNT, **kwargs: Any) -> Filter:
    """A cold, wintry tint: blues up, reds down.

    Parameters
    ----------
    amount : float, optional
        Strength, ``0..1``. Defaults to 0.5.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The cool filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> cool = svg.filters.cool(1)
    >>> cool.children[0].get("values")[12]
    1.15
    """
    shift = (1 - 0.2 * amount, 1 + 0.02 * amount, 1 + 0.15 * amount)
    return region(_diagonal(shift, (0, 0.01 * amount, 0.04 * amount)), margin="0%", extent="100%", **kwargs)


@filter
def noir(amount: float = 1.6, **kwargs: Any) -> Filter:
    """Moody black and white film: gray tones with deep shadows and bright highlights.

    Parameters
    ----------
    amount : float, optional
        Contrast factor, 1 or more (1 is plain gray). Defaults to 1.6.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The noir filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> noir = svg.filters.noir()
    >>> [child.tag for child in noir.children]
    ['feColorMatrix']
    """
    row = [round(amount * weight, 6) for weight in REC709_LUMA] + [0.0, round(0.5 - amount / 2, 6)]
    return region(FeColorMatrix(ColorMatrixType.MATRIX, row * 3 + list(ALPHA_ROW)), margin="0%", extent="100%",
                  **kwargs)


@filter
def chromatic_aberration(shift: float = ABERRATION_SHIFT, **kwargs: Any) -> Filter:
    """A cheap lens: red slides one way and blue the other, leaving colored fringes on edges.

    Parameters
    ----------
    shift : float, optional
        How far red and blue move apart, in user units each way. Defaults to 2.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The chromatic aberration filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> chromatic_aberration = svg.filters.chromatic_aberration()
    >>> str(chromatic_aberration.children[-1].get("mode"))
    'screen'
    """
    def channel(index: int, dx: float) -> tuple[FilterPrimitive, ...]:
        rows = [0.0] * 15 + list(ALPHA_ROW)
        rows[index * 6] = 1.0
        only = FeColorMatrix(ColorMatrixType.MATRIX, rows, in_=StandardInput.SOURCE_GRAPHIC)
        return (only, FeOffset(dx, 0, in_=only)) if dx else (only,)

    red, green, blue = channel(0, -shift), channel(1, 0), channel(2, shift)
    first = FeBlend(BlendMode.SCREEN, in_=red[-1], in2=green[-1])
    both = FeBlend(BlendMode.SCREEN, in_=blue[-1], in2=first)
    return region(*red, *green, *blue, first, both, **kwargs)


@filter
def sketch(amount: float = SKETCH_STRENGTH, **kwargs: Any) -> Filter:
    """A pencil sketch: dark gray lines where the picture has edges, on white paper.

    Parameters
    ----------
    amount : float, optional
        Line darkness; higher picks up fainter edges. Defaults to 2.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The sketch filter.

    Notes
    -----
    Flat shapes come out as their outline only; photos and gradients give the most pencil texture.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sketch = svg.filters.sketch()
    >>> [child.tag for child in sketch.children]
    ['feColorMatrix', 'feConvolveMatrix', 'feColorMatrix']
    """
    gray = FeColorMatrix(ColorMatrixType.MATRIX, list(REC709_LUMA) + [0, 0] + list(REC709_LUMA) + [0, 0] + list(REC709_LUMA) + [0, 0]
                         + list(ALPHA_ROW))
    edge = -amount
    edges = FeConvolveMatrix([edge, edge, edge, edge, 8 * amount, edge, edge, edge, edge], 3, divisor=1,
                             preserve_alpha=True, in_=gray)
    paper = FeColorMatrix(ColorMatrixType.MATRIX, [-1, 0, 0, 0, 1, 0, -1, 0, 0, 1, 0, 0, -1, 0, 1] + list(ALPHA_ROW),
                          in_=edges)
    return region(gray, edges, paper, margin="0%", extent="100%", **kwargs)


@filter
def frosted(amount: float = FROST_AMOUNT, *, seed: int = 0, **kwargs: Any) -> Filter:
    """Frosted glass: the element scattered by fine noise, softened and paled as if behind etched glass.

    Parameters
    ----------
    amount : float, optional
        Scatter distance in user units. Defaults to 4.
    seed : int, optional
        Noise seed. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The frosted filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> frosted = svg.filters.frosted()
    >>> frosted.children[1].tag
    'feDisplacementMap'
    """
    speckle = FeTurbulence(0.9, 1, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    scattered = FeDisplacementMap(2 * amount, Channel.R, Channel.G, in_=StandardInput.SOURCE_GRAPHIC, in2=speckle)
    soft = FeGaussianBlur(amount / 4, in_=scattered)
    pale = _diagonal((0.8, 0.8, 0.8), (0.2, 0.2, 0.22), in_=soft)
    return region(speckle, scattered, soft, pale, **kwargs)


@filter
def neon(color: ColorLike | None = None, *, blur: float = NEON_BLUR, **kwargs: Any) -> Filter:
    """A neon tube: a bright, pale core inside a wide glow of *color*.

    Parameters
    ----------
    color : Color or str, optional
        Glow color. Defaults to None, the element's own colors.
    blur : float, optional
        Radius of the tight glow; the wide one is three times as large. Defaults to 3.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The neon filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> neon = svg.filters.neon("magenta")
    >>> neon.children[-1].tag
    'feMerge'
    """
    if color is None:
        tint: Element = FeOffset(0, 0, in_=StandardInput.SOURCE_GRAPHIC)
        parts: list[Element] = [tint]
    else:
        fill = flood(color, 1.0, None, str(color))
        tint = FeComposite(CompositeOperator.IN, in_=fill, in2=StandardInput.SOURCE_ALPHA)
        parts = [fill, tint]
    wide = FeGaussianBlur(blur * 3, in_=tint)
    tight = FeGaussianBlur(blur, in_=tint)
    core = _diagonal((0.75, 0.75, 0.75), (0.25, 0.25, 0.25), in_=StandardInput.SOURCE_GRAPHIC)
    kwargs.setdefault("margin", WIDE_MARGIN)
    kwargs.setdefault("extent", WIDE_EXTENT)
    return region(*parts, wide, tight, core, FeMerge(wide, tight, tight, core), **kwargs)


@filter
def watercolor(scale: float = WATERCOLOR_SCALE, *, seed: int = 0, **kwargs: Any) -> Filter:
    """A watercolor wash: wobbly, bleeding edges, soft pigment and slightly richer colors.

    Parameters
    ----------
    scale : float, optional
        How far edges wander, in user units. Defaults to 8.
    seed : int, optional
        Noise seed. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The watercolor filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> watercolor = svg.filters.watercolor()
    >>> watercolor.children[0].get("numOctaves")
    4
    """
    paper = FeTurbulence(0.04, 4, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    bled = FeDisplacementMap(scale, Channel.R, Channel.G, in_=StandardInput.SOURCE_GRAPHIC, in2=paper)
    soft = FeGaussianBlur(scale / 10, in_=bled)
    pooled = FeComposite(CompositeOperator.ARITHMETIC, in_=soft, in2=soft, k1=0.6, k2=0.7)
    rich = FeColorMatrix(ColorMatrixType.SATURATE, 1.3, in_=pooled)
    return region(paper, bled, soft, pooled, rich, **kwargs)



@filter
def vintage(amount: float = VINTAGE_AMOUNT, **kwargs: Any) -> Filter:
    """An old print: sepia-toned, faded and darkened toward the edges.

    Parameters
    ----------
    amount : float, optional
        How aged, ``0..1``; 0 leaves the element unchanged. Defaults to 0.7.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The vintage filter.

    See Also
    --------
    faded : The fade without the sepia or the darker edges.

    Examples
    --------
    >>> import svgwriter as svg
    >>> vintage = svg.filters.vintage()
    >>> [child.tag for child in vintage.children]
    ['feColorMatrix', 'feGaussianBlur', 'feColorMatrix', 'feComposite']
    """
    amount = clamp01(amount)
    sepia = ((0.393, 0.769, 0.189), (0.349, 0.686, 0.168), (0.272, 0.534, 0.131))
    scale, lift = 1 - 0.25 * amount, 0.08 * amount
    rows: list[float] = []
    for index, weights in enumerate(sepia):
        row = [round(scale * (amount * weight + (1 - amount) * (column == index)), 6)
               for column, weight in enumerate(weights)]
        rows += row + [0.0, round(lift, 6)]
    tone = FeColorMatrix(ColorMatrixType.MATRIX, rows + list(ALPHA_ROW))
    edge = FeGaussianBlur(0.2, in_=StandardInput.SOURCE_ALPHA)
    shade = FeColorMatrix(ColorMatrixType.MATRIX, [0, 0, 0, 1, 0] * 3 + [0, 0, 0, 0, 1], in_=edge)
    edged = FeComposite(CompositeOperator.ARITHMETIC, in_=tone, in2=shade, k1=round(0.5 * amount, 6),
                        k2=round(1 - 0.5 * amount, 6))
    kwargs.setdefault("primitive_units", "objectBoundingBox")
    return region(tone, edge, shade, edged, margin="0%", extent="100%", **kwargs)


@filter
def cartoon(levels: int = CARTOON_LEVELS, *, edges: float = CARTOON_EDGES, **kwargs: Any) -> Filter:
    """A cartoon: flat bands of color, like cel shading, with dark ink lines along the edges.

    Parameters
    ----------
    levels : int, optional
        Color values per channel, 2 or more. Defaults to 4.
    edges : float, optional
        Darkness of the ink lines; higher picks up fainter edges, 0 leaves none. Defaults to 1.5.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The cartoon filter.

    See Also
    --------
    posterize : The bands without the lines.
    sketch : The lines without the color.

    Examples
    --------
    >>> import svgwriter as svg
    >>> cartoon = svg.filters.cartoon()
    >>> [child.tag for child in cartoon]
    ['feComponentTransfer', 'feColorMatrix', 'feConvolveMatrix', 'feColorMatrix', 'feComposite']
    """
    table = [round(value, 6) for value in staircase(levels)]
    flat = FeComponentTransfer(*(kind(TransferType.TABLE, table_values=table) for kind in (FeFuncR, FeFuncG, FeFuncB)),
                               in_=StandardInput.SOURCE_GRAPHIC)
    gray = FeColorMatrix(ColorMatrixType.MATRIX, _brightness_rows((1.0, 1.0, 1.0)), in_=StandardInput.SOURCE_GRAPHIC)
    edge = -edges
    lines = FeConvolveMatrix([edge, edge, edge, edge, 8 * edges, edge, edge, edge, edge], 3, divisor=1,
                             preserve_alpha=True, in_=gray)
    ink = FeColorMatrix(ColorMatrixType.MATRIX, [-1, 0, 0, 0, 1, 0, -1, 0, 0, 1, 0, 0, -1, 0, 1] + list(ALPHA_ROW),
                        in_=lines)
    inked = FeComposite(CompositeOperator.ARITHMETIC, in_=flat, in2=ink, k1=1)
    return region(flat, gray, lines, ink, inked, margin="0%", extent="100%", **kwargs)


@filter
def tint(color: ColorLike | None = None, amount: float = 1.0, **kwargs: Any) -> Filter:
    """A color overlay: the element painted *color* inside its shape, mixed with its own colors by *amount*.

    Parameters
    ----------
    color : Color or str, optional
        Overlay color. Defaults to None, the current theme's primary color.
    amount : float, optional
        How much of the overlay shows, ``0..1``; 1 is a flat silhouette in *color*. Defaults to 1.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The tint filter.

    See Also
    --------
    duotone : Recolor keeping the light and dark.

    Notes
    -----
    A color left to the theme is taken from :meth:`Theme.current <svgwriter.Theme.current>` when the filter is
    built, and rebuilt from the document's theme when a document with another palette writes it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> look = svg.filters.tint("tomato", 0.5)
    >>> look.children[0].get("flood-color"), look.children[-1].get("k3")
    ('tomato', 0.5)
    """
    from ...model.theme import Theme

    paint = color if color is not None else Theme.current().palette.primary
    fill = flood(paint, 1.0, None, str(paint))
    shape = FeComposite(CompositeOperator.IN, in_=fill, in2=StandardInput.SOURCE_ALPHA)
    amount = clamp01(amount)
    mixed = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=shape,
                        k2=round(1 - amount, 6), k3=round(amount, 6))
    return region(fill, shape, mixed, margin="0%", extent="100%", **kwargs)


@filter
def night_vision(noise: float = NIGHT_VISION_NOISE, *, seed: int = 0, **kwargs: Any) -> Filter:
    """Night vision goggles: a phosphor-green picture of the brightness, with sensor noise and dark corners.

    Parameters
    ----------
    noise : float, optional
        Strength of the noise, ``0..1``. Defaults to 0.3.
    seed : int, optional
        Noise seed. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The night-vision filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> night_vision = svg.filters.night_vision()
    >>> [child.tag for child in night_vision][:3]
    ['feColorMatrix', 'feTurbulence', 'feColorMatrix']
    """
    lift = NIGHT_VISION_LIFT
    green = FeColorMatrix(ColorMatrixType.MATRIX, _brightness_rows(NIGHT_VISION_TINT, (0.0, lift, 0.0)),
                          in_=StandardInput.SOURCE_GRAPHIC)
    static = FeTurbulence(0.9, 1, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    speckle = FeColorMatrix(ColorMatrixType.MATRIX, _brightness_rows(NIGHT_VISION_TINT), in_=static)
    noisy = FeComposite(CompositeOperator.ARITHMETIC, in_=green, in2=speckle, k2=1, k3=noise, k4=-noise / 2)
    inside = FeComposite(CompositeOperator.IN, in_=noisy, in2=StandardInput.SOURCE_ALPHA)
    return region(green, static, speckle, noisy, inside, margin="0%", extent="100%", **kwargs)


@filter
def thermal(colors: Sequence[ColorLike] = THERMAL_COLORS, **kwargs: Any) -> Filter:
    """A heat camera: the brightness mapped onto a ramp from cold black and purple to hot yellow and white.

    Any other ramp gives a gradient map: dark parts take the first color, bright parts the last.

    Parameters
    ----------
    colors : sequence of Color or str, optional
        The ramp, dark to bright; two or more. Defaults to a heat ramp (black, indigo, magenta, orange, yellow,
        pale yellow).
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The thermal filter.

    Raises
    ------
    ValueError
        If fewer than two colors are given.

    See Also
    --------
    duotone : A two-color map.

    Examples
    --------
    >>> import svgwriter as svg
    >>> look = svg.filters.thermal(["black", "red", "white"])
    >>> list(look.children[1].children[0].get("tableValues"))
    [0.0, 1.0, 1.0]
    """
    ramp = [as_color(color) for color in colors]
    if len(ramp) < 2:  # noqa: PLR2004
        raise ValueError("thermal needs two or more colors, dark to bright")
    gray = FeColorMatrix(ColorMatrixType.MATRIX, _brightness_rows((1.0, 1.0, 1.0)), in_=StandardInput.SOURCE_GRAPHIC)
    red, green, blue = ([round(value, 6) for value in channel] for channel in zip(*((c.r, c.g, c.b) for c in ramp), strict=True))
    mapped = FeComponentTransfer(red=FeFuncR(TransferType.TABLE, table_values=red),
                                 green=FeFuncG(TransferType.TABLE, table_values=green),
                                 blue=FeFuncB(TransferType.TABLE, table_values=blue), in_=gray)
    return region(gray, mapped, margin="0%", extent="100%", **kwargs)


@filter
def xray(**kwargs: Any) -> Filter:
    """An X-ray: the brightness turned inside out, dark parts glowing a cold blue-white on black.

    Parameters
    ----------
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The X-ray filter.

    See Also
    --------
    invert : The colors turned inside out, hue included.

    Examples
    --------
    >>> import svgwriter as svg
    >>> xray = svg.filters.xray()
    >>> xray.children[0].get("values")[4]
    0.78
    """
    rows = _brightness_rows(XRAY_TINT, invert=True)
    return region(FeColorMatrix(ColorMatrixType.MATRIX, rows), margin="0%", extent="100%", **kwargs)
