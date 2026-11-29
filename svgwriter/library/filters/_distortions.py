"""
Distortions: wave, ripple and displace push pixels around with noise; dilate and erode thicken and thin.
"""

from __future__ import annotations

from typing import Any

from ...model.elements import (
    Channel,
    FeDisplacementMap,
    FeMorphology,
    FeTurbulence,
    Filter,
    MorphologyOperator,
    StandardInput,
    TurbulenceType,
)
from ..preset import filter
from ._constants import (
    DISPLACE_FREQUENCY,
    DISPLACE_SCALE,
    MORPHOLOGY_RADIUS,
    RIPPLE_AMPLITUDE,
    RIPPLE_FREQUENCY,
    WAVE_AMPLITUDE,
    WAVE_LENGTH,
)
from ._parts import region

__all__ = ["dilate", "displace", "erode", "ripple", "wave"]


def _displaced(noise: FeTurbulence, scale: float, kwargs: dict[str, Any]) -> Filter:
    """The element with its pixels moved by up to *scale* / 2 units, read from *noise*'s red and green."""
    moved = FeDisplacementMap(scale, Channel.R, Channel.G, in_=StandardInput.SOURCE_GRAPHIC, in2=noise)
    return region(noise, moved, **kwargs)


@filter
def wave(amplitude: float = WAVE_AMPLITUDE, *, wavelength: float = WAVE_LENGTH, seed: int = 0,
         **kwargs: Any) -> Filter:
    """Wavy, as if seen through a flag: rows slide sideways along smooth, irregular waves.

    Parameters
    ----------
    amplitude : float, optional
        Largest sideways shift in user units. Defaults to 6.
    wavelength : float, optional
        Rough distance between wave crests, top to bottom, in user units. Defaults to 40.
    seed : int, optional
        Noise seed; other seeds give other waves. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The wave filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.filters.wave().children[0].get("baseFrequency")
    (0, 0.025)
    """
    noise = FeTurbulence((0, 1 / wavelength), 1, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    return _displaced(noise, 4 * amplitude, kwargs)


@filter
def ripple(amplitude: float = RIPPLE_AMPLITUDE, *, frequency: float = RIPPLE_FREQUENCY, seed: int = 0,
           **kwargs: Any) -> Filter:
    """Seen through rippling water: small, sharp-crested wobbles in every direction.

    Parameters
    ----------
    amplitude : float, optional
        Largest shift in user units. Defaults to 3.
    frequency : float, optional
        Ripples per user unit; higher is busier. Defaults to 0.08.
    seed : int, optional
        Noise seed. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The ripple filter.

    See Also
    --------
    displace : Softer, larger-scale distortion.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.filters.ripple().children[0].get("type"))
    'turbulence'
    """
    noise = FeTurbulence(frequency, 2, seed=seed, type=TurbulenceType.TURBULENCE)
    return _displaced(noise, 2 * amplitude, kwargs)


@filter
def displace(scale: float = DISPLACE_SCALE, *, frequency: float = DISPLACE_FREQUENCY, octaves: int = 2,
             seed: int = 0, **kwargs: Any) -> Filter:
    """A hand-drawn wobble: pixels pushed around by smooth fractal noise (``feDisplacementMap``).

    Parameters
    ----------
    scale : float, optional
        Displacement scale; pixels move up to half of it, in user units. Defaults to 10.
    frequency : float, optional
        Noise frequency; higher gives tighter wobbles. Defaults to 0.03.
    octaves : int, optional
        Noise octaves; more adds fine detail. Defaults to 2.
    seed : int, optional
        Noise seed. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The displacement filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.filters.displace(20).children[1].get("scale")
    20
    """
    noise = FeTurbulence(frequency, octaves, seed=seed, type=TurbulenceType.FRACTAL_NOISE)
    return _displaced(noise, scale, kwargs)


@filter
def dilate(radius: float = MORPHOLOGY_RADIUS, **kwargs: Any) -> Filter:
    """Thicker: every shape, stroke and glyph grows by *radius* units, corners squaring off.

    Parameters
    ----------
    radius : float, optional
        Growth in user units. Defaults to 1.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The dilate filter.

    See Also
    --------
    erode : The opposite.
    outline : A ring in one color around the shape.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.filters.dilate(2).children[0].get("operator"))
    'dilate'
    """
    return region(FeMorphology(MorphologyOperator.DILATE, radius), **kwargs)


@filter
def erode(radius: float = MORPHOLOGY_RADIUS, **kwargs: Any) -> Filter:
    """Thinner: every shape, stroke and glyph shrinks by *radius* units; thin parts can vanish.

    Parameters
    ----------
    radius : float, optional
        Shrinkage in user units. Defaults to 1.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The erode filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.filters.erode().children[0].get("operator"))
    'erode'
    """
    return region(FeMorphology(MorphologyOperator.ERODE, radius), **kwargs)
