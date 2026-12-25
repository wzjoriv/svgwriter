"""
Surface filters: grain, paper, duotone and lighting (bevel, relief).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ...model.color.color import as_color
from ...model.elements import (
    ColorMatrixType,
    CompositeOperator,
    FeColorMatrix,
    FeComposite,
    FeDiffuseLighting,
    FeDistantLight,
    FeGaussianBlur,
    FeSpecularLighting,
    FeTurbulence,
    Filter,
    StandardInput,
    TurbulenceType,
)
from ..registry import filter
from ._constants import (
    ALPHA_ROW,
    GRAIN_AMOUNT,
    GRAIN_FREQUENCY,
    LIGHT_AZIMUTH,
    LIGHT_ELEVATION,
    PAPER_ELEVATION,
    PAPER_FREQUENCY,
    PAPER_ROUGHNESS,
    REC709_LUMA,
    SPECULAR_CONSTANT,
    SPECULAR_EXPONENT,
    SURFACE_SCALE,
)
from ._parts import region

if TYPE_CHECKING:
    from ...types import ColorLike

__all__ = ["bevel", "duotone", "grain", "paper", "relief"]


@filter
def grain(amount: float = GRAIN_AMOUNT, *, frequency: float = GRAIN_FREQUENCY, seed: int = 0,
          **kwargs: Any) -> Filter:
    """Film grain: gray fractal noise mixed into the element's colors, inside its shape.

    Parameters
    ----------
    amount : float, optional
        Strength of the noise, ``0..1``. Defaults to 0.25.
    frequency : float, optional
        Noise frequency; higher is finer. Defaults to 0.8.
    seed : int, optional
        Noise seed; equal seeds give equal grain. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The grain filter.

    See Also
    --------
    svgwriter.library.patterns.noise : Noise as a paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> grain = svg.filters.grain(seed=4)
    >>> grain.children[0].get("seed")
    4
    """
    noise = FeTurbulence(frequency, 2, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    gray = FeColorMatrix(ColorMatrixType.SATURATE, 0, in_=noise)
    mixed = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=gray, k2=1, k3=amount,
                        k4=-amount / 2)
    inside = FeComposite(CompositeOperator.IN, in_=mixed, in2=StandardInput.SOURCE_ALPHA)
    return region(noise, gray, mixed, inside, margin="0%", extent="100%", **kwargs)


@filter
def paper(roughness: float = PAPER_ROUGHNESS, *, frequency: float = PAPER_FREQUENCY, seed: int = 0,
          azimuth: float = LIGHT_AZIMUTH, **kwargs: Any) -> Filter:
    """Printed on rough paper: the fibers of the sheet catch a raking light across the element's colors.

    Parameters
    ----------
    roughness : float, optional
        Height of the fibers; 0 is smooth paper. Defaults to 0.8.
    frequency : float, optional
        Noise frequency of the fibers; higher is finer. Defaults to 0.9.
    seed : int, optional
        Noise seed. Defaults to 0.
    azimuth : float, optional
        Direction the light comes from, in degrees. Defaults to 225 (top left).
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The paper filter.

    See Also
    --------
    grain : Flat film grain instead of lit fibers.

    Examples
    --------
    >>> import svgwriter as svg
    >>> paper = svg.filters.paper()
    >>> [child.tag for child in paper]
    ['feTurbulence', 'feDiffuseLighting', 'feComposite', 'feComposite']
    """
    fibers = FeTurbulence(frequency, 3, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    light = FeDiffuseLighting(FeDistantLight(azimuth=azimuth, elevation=PAPER_ELEVATION), in_=fibers,
                              surface_scale=roughness, diffuse_constant=1, lighting_color="white")
    sheet = FeComposite(CompositeOperator.IN, in_=light, in2=StandardInput.SOURCE_ALPHA)
    lit = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=sheet,
                      k1=round(1 / math.sin(math.radians(PAPER_ELEVATION)), 6))
    return region(fibers, light, sheet, lit, margin="0%", extent="100%", **kwargs)


@filter
def duotone(dark: ColorLike | None = None, light: ColorLike | None = None, **kwargs: Any) -> Filter:
    """Recolor by brightness: shadows take *dark*, highlights *light*, the rest a blend of the two.

    Parameters
    ----------
    dark : Color or str, optional
        Color of black. Defaults to None, the current theme's primary color.
    light : Color or str, optional
        Color of white. Defaults to None, the current theme's accent color.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The duotone filter.

    Notes
    -----
    Colors left to the theme are taken from :meth:`Theme.current <svgwriter.Theme.current>` when the filter
    is built, and rebuilt from the document's theme when a document with another palette writes it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> duotone = svg.filters.duotone("black", "white")
    >>> len(duotone.children[0].get("values"))
    20
    """
    from ...model.theme import Theme

    palette = Theme.current().palette
    low = as_color(dark if dark is not None else palette.primary)
    high = as_color(light if light is not None else palette.accent)
    rows: list[float] = []
    for start, stop in zip((low.r, low.g, low.b), (high.r, high.g, high.b), strict=True):
        rows += [(stop - start) * weight for weight in REC709_LUMA] + [0.0, start]
    return region(FeColorMatrix(ColorMatrixType.MATRIX, rows + list(ALPHA_ROW)), **kwargs)


def _lit(rim: FeGaussianBlur, light: FeDiffuseLighting | FeSpecularLighting, kwargs: dict[str, Any]) -> Filter:
    """*light* falling on the shape inside its outline: added to its colors (specular) or multiplying them."""
    inside = FeComposite(CompositeOperator.IN, in_=light, in2=StandardInput.SOURCE_ALPHA)
    if isinstance(light, FeSpecularLighting):
        lit = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=inside, k2=1, k3=1)
    else:
        lit = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=inside, k1=1)
    return region(rim, light, inside, lit, **kwargs)


@filter
def bevel(depth: float = SURFACE_SCALE, *, azimuth: float = LIGHT_AZIMUTH, elevation: float = LIGHT_ELEVATION,
          shine: float = SPECULAR_EXPONENT, color: ColorLike = "white", **kwargs: Any) -> Filter:
    """A glossy raised edge: a specular highlight on the rounded rim of the shape.

    Parameters
    ----------
    depth : float, optional
        Height of the rim (the surface scale). Defaults to 3.
    azimuth : float, optional
        Direction the light comes from, in degrees. Defaults to 225 (top left).
    elevation : float, optional
        Height of the light above the page, in degrees. Defaults to 45.
    shine : float, optional
        Specular exponent; higher is a tighter highlight. Defaults to 20.
    color : Color or str, optional
        Light color. Defaults to ``"white"``.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The bevel filter.

    See Also
    --------
    relief : Matte shading instead of a highlight.

    Examples
    --------
    >>> import svgwriter as svg
    >>> bevel = svg.filters.bevel()
    >>> bevel.children[1].tag
    'feSpecularLighting'
    """
    rim = FeGaussianBlur(depth / 2, in_=StandardInput.SOURCE_ALPHA)
    light = FeSpecularLighting(FeDistantLight(azimuth=azimuth, elevation=elevation), in_=rim, surface_scale=depth,
                               specular_constant=SPECULAR_CONSTANT, specular_exponent=shine, lighting_color=color)
    return _lit(rim, light, kwargs)


@filter
def relief(depth: float = SURFACE_SCALE, *, azimuth: float = LIGHT_AZIMUTH, elevation: float = LIGHT_ELEVATION,
           color: ColorLike = "white", **kwargs: Any) -> Filter:
    """Matte shading of a raised shape lit from one side.

    Parameters
    ----------
    depth, azimuth, elevation, color, **kwargs
        As for :func:`bevel`.

    Returns
    -------
    Filter
        The relief filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> relief = svg.filters.relief()
    >>> relief.children[1].tag
    'feDiffuseLighting'
    """
    rim = FeGaussianBlur(depth / 2, in_=StandardInput.SOURCE_ALPHA)
    light = FeDiffuseLighting(FeDistantLight(azimuth=azimuth, elevation=elevation), in_=rim, surface_scale=depth,
                              diffuse_constant=1, lighting_color=color)
    return _lit(rim, light, kwargs)
