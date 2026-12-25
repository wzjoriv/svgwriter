"""
Blurs, glows and shadows: blur, glow, inner_glow, bloom, soft_focus, drop_shadow, elevation, inner_shadow and
long_shadow.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ..._internal._typing import Opacity
from ...model.elements import (
    BlendMode,
    ColorMatrixType,
    CompositeOperator,
    FeBlend,
    FeColorMatrix,
    FeComponentTransfer,
    FeComposite,
    FeFuncB,
    FeFuncG,
    FeFuncR,
    FeGaussianBlur,
    FeMerge,
    FeOffset,
    Filter,
    StandardInput,
    TransferType,
)
from ...model.elements.core import Element
from ..registry import filter
from ._constants import (
    BLOOM_RADIUS,
    BLOOM_STRENGTH,
    BLOOM_THRESHOLD,
    DEFAULT_BLUR,
    DEFAULT_OFFSET,
    ELEVATION_AMBIENT,
    ELEVATION_KEY,
    ELEVATION_REGION,
    FALLBACK_GLOW,
    FALLBACK_SHADOW,
    INNER_GLOW_RADIUS,
    LONG_SHADOW_EXTENT,
    LONG_SHADOW_LENGTH,
    SHADOW_ROLE,
    SOFT_FOCUS_AMOUNT,
    SOFT_FOCUS_RADIUS,
    WIDE_EXTENT,
    WIDE_MARGIN,
)
from ._parts import flood, region

if TYPE_CHECKING:
    from ...types import ColorLike, RoleLike

__all__ = ["bloom", "blur", "drop_shadow", "elevation", "glow", "inner_glow", "inner_shadow", "long_shadow", "soft_focus"]


@filter
def blur(radius: float | tuple[float, float] = DEFAULT_BLUR, **kwargs: Any) -> Filter:
    """A Gaussian blur; a pair ``(x, y)`` blurs along one axis more than the other, as in motion blur.

    Parameters
    ----------
    radius : float or (float, float), optional
        Standard deviation, in user units. Defaults to 2.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The filter; ``element.filter = svg.filters.blur()`` puts it into ``<defs>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> blur = svg.filters.blur((6, 0))
    >>> blur.children[0].get("stdDeviation")
    (6, 0)
    """
    return region(FeGaussianBlur(radius), **kwargs)


@filter
def glow(radius: float = DEFAULT_BLUR, *, color: ColorLike | None = None, opacity: Opacity = 1.0,
         **kwargs: Any) -> Filter:
    """A soft halo under the element, in its own colors or in *color*.

    Parameters
    ----------
    radius : float, optional
        Standard deviation of the halo. Defaults to 2.
    color : Color or str, optional
        Halo color. Defaults to None, which blurs the element's own colors.
    opacity : float, optional
        Halo opacity when `color` is given. Defaults to 1.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The glow filter.

    See Also
    --------
    drop_shadow : An offset, tinted shadow.

    Examples
    --------
    >>> import svgwriter as svg
    >>> glow = svg.filters.glow(3)
    >>> [child.tag for child in glow.children]
    ['feGaussianBlur', 'feMerge']
    >>> glow = svg.filters.glow(3, color="gold")
    >>> [child.tag for child in glow.children]
    ['feGaussianBlur', 'feFlood', 'feComposite', 'feMerge']
    """
    kwargs.setdefault("margin", WIDE_MARGIN)
    kwargs.setdefault("extent", WIDE_EXTENT)
    if color is None:
        halo = FeGaussianBlur(radius, in_=StandardInput.SOURCE_GRAPHIC)
        return region(halo, FeMerge(halo, StandardInput.SOURCE_GRAPHIC), **kwargs)
    blurred = FeGaussianBlur(radius, in_=StandardInput.SOURCE_ALPHA)
    tint = flood(color, opacity, None, str(color))
    halo = FeComposite(CompositeOperator.IN, in_=tint, in2=blurred)
    return region(blurred, tint, halo, FeMerge(halo, StandardInput.SOURCE_GRAPHIC), **kwargs)


@filter
def inner_glow(radius: float = INNER_GLOW_RADIUS, *, color: ColorLike | None = None, opacity: Opacity = 1.0,
               **kwargs: Any) -> Filter:
    """A soft light along the inside of the edge, fading toward the middle, as if the shape were lit from within.

    Parameters
    ----------
    radius : float, optional
        How far the glow reaches in from the edge (its blur). Defaults to 4.
    color : Color or str, optional
        Glow color. Defaults to None, white.
    opacity : float, optional
        Glow opacity, on top of the color's own alpha. Defaults to 1.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The inner-glow filter.

    See Also
    --------
    glow : A halo outside the shape.
    inner_shadow : A dark, offset shade inside the shape.

    Examples
    --------
    >>> import svgwriter as svg
    >>> inner_glow = svg.filters.inner_glow(color="gold")
    >>> [child.tag for child in inner_glow]
    ['feGaussianBlur', 'feComposite', 'feFlood', 'feComposite', 'feMerge']
    """
    blurred = FeGaussianBlur(radius, in_=StandardInput.SOURCE_ALPHA)
    rim = FeComposite(CompositeOperator.OUT, in_=StandardInput.SOURCE_ALPHA, in2=blurred)
    tint = flood(color, opacity, None, FALLBACK_GLOW)
    light = FeComposite(CompositeOperator.IN, in_=tint, in2=rim)
    return region(blurred, rim, tint, light, FeMerge(StandardInput.SOURCE_GRAPHIC, light), margin="0%",
                  extent="100%", **kwargs)


@filter
def bloom(radius: float = BLOOM_RADIUS, *, threshold: float = BLOOM_THRESHOLD, strength: float = BLOOM_STRENGTH,
          **kwargs: Any) -> Filter:
    """Light bleeding out of the bright parts: highlights glow and spill softly over their surroundings.

    Parameters
    ----------
    radius : float, optional
        How far the light spreads (its blur). Defaults to 6.
    threshold : float, optional
        Brightness of a channel above which it glows, ``0..1``. Defaults to 0.5.
    strength : float, optional
        How much of the glow is added back. Defaults to 1.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The bloom filter.

    See Also
    --------
    glow : A halo of every color, not only the bright ones.

    Examples
    --------
    >>> import svgwriter as svg
    >>> bloom = svg.filters.bloom()
    >>> [child.tag for child in bloom]
    ['feComponentTransfer', 'feColorMatrix', 'feGaussianBlur', 'feComposite']
    """
    slope = 1 / max(1 - threshold, 1e-6)
    cut, lift = round(slope, 6), round(-threshold * slope, 6)
    bright = FeComponentTransfer(*(kind(TransferType.LINEAR, slope=cut, intercept=lift) for kind in (FeFuncR, FeFuncG, FeFuncB)),
                                 in_=StandardInput.SOURCE_GRAPHIC)
    shining = FeColorMatrix(ColorMatrixType.MATRIX, [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 1, 1, 0, 0],
                            in_=bright)
    spread = FeGaussianBlur(radius, in_=shining)
    lit = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=spread, k2=1, k3=strength)
    kwargs.setdefault("margin", WIDE_MARGIN)
    kwargs.setdefault("extent", WIDE_EXTENT)
    return region(bright, shining, spread, lit, **kwargs)


@filter
def soft_focus(radius: float = SOFT_FOCUS_RADIUS, *, amount: float = SOFT_FOCUS_AMOUNT, **kwargs: Any) -> Filter:
    """A dreamy soft focus: a blurred copy mixed in, keeping the bright parts glowing and the detail underneath.

    Parameters
    ----------
    radius : float, optional
        Blur of the soft copy. Defaults to 3.
    amount : float, optional
        How much of the soft copy is mixed in, ``0..1``; 0 leaves the element. Defaults to 0.5.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The soft-focus filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> soft_focus = svg.filters.soft_focus()
    >>> str(soft_focus.children[-1].get("mode"))
    'lighten'
    """
    soft = FeGaussianBlur(radius, in_=StandardInput.SOURCE_GRAPHIC)
    mixed = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=soft,
                        k2=round(1 - amount, 6), k3=round(amount, 6))
    return region(soft, mixed, FeBlend(BlendMode.LIGHTEN, in_=mixed, in2=StandardInput.SOURCE_GRAPHIC), **kwargs)


@filter
def drop_shadow(dx: float = DEFAULT_OFFSET, dy: float = DEFAULT_OFFSET, *, blur: float = DEFAULT_BLUR,
                color: ColorLike | None = None, opacity: Opacity = 1.0, role: RoleLike | None = SHADOW_ROLE,
                **kwargs: Any) -> Filter:
    """A blurred, offset, tinted copy of the element's shape, under the element.

    Parameters
    ----------
    dx, dy : float, optional
        Shadow offset. Defaults to 2.
    blur : float, optional
        Standard deviation of the blur. Defaults to 2.
    color : Color or str, optional
        Shadow color. Defaults to None, which takes the theme `role`.
    opacity : float, optional
        Shadow opacity, on top of the color's own alpha. Defaults to 1.
    role : str, Role or None, optional
        Theme role giving the ``flood-color`` when no `color` is given. Defaults to ``"filter.shadow"`` (the
        palette's translucent shadow color).
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The shadow filter.

    See Also
    --------
    inner_shadow : A shadow inside the shape.
    long_shadow : A hard shadow stretched along a direction.

    Examples
    --------
    >>> import svgwriter as svg
    >>> shadow = svg.filters.drop_shadow(3, 3, blur=1, color="navy", opacity=0.4)
    >>> [child.tag for child in shadow.children]
    ['feGaussianBlur', 'feOffset', 'feFlood', 'feComposite', 'feMerge']
    """
    kwargs.setdefault("margin", WIDE_MARGIN)
    kwargs.setdefault("extent", WIDE_EXTENT)
    blurred = FeGaussianBlur(blur, in_=StandardInput.SOURCE_ALPHA)
    offset = FeOffset(dx, dy, in_=blurred)
    tint = flood(color, opacity, role, FALLBACK_SHADOW)
    shadow = FeComposite(CompositeOperator.IN, in_=tint, in2=offset)
    return region(blurred, offset, tint, shadow, FeMerge(shadow, StandardInput.SOURCE_GRAPHIC), **kwargs)


@filter
def elevation(level: float = 1.0, *, color: ColorLike | None = None, opacity: Opacity = 1.0,
              role: RoleLike | None = SHADOW_ROLE, **kwargs: Any) -> Filter:
    """Lift the element off the page: a tight contact shade under a soft shadow falling below it.

    Two shadows layer as under a real light: an ambient one hugging the shape and a key one that drops
    and spreads with the height. Level 1 suits cards, 2 raised controls and 3 overlays such as menus.

    Parameters
    ----------
    level : float, optional
        How high the element floats; the drops and blurs grow in proportion. Defaults to 1.
    color, opacity, role, **kwargs
        As for :func:`drop_shadow`.

    Returns
    -------
    Filter
        The elevation filter.

    See Also
    --------
    drop_shadow : A single offset shadow.

    Notes
    -----
    Themes give their ``card``, ``raised`` and ``overlay`` roles levels 1, 2 and 3, so a layout with
    ``shadow="card"`` floats without any filter code.

    Examples
    --------
    >>> import svgwriter as svg
    >>> lifted = svg.filters.elevation(2)
    >>> [child.get("dy") for child in lifted.children if child.tag == "feOffset"]
    [1.0, 4.0]
    """
    for key, value in ELEVATION_REGION.items():
        kwargs.setdefault(key, value)
    layers: list[Element] = []
    shadows: list[Element] = []
    for drop, spread, strength in (ELEVATION_AMBIENT, ELEVATION_KEY):
        blurred = FeGaussianBlur(spread * level, in_=StandardInput.SOURCE_ALPHA)
        shade: Element = FeOffset(0, drop * level, in_=blurred)
        layers += [blurred, shade]
        if strength != 1:
            shade = FeColorMatrix(ColorMatrixType.MATRIX, [0.0] * 18 + [strength, 0.0], in_=shade)
            layers.append(shade)
        tint = flood(color, opacity, role, FALLBACK_SHADOW)
        shadow = FeComposite(CompositeOperator.IN, in_=tint, in2=shade)
        layers += [tint, shadow]
        shadows.append(shadow)
    return region(*layers, FeMerge(*shadows, StandardInput.SOURCE_GRAPHIC), **kwargs)


@filter
def inner_shadow(dx: float = DEFAULT_OFFSET, dy: float = DEFAULT_OFFSET, *, blur: float = DEFAULT_BLUR,
                 color: ColorLike | None = None, opacity: Opacity = 1.0, role: RoleLike | None = SHADOW_ROLE,
                 **kwargs: Any) -> Filter:
    """A shadow cast inside the shape, as if it were pressed in.

    Parameters
    ----------
    dx, dy, blur, color, opacity, role, **kwargs
        As for :func:`drop_shadow`.

    Returns
    -------
    Filter
        The inner-shadow filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> inner_shadow = svg.filters.inner_shadow()
    >>> inner_shadow.children[2].get("operator")
    <CompositeOperator.OUT: 'out'>
    """
    blurred = FeGaussianBlur(blur, in_=StandardInput.SOURCE_ALPHA)
    offset = FeOffset(dx, dy, in_=blurred)
    rim = FeComposite(CompositeOperator.OUT, in_=StandardInput.SOURCE_ALPHA, in2=offset)
    tint = flood(color, opacity, role, FALLBACK_SHADOW)
    shadow = FeComposite(CompositeOperator.IN, in_=tint, in2=rim)
    return region(blurred, offset, rim, tint, shadow, FeMerge(StandardInput.SOURCE_GRAPHIC, shadow), **kwargs)


@filter
def long_shadow(angle: float = 45.0, length: float = LONG_SHADOW_LENGTH, *, color: ColorLike | None = None,
                opacity: Opacity = 1.0, role: RoleLike | None = SHADOW_ROLE, **kwargs: Any) -> Filter:
    """A hard shadow stretched *length* units along *angle*, the flat-design long shadow.

    The shape is swept by doubling offsets, so the filter has a handful of primitives for any length.

    Parameters
    ----------
    angle : float, optional
        Direction of the shadow in degrees, clockwise from the x axis (y points down). Defaults to 45.
    length : float, optional
        Length of the shadow in user units. Defaults to 24.
    color, opacity, role, **kwargs
        As for :func:`drop_shadow`.

    Returns
    -------
    Filter
        The long-shadow filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> long_shadow = svg.filters.long_shadow(length=15)
    >>> sum(child.tag == "feOffset" for child in long_shadow.children)
    4
    """
    kwargs.setdefault("margin", WIDE_MARGIN)
    kwargs.setdefault("extent", LONG_SHADOW_EXTENT)
    ux, uy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    primitives: list[Element] = []
    swept: Element | StandardInput = StandardInput.SOURCE_ALPHA
    covered = 0.0
    while covered < length:
        step = min(covered + 1, length - covered)
        shifted = FeOffset(ux * step, uy * step, in_=swept)
        swept = FeMerge(swept, shifted)
        primitives += [shifted, swept]
        covered += step
    tint = flood(color, opacity, role, FALLBACK_SHADOW)
    shadow = FeComposite(CompositeOperator.IN, in_=tint, in2=swept)
    return region(*primitives, tint, shadow, FeMerge(shadow, StandardInput.SOURCE_GRAPHIC), **kwargs)
