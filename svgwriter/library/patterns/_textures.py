"""
Noise and textures as paints: turbulence, grain, paper, clouds, marble and wood (loaded on the first lookup).

Each is a large tile of a filtered rectangle: ``<feTurbulence>`` noise, stitched at the tile's edges, decides where
a color shows. The SVG is small and resolution-free; PNG and the other raster outputs draw the filtered tile, and
formats without filters show the plain colors. The tiles are 512 units wide by default, so most shapes hold a
single one.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Literal

from ...model.color.color import as_color
from ...model.elements import (
    ColorMatrixType,
    CompositeOperator,
    FeColorMatrix,
    FeComponentTransfer,
    FeComposite,
    FeFuncA,
    FeTurbulence,
    Filter,
    Pattern,
    Rect,
    StandardInput,
    TransferType,
    TurbulenceType,
)
from ..registry import pattern
from ._constants import (
    CLOUDS,
    GRAIN_AMOUNT,
    MARBLE,
    PAPER,
    PAPER_BLOTCH,
    PAPER_FIBER,
    ROLE,
    TEXTURE_TILE,
    TURBULENCE_CONTRAST,
    TURBULENCE_SCALE,
    WOOD,
    WOOD_RINGS,
)
from ._tile import ink, tile

if TYPE_CHECKING:
    from ...types import ColorLike, RoleLike

__all__ = ["clouds", "grain", "marble", "paper", "turbulence", "wood"]

NoiseKind = Literal["fractal", "turbulence"]
RED_TO_ALPHA = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0)


def _tile_filter(*primitives: Any) -> Filter:
    """A filter of *primitives* covering exactly the tile, computed in sRGB."""
    return Filter(*primitives, x="0%", y="0%", width="100%", height="100%", color_interpolation_filters="sRGB")


def _frequency(size: float, scale: float | tuple[float, float]) -> tuple[float, float]:
    """Base frequencies near ``1 / scale`` that fit a whole number of waves across a *size* tile, so it repeats."""
    across, down = scale if isinstance(scale, tuple) else (scale, scale)
    if min(across, down) <= 0:
        raise ValueError(f"scale must be positive, got {scale}")
    return (max(1, round(size / across)) / size, max(1, round(size / down)) / size)


def _noise(size: float, scale: float | tuple[float, float], octaves: int, kind: NoiseKind, seed: int) -> FeTurbulence:
    if octaves < 1:
        raise ValueError(f"octaves must be at least 1, got {octaves}")
    if kind not in ("fractal", "turbulence"):
        raise ValueError(f"kind is 'fractal' or 'turbulence', got {kind!r}")
    noise_type = TurbulenceType.FRACTAL_NOISE if kind == "fractal" else TurbulenceType.TURBULENCE
    return FeTurbulence(_frequency(size, scale), int(octaves), seed=seed, stitch_tiles=True, type=noise_type)


def _mask(size: float, scale: float | tuple[float, float], octaves: int, kind: NoiseKind, seed: int, *,
          slope: float = 1.0, intercept: float = 0.0, table: Sequence[float] | None = None) -> Filter:
    """A filter keeping the element where the noise is strong: its red channel, reshaped, becomes the alpha."""
    noise = _noise(size, scale, octaves, kind, seed)
    alpha = FeColorMatrix(ColorMatrixType.MATRIX, list(RED_TO_ALPHA), in_=noise)
    shaped = FeFuncA(TransferType.TABLE, table_values=list(table)) if table is not None else FeFuncA(
        TransferType.LINEAR, slope=slope, intercept=intercept)
    transfer = FeComponentTransfer(alpha=shaped, in_=alpha)
    kept = FeComposite(CompositeOperator.IN, in_=StandardInput.SOURCE_GRAPHIC, in2=transfer)
    return _tile_filter(noise, alpha, transfer, kept)


def _layer(paint: Rect, mask: Filter) -> Rect:
    paint.filter = mask
    return paint


@pattern
def turbulence(*, scale: float = TURBULENCE_SCALE, octaves: int = 3, kind: NoiseKind = "fractal", seed: int = 0,
               mono: bool = True, contrast: float = TURBULENCE_CONTRAST, size: float = TEXTURE_TILE,
               color: ColorLike | None = None, role: RoleLike | None = ROLE, background: ColorLike | None = None,
               **kwargs: Any) -> Pattern:
    """Smooth noise as a paint: soft clouds of one color (``mono``) or of every color, repeating seamlessly.

    Parameters
    ----------
    scale : float, optional
        Size of the largest features, in user units. Defaults to 24.
    octaves : int, optional
        Layers of finer detail on top, at least 1. Defaults to 3.
    kind : {"fractal", "turbulence"}, optional
        ``"fractal"`` gives soft, even clouds; ``"turbulence"`` sharper veins and ripples. Defaults to
        ``"fractal"``.
    seed : int, optional
        Random seed; equal seeds give equal noise. Defaults to 0.
    mono : bool, optional
        True shows `color` (or the theme `role`) wherever the noise is strong; False shows the noise's own colors.
        Defaults to True.
    contrast : float, optional
        How sharply a mono noise goes from clear to solid: 1 is soft, 3 nearly black and white. Defaults to 1.5.
    size : float, optional
        Side of the repeating tile, in user units; the features are fitted so a whole number spans it. Defaults
        to 512.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The noise paint.

    Raises
    ------
    ValueError
        If *scale* is not positive, *octaves* is below 1 or *kind* is unknown.

    See Also
    --------
    noise : Square specks of random opacity, drawn without filters.
    grain : Fine film grain.

    Examples
    --------
    >>> import svgwriter as svg
    >>> paint = svg.patterns.turbulence(scale=32, kind="turbulence", seed=2)
    >>> noise = paint[0].filter.element.children[0]
    >>> noise.get("stitchTiles"), noise.get("baseFrequency")
    ('stitch', (0.03125, 0.03125))
    """
    if mono:
        middle = 0.5 if kind == "fractal" else 0.25
        mask = _mask(size, scale, octaves, kind, seed, slope=2 * contrast, intercept=0.5 - 2 * contrast * middle)
        return tile(size, size, [_layer(ink(Rect(0, 0, size, size), color, role), mask)],
                    background=background, **kwargs)
    noise = _noise(size, scale, octaves, kind, seed)
    opaque = FeColorMatrix(ColorMatrixType.MATRIX, [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1],
                           in_=noise)
    paint = Rect(0, 0, size, size, fill="black", filter=_tile_filter(noise, opaque))
    return tile(size, size, [paint], background=background, **kwargs)


@pattern
def grain(*, amount: float = GRAIN_AMOUNT, seed: int = 0, size: float = TEXTURE_TILE / 4,
          color: ColorLike | None = None, role: RoleLike | None = ROLE, background: ColorLike | None = None,
          **kwargs: Any) -> Pattern:
    """Fine film grain: a light dusting of tiny specks, to lay over flat colors.

    Parameters
    ----------
    amount : float, optional
        Strength of the grain, ``0..1``. Defaults to 0.35.
    seed : int, optional
        Random seed. Defaults to 0.
    size : float, optional
        Side of the repeating tile. Defaults to 128.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The grain paint.

    See Also
    --------
    svgwriter.library.filters.grain : Grain as a filter over any element.

    Examples
    --------
    >>> import svgwriter as svg
    >>> grain = svg.patterns.grain(seed=1)
    >>> grain[0].filter.element.children[0].get("baseFrequency")
    (0.7109375, 0.7109375)
    """
    mask = _mask(size, 1.4, 2, "fractal", seed, slope=4 * amount, intercept=-1.6 * amount)
    return tile(size, size, [_layer(ink(Rect(0, 0, size, size), color, role), mask)], background=background,
                **kwargs)


@pattern
def paper(color: ColorLike = PAPER, *, seed: int = 0, size: float = TEXTURE_TILE, **kwargs: Any) -> Pattern:
    """Paper: a sheet of *color* with fine fibers and faint blotches.

    Parameters
    ----------
    color : Color or str, optional
        The paper's color. Defaults to a warm off-white.
    seed : int, optional
        Random seed. Defaults to 0.
    size : float, optional
        Side of the repeating tile. Defaults to 512.
    **kwargs
        Forwarded to :class:`~svgwriter.Pattern`.

    Returns
    -------
    Pattern
        The paper paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sheet = svg.patterns.paper("#fdfbf7")
    >>> sheet[0].get("fill").hex, len(sheet.children)
    ('#fdfbf7', 3)
    """
    base = as_color(color)
    fibers = _mask(size, PAPER_FIBER, 4, "turbulence", seed, slope=1.1, intercept=-0.25)
    blotches = _mask(size, PAPER_BLOTCH, 3, "fractal", seed + 1, slope=1.2, intercept=-0.45)
    shade = base.darken(0.25)
    return tile(size, size, [_layer(Rect(0, 0, size, size, fill=shade, fill_opacity=0.35), fibers),
                             _layer(Rect(0, 0, size, size, fill=shade, fill_opacity=0.3), blotches)],
                background=base, **kwargs)


@pattern
def clouds(color: ColorLike = CLOUDS[0], background: ColorLike = CLOUDS[1], *, scale: float = 64.0, seed: int = 0,
           size: float = TEXTURE_TILE, **kwargs: Any) -> Pattern:
    """Clouds: soft billows of *color* drifting over a *background* sky.

    Parameters
    ----------
    color : Color or str, optional
        Cloud color. Defaults to white.
    background : Color or str, optional
        Sky color. Defaults to a summer blue.
    scale : float, optional
        Size of the largest clouds. Defaults to 64.
    seed : int, optional
        Random seed. Defaults to 0.
    size : float, optional
        Side of the repeating tile. Defaults to 512.
    **kwargs
        Forwarded to :class:`~svgwriter.Pattern`.

    Returns
    -------
    Pattern
        The cloud paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> clouds = svg.patterns.clouds()
    >>> clouds[0].get("fill")
    '#4a8fd8'
    """
    mask = _mask(size, scale, 5, "fractal", seed, slope=3.2, intercept=-1.35)
    return tile(size, size, [_layer(Rect(0, 0, size, size, fill=color), mask)], background=background, **kwargs)


@pattern
def marble(color: ColorLike = MARBLE[0], background: ColorLike = MARBLE[1], *, scale: float = 96.0, seed: int = 0,
           size: float = TEXTURE_TILE, **kwargs: Any) -> Pattern:
    """Marble: thin winding veins of *color* through pale *background* stone.

    Parameters
    ----------
    color : Color or str, optional
        Vein color. Defaults to a cool gray.
    background : Color or str, optional
        Stone color. Defaults to an off-white.
    scale : float, optional
        Size of the veins' sweeps. Defaults to 96.
    seed : int, optional
        Random seed. Defaults to 0.
    size : float, optional
        Side of the repeating tile. Defaults to 512.
    **kwargs
        Forwarded to :class:`~svgwriter.Pattern`.

    Returns
    -------
    Pattern
        The marble paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> marble = svg.patterns.marble("#3b2f2f", "#f4ede4")
    >>> marble[0].get("fill")
    '#f4ede4'
    """
    veins = _mask(size, scale, 4, "turbulence", seed, table=(0, 0.85, 0.1, 0, 0, 0.35, 0, 0, 0, 0))
    haze = _mask(size, scale / 2, 3, "fractal", seed + 1, slope=0.8, intercept=-0.3)
    return tile(size, size, [_layer(Rect(0, 0, size, size, fill=color, fill_opacity=0.5), haze),
                             _layer(Rect(0, 0, size, size, fill=color), veins)],
                background=background, **kwargs)


@pattern
def wood(color: ColorLike = WOOD[0], background: ColorLike = WOOD[1], *, scale: float = 24.0, angle: float = 0.0,
         seed: int = 0, size: float = TEXTURE_TILE, **kwargs: Any) -> Pattern:
    """Wood: wavy grain lines of *color* along planks of *background*.

    Parameters
    ----------
    color : Color or str, optional
        Grain color. Defaults to a dark brown.
    background : Color or str, optional
        Wood color. Defaults to a honey oak.
    scale : float, optional
        Spacing of the grain lines across the planks; along them the grain runs ten times longer. Defaults to 24.
    angle : float, optional
        Direction of the grain in degrees; 0 runs it left to right. Defaults to 0.
    seed : int, optional
        Random seed. Defaults to 0.
    size : float, optional
        Side of the repeating tile. Defaults to 512.
    **kwargs
        Forwarded to :class:`~svgwriter.Pattern`.

    Returns
    -------
    Pattern
        The wood paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> wood = svg.patterns.wood(angle=90)
    >>> wood.get("patternTransform")
    'rotate(90)'
    """
    grain_lines = _mask(size, (scale * 10, scale), 3, "fractal", seed, table=WOOD_RINGS)
    return tile(size, size, [_layer(Rect(0, 0, size, size, fill=color, fill_opacity=0.55), grain_lines)],
                angle=angle, background=background, **kwargs)
