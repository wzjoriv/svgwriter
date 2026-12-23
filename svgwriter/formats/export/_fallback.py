"""
Picture fallback for vector exports: elements with filters or masks drawn as embedded images.
"""

from __future__ import annotations

from typing import Any, Final, Literal, get_args

from ..._internal._constants import PX_PER_INCH

__all__ = ["FALLBACK_DPI", "Fallback", "effect_scale", "every_text"]

Fallback = Literal["image", "drop"]
"""What a vector export does with filters and masks: draw a picture of the element, or drop the effect."""

FALLBACK_DPI: Final = 192.0
"""Default resolution of fallback pictures, twice screen resolution so they stay sharp when zoomed."""


def effect_scale(fallback: Fallback, dpi: float, units_per_inch: float = PX_PER_INCH) -> float | None:
    """Pixels per user unit for fallback pictures, or None when *fallback* drops the effects.

    Parameters
    ----------
    fallback : {"image", "drop"}
        ``"image"`` draws elements with filters or masks as pictures, ``"drop"`` keeps them as shapes
        without the effect.
    dpi : float
        Resolution of the pictures.
    units_per_inch : float, optional
        User units per inch of the drawing. Defaults to 96.

    Returns
    -------
    float or None
        The scale to pass to the flattener's ``effect_scale``.

    Raises
    ------
    ValueError
        If *fallback* is not ``"image"`` or ``"drop"``, or *dpi* is not positive.

    Examples
    --------
    >>> from svgwriter.formats.export._fallback import effect_scale
    >>> effect_scale("image", 192)
    2.0
    >>> effect_scale("drop", 192) is None
    True
    """
    if fallback not in get_args(Fallback):
        raise ValueError(f"fallback must be 'image' or 'drop', not {fallback!r}")
    if not dpi > 0:
        raise ValueError(f"dpi must be positive, not {dpi!r}")
    return dpi / units_per_inch if fallback == "image" else None


def every_text(text: Any) -> bool:
    """Whether a text stays text in the export: always, for formats that write every text as real text.

    Parameters
    ----------
    text : Text
        The text element of the render tree.

    Returns
    -------
    bool
        True.

    Examples
    --------
    >>> from svgwriter.formats.export._fallback import every_text
    >>> every_text(None)
    True
    """
    return True
