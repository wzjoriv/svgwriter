"""
Variable font axes from CSS: ``font-variation-settings``, ``font-optical-sizing`` and fonts set to them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any

from .._backend import lazy_backend
from ._font_constants import AXIS_OPTICAL, TAG_BYTES
from ._font_match import axis_tag, variation_axes

if TYPE_CHECKING:
    import skia as sk

    from ...model.elements.core import Element
else:
    sk = lazy_backend(globals(), "measuring text")

__all__ = ["Axes", "font_axes", "run_axes", "variation_css", "variation_settings", "varied"]

Axes = tuple[tuple[str, float], ...]
"""Axis values by tag, sorted by tag: the hashable form fonts are cached under."""

_SETTING = re.compile(r"""\s*(["'])(.{4})\1\s+([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*""")


def _tag(tag: object) -> str:
    text = str(tag)
    if len(text) != TAG_BYTES or not text.isascii() or not text.isprintable():
        raise ValueError(f"axis tag {tag!r} must be four printable ASCII characters, such as 'wght' or 'GRAD'")
    return text


def variation_settings(value: object) -> Axes:
    """Axis values of a ``font-variation-settings`` value: a CSS string, a mapping, or ``normal``/None.

    Later settings of one axis win, as in CSS. A CSS string that does not parse means ``normal``
    (CSS drops the whole declaration); a mapping with a bad tag raises.

    Parameters
    ----------
    value : str, mapping of str to float, or None
        ``'"wght" 650, "GRAD" 50'``, ``{"wght": 650, "GRAD": 50}`` or ``"normal"``.

    Returns
    -------
    tuple of (str, float)
        The settings sorted by tag.

    Raises
    ------
    ValueError
        If a mapping has a tag that is not four printable ASCII characters.

    Examples
    --------
    >>> from svgwriter._internal._typography._variations import variation_settings
    >>> variation_settings('"wght" 650, "GRAD" -20')
    (('GRAD', -20.0), ('wght', 650.0))
    >>> variation_settings({"opsz": 12})
    (('opsz', 12.0),)
    >>> variation_settings("normal")
    ()
    """
    if value is None:
        return ()
    if isinstance(value, Mapping):
        return tuple(sorted({_tag(tag): float(number) for tag, number in value.items()}.items()))
    text = str(value).strip()
    if not text or text == "normal":
        return ()
    settings: dict[str, float] = {}
    for part in text.split(","):
        match = _SETTING.fullmatch(part)
        if match is None:
            return ()
        settings[match.group(2)] = float(match.group(3))
    return tuple(sorted(settings.items()))


def variation_css(value: object) -> str:
    """A ``font-variation-settings`` value as CSS text (``normal`` when empty).

    Parameters
    ----------
    value : str, mapping of str to float, or None
        Settings in any form :func:`variation_settings` reads.

    Returns
    -------
    str
        ``'"GRAD" 50, "wght" 650'``: tags quoted, sorted.

    Examples
    --------
    >>> from svgwriter._internal._typography._variations import variation_css
    >>> variation_css({"wght": 650, "GRAD": 50})
    '"GRAD" 50, "wght" 650'
    """
    settings = variation_settings(value)
    return ", ".join(f'"{tag}" {number:g}' for tag, number in settings) or "normal"


def font_axes(settings: object, optical_sizing: object, size: float) -> Axes:
    """The axis values a run asks for: its ``font-variation-settings``, plus ``opsz`` at the font size
    when ``font-optical-sizing`` is ``auto`` and the settings leave ``opsz`` alone.

    Parameters
    ----------
    settings : object
        The computed ``font-variation-settings``.
    optical_sizing : object
        The computed ``font-optical-sizing`` (``auto`` or ``none``).
    size : float
        The font size in user units (CSS pixels).

    Returns
    -------
    tuple of (str, float)
        Axis values sorted by tag; fonts without an axis ignore it.

    Examples
    --------
    >>> from svgwriter._internal._typography._variations import font_axes
    >>> font_axes('"wght" 300', "auto", 12)
    (('opsz', 12.0), ('wght', 300.0))
    >>> font_axes(None, "none", 12)
    ()
    """
    values = dict(variation_settings(settings))
    if str(optical_sizing).strip() != "none" and AXIS_OPTICAL not in values:
        values[AXIS_OPTICAL] = float(size)
    return tuple(sorted(values.items()))


def varied(font: Any, axes: Axes) -> Any:
    """*font* with its typeface set to *axes* (clamped to each axis's range); *font* itself when nothing changes.

    Axes the typeface lacks are ignored, so static fonts come back untouched.

    Parameters
    ----------
    font : skia.Font
        The font.
    axes : tuple of (str, float)
        Axis values by tag.

    Returns
    -------
    skia.Font
        The font at the requested position.

    Examples
    --------
    >>> import skia
    >>> from svgwriter._internal._typography._variations import varied
    >>> font = skia.Font(skia.Typeface("sans-serif"), 12)
    >>> varied(font, ()) is font
    True
    """
    if not axes:
        return font
    typeface = font.getTypeface()
    ranges = {str(axis_tag(axis.tag)): (axis.min, axis.max) for axis in variation_axes(typeface)}
    wanted = {tag: min(max(value, ranges[tag][0]), ranges[tag][1]) for tag, value in axes if tag in ranges}
    if not wanted:
        return font
    position = {str(axis_tag(coordinate.axis)): coordinate.value
                for coordinate in typeface.getVariationDesignPosition()}
    if all(position.get(tag) == value for tag, value in wanted.items()):
        return font
    position.update(wanted)
    coordinates = sk.FontArguments.VariationPosition.Coordinates(
        [sk.FontArguments.VariationPosition.Coordinate(axis_tag(tag), value) for tag, value in position.items()])
    arguments = sk.FontArguments()
    arguments.setVariationDesignPosition(sk.FontArguments.VariationPosition(coordinates))
    copy = font.makeWithSize(font.getSize())
    copy.setTypeface(typeface.makeClone(arguments))
    return copy


def run_axes(source: Element, size: float, rules: Iterable[Any] | None = None) -> Axes:
    """The variable font axis values *source* asks for (``font-variation-settings`` and optical sizing).

    Parameters
    ----------
    source : Element
        A text element or one of its runs.
    size : float
        Its font size in user units, which ``font-optical-sizing: auto`` gives the ``opsz`` axis.
    rules : iterable of Rule, optional
        Style rules (collected from the root otherwise). Defaults to None.

    Returns
    -------
    tuple of (str, float)
        Axis values sorted by tag.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._variations import run_axes
    >>> run_axes(svg.text("a", font_variation_settings={"wght": 300}), 16)
    (('opsz', 16.0), ('wght', 300.0))
    """
    from ...model.attributes.cascade import computed

    return font_axes(computed(source, "font-variation-settings", None, rules),
                     computed(source, "font-optical-sizing", "auto", rules), size)
