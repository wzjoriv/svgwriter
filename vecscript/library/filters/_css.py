"""
Color filters with the meaning of the CSS ``filter`` functions: grayscale, sepia, saturate, hue_rotate,
brightness, contrast, invert and opacity.

Each follows the CSS Filter Effects definition of its function, computed in sRGB like CSS, and takes the
same amounts: a fraction where 1 is the full effect (``grayscale``, ``sepia``, ``invert``), a factor where
1 leaves the element unchanged (``saturate``, ``brightness``, ``contrast``, ``opacity``), or an angle.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..._internal._numbers import clamp01
from ...model.elements import (
    ColorMatrixType,
    FeColorMatrix,
    FeComponentTransfer,
    FeFuncA,
    FeFuncB,
    FeFuncG,
    FeFuncR,
    Filter,
    TransferType,
)
from ...model.units.angles import Angle
from ..registry import filter
from ._constants import (
    ALPHA_ROW,
    BRIGHTNESS_AMOUNT,
    CONTRAST_AMOUNT,
    HUE_ANGLE,
    OPACITY_AMOUNT,
    SATURATE_AMOUNT,
)
from ._parts import region

if TYPE_CHECKING:
    from ...types import AngleLike

__all__ = ["brightness", "contrast", "grayscale", "hue_rotate", "invert", "opacity", "saturate", "sepia"]


def _matrix(rows: list[float], kwargs: dict[str, Any]) -> Filter:
    """A filter of one color matrix: three color rows of five, then the unchanged alpha row."""
    return region(FeColorMatrix(ColorMatrixType.MATRIX, [round(v, 6) for v in rows] + list(ALPHA_ROW)), **kwargs)


def _channels(kwargs: dict[str, Any], **function: Any) -> Filter:
    """A filter applying one linear transfer *function* to red, green and blue alike."""
    red, green, blue = (kind(TransferType.LINEAR, **function) for kind in (FeFuncR, FeFuncG, FeFuncB))
    return region(FeComponentTransfer(red=red, green=green, blue=blue), **kwargs)


@filter
def grayscale(amount: float = 1, **kwargs: Any) -> Filter:
    """Shades of gray, like CSS ``grayscale()``: 1 is fully gray, 0 leaves the colors.

    Parameters
    ----------
    amount : float, optional
        How far to go, ``0..1``. Defaults to 1.
    **kwargs
        Forwarded to :class:`~vecscript.Filter`.

    Returns
    -------
    Filter
        The grayscale filter.

    Examples
    --------
    >>> import vecscript as vs
    >>> grayscale = vs.filters.grayscale()
    >>> list(grayscale.children[0].get("values")[:3])
    [0.2126, 0.7152, 0.0722]
    """
    keep = 1 - clamp01(amount)
    return _matrix([0.2126 + 0.7874 * keep, 0.7152 - 0.7152 * keep, 0.0722 - 0.0722 * keep, 0, 0,
                    0.2126 - 0.2126 * keep, 0.7152 + 0.2848 * keep, 0.0722 - 0.0722 * keep, 0, 0,
                    0.2126 - 0.2126 * keep, 0.7152 - 0.7152 * keep, 0.0722 + 0.9278 * keep, 0, 0], kwargs)


@filter
def sepia(amount: float = 1, **kwargs: Any) -> Filter:
    """Warm brown tones of an old photograph, like CSS ``sepia()``: 1 is full sepia, 0 leaves the colors.

    Parameters
    ----------
    amount : float, optional
        How far to go, ``0..1``. Defaults to 1.
    **kwargs
        Forwarded to :class:`~vecscript.Filter`.

    Returns
    -------
    Filter
        The sepia filter.

    Examples
    --------
    >>> import vecscript as vs
    >>> sepia = vs.filters.sepia()
    >>> list(sepia.children[0].get("values")[:3])
    [0.393, 0.769, 0.189]
    """
    keep = 1 - clamp01(amount)
    return _matrix([0.393 + 0.607 * keep, 0.769 - 0.769 * keep, 0.189 - 0.189 * keep, 0, 0,
                    0.349 - 0.349 * keep, 0.686 + 0.314 * keep, 0.168 - 0.168 * keep, 0, 0,
                    0.272 - 0.272 * keep, 0.534 - 0.534 * keep, 0.131 + 0.869 * keep, 0, 0], kwargs)


@filter
def saturate(amount: float = SATURATE_AMOUNT, **kwargs: Any) -> Filter:
    """Stronger or weaker colors, like CSS ``saturate()``: 1 leaves them, 0 is gray, above 1 is more vivid.

    Parameters
    ----------
    amount : float, optional
        Saturation factor, 0 or more. Defaults to 2 (CSS's default, 1, would change nothing).
    **kwargs
        Forwarded to :class:`~vecscript.Filter`.

    Returns
    -------
    Filter
        The saturate filter.

    Examples
    --------
    >>> import vecscript as vs
    >>> saturate = vs.filters.saturate(0.5)
    >>> saturate.children[0].get("values")
    0.5
    """
    return region(FeColorMatrix(ColorMatrixType.SATURATE, amount), **kwargs)


@filter
def hue_rotate(degrees: AngleLike = HUE_ANGLE, **kwargs: Any) -> Filter:
    """Turn every hue around the color wheel, like CSS ``hue-rotate()``.

    Parameters
    ----------
    degrees : float, Angle or str, optional
        How far to turn: degrees, an :class:`~vecscript.Angle` or text such as ``"0.5turn"``. Defaults to 90
        (CSS's default, 0, would change nothing).
    **kwargs
        Forwarded to :class:`~vecscript.Filter`.

    Returns
    -------
    Filter
        The hue rotation filter.

    See Also
    --------
    vecscript.model.color.Color.hue_rotate : Turns the HSL hue of one color instead.

    Notes
    -----
    This is the ``feColorMatrix`` ``hueRotate`` matrix applied to sRGB values, as CSS does it. The matrix
    approximates a turn of hue and roughly keeps luminance, so primaries do not map onto primaries:
    pure red turned 120 degrees is a dark green (green 0.44), not ``#00ff00``.

    Examples
    --------
    >>> import vecscript as vs
    >>> hue_rotate = vs.filters.hue_rotate("0.5turn")
    >>> hue_rotate.children[0].get("values")
    180.0
    """
    return region(FeColorMatrix(ColorMatrixType.HUE_ROTATE, Angle.from_string(degrees).degrees), **kwargs)


@filter
def brightness(amount: float = BRIGHTNESS_AMOUNT, **kwargs: Any) -> Filter:
    """Brighter or darker colors, like CSS ``brightness()``: each channel times *amount*.

    Parameters
    ----------
    amount : float, optional
        Factor, 0 or more: 0 is black, 1 leaves the colors. Defaults to 1.5 (CSS's default, 1, would
        change nothing).
    **kwargs
        Forwarded to :class:`~vecscript.Filter`.

    Returns
    -------
    Filter
        The brightness filter.

    Examples
    --------
    >>> import vecscript as vs
    >>> brightness = vs.filters.brightness(0.5)
    >>> brightness.children[0].children[0].get("slope")
    0.5
    """
    return _channels(kwargs, slope=amount)


@filter
def contrast(amount: float = CONTRAST_AMOUNT, **kwargs: Any) -> Filter:
    """More or less contrast, like CSS ``contrast()``: channels spread away from (or toward) middle gray.

    Parameters
    ----------
    amount : float, optional
        Factor, 0 or more: 0 is flat gray, 1 leaves the colors. Defaults to 1.5 (CSS's default, 1, would
        change nothing).
    **kwargs
        Forwarded to :class:`~vecscript.Filter`.

    Returns
    -------
    Filter
        The contrast filter.

    Examples
    --------
    >>> import vecscript as vs
    >>> contrast = vs.filters.contrast(2)
    >>> contrast.children[0].children[0].get("intercept")
    -0.5
    """
    return _channels(kwargs, slope=amount, intercept=0.5 - amount / 2)


@filter
def invert(amount: float = 1, **kwargs: Any) -> Filter:
    """Inverted colors, like CSS ``invert()``: 1 is a full negative, 0.5 flat gray, 0 leaves the colors.

    Parameters
    ----------
    amount : float, optional
        How far to go, ``0..1``. Defaults to 1.
    **kwargs
        Forwarded to :class:`~vecscript.Filter`.

    Returns
    -------
    Filter
        The invert filter.

    Examples
    --------
    >>> import vecscript as vs
    >>> invert = vs.filters.invert()
    >>> invert.children[0].children[0].get("slope")
    -1
    """
    amount = clamp01(amount)
    return _channels(kwargs, slope=1 - 2 * amount, intercept=amount)


@filter
def opacity(amount: float = OPACITY_AMOUNT, **kwargs: Any) -> Filter:
    """See-through, like CSS ``opacity()``: alpha times *amount*.

    Parameters
    ----------
    amount : float, optional
        Opacity, ``0..1``: 0 is invisible, 1 leaves the element. Defaults to 0.5 (CSS's default, 1, would
        change nothing).
    **kwargs
        Forwarded to :class:`~vecscript.Filter`.

    Returns
    -------
    Filter
        The opacity filter.

    Examples
    --------
    >>> import vecscript as vs
    >>> opacity = vs.filters.opacity(0.25)
    >>> opacity.children[0].children[0].get("slope")
    0.25
    """
    alpha = FeFuncA(TransferType.LINEAR, slope=clamp01(amount))
    return region(FeComponentTransfer(alpha=alpha), margin="0%", extent="100%", **kwargs)
