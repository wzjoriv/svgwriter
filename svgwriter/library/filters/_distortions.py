"""
Distortions: wave, ripple and displace push pixels around with noise; dilate and erode thicken and thin;
glitch splits the outline into jumping colored copies.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...model.elements import (
    Channel,
    CompositeOperator,
    FeComposite,
    FeDisplacementMap,
    FeFlood,
    FeMerge,
    FeMorphology,
    FeOffset,
    FeTurbulence,
    Filter,
    MorphologyOperator,
    StandardInput,
    TurbulenceType,
)
from ...model.elements.core import Element
from ..registry import filter
from ._constants import (
    DISPLACE_FREQUENCY,
    DISPLACE_SCALE,
    GLITCH_COLORS,
    GLITCH_DURATION,
    GLITCH_SHIFT,
    GLITCH_STEPS,
    MORPHOLOGY_RADIUS,
    RIPPLE_AMPLITUDE,
    RIPPLE_FREQUENCY,
    WAVE_AMPLITUDE,
    WAVE_LENGTH,
    WIDE_EXTENT,
    WIDE_MARGIN,
)
from ._parts import region

if TYPE_CHECKING:
    from ...types import ColorLike

__all__ = ["dilate", "displace", "erode", "glitch", "ripple", "wave"]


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
    >>> wave = svg.filters.wave()
    >>> wave.children[0].get("baseFrequency")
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
    >>> ripple = svg.filters.ripple()
    >>> str(ripple.children[0].get("type"))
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
    >>> displace = svg.filters.displace(20)
    >>> displace.children[1].get("scale")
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
    >>> dilate = svg.filters.dilate(2)
    >>> str(dilate.children[0].get("operator"))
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
    >>> erode = svg.filters.erode()
    >>> str(erode.children[0].get("operator"))
    'erode'
    """
    return region(FeMorphology(MorphologyOperator.ERODE, radius), **kwargs)


@filter
def glitch(shift: float = GLITCH_SHIFT, *, colors: tuple[ColorLike, ColorLike] = GLITCH_COLORS, animate: bool = True,
           **kwargs: Any) -> Filter:
    """A digital glitch: two colored copies of the outline jump apart and back behind the element.

    Parameters
    ----------
    shift : float, optional
        Largest sideways jump of a copy, in user units. Defaults to 3.
    colors : tuple of two Color or str, optional
        Colors of the copies, shifted right and left. Defaults to red and cyan.
    animate : bool, optional
        Jitter the copies (an SMIL loop inside the filter, so it plays in browsers, GIFs and videos). Defaults
        to True.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The glitch filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> error = svg.text("Error", x=0, y=30, font_size=30, filter=svg.filters.glitch())
    >>> sum(child.tag == "feOffset" for child in error.get("filter").element)
    2
    >>> svg.circle(10, 10, 8).effect.glitch(animate=False).get("filter").element.children[2].children
    []
    """
    primitives: list[Element] = []
    copies = []
    for color, sign in zip(colors, (1, -1), strict=True):
        fill = FeFlood(color)
        copy = FeComposite(CompositeOperator.IN, in_=fill, in2=StandardInput.SOURCE_ALPHA)
        moved = FeOffset(round(sign * shift * GLITCH_STEPS[0], 3), 0, in_=copy)
        if animate:
            from ...model.elements.animation import Animate

            values = ";".join(f"{round(sign * shift * step, 3) + 0.0:g}" for step in GLITCH_STEPS)
            moved.add(Animate(attribute_name="dx", values=values, dur=GLITCH_DURATION, repeat_count="indefinite",
                                 calc_mode="discrete"))
        primitives += [fill, copy, moved]
        copies.append(moved)
    kwargs.setdefault("margin", WIDE_MARGIN)
    kwargs.setdefault("extent", WIDE_EXTENT)
    return region(*primitives, FeMerge(*copies, StandardInput.SOURCE_GRAPHIC), **kwargs)
