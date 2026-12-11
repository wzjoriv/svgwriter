"""
The ``<color-profile>`` elements a written document needs: one per ICC profile its colours are in.
"""

from __future__ import annotations

import base64
from collections.abc import Iterator, Mapping
from typing import Any

from ..._internal._color._icc import load_profile
from ..._internal._color._icc_constants import ICC_PAINTS
from ..._internal._color._profiles import profile_table
from ..._internal._color._transforms import profile_bytes, profile_key
from ..._internal._escape import escape_attribute
from ...model.color import Color, device_text, profile_name
from ...model.elements.core import Element
from ._constants import DEVICE_MARKERS, ICC_MEDIA_TYPE

__all__ = ["paint_fallback", "paint_ink", "profile_plan", "reopen_colors", "uses_ink"]


def _colors(value: Any) -> Iterator[Color]:
    if isinstance(value, Color):
        if not value.shape:
            yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _colors(item)


def _marked(value: Any) -> int:
    if not isinstance(value, str):
        return -1
    return min((index for marker in DEVICE_MARKERS if (index := value.find(marker)) > 0), default=-1)


def paint_ink(value: Any, precision: int, profiles: Mapping[bytes, str]) -> str | None:
    """The ``device-cmyk(...)`` or ``icc-color(...)`` text a paint value carries beside its sRGB fallback.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.io._color_profiles import paint_ink
    >>> paint_ink(svg.Color([0, 0.6, 0.9, 0], space="cmyk"), 4, {})
    'device-cmyk(0 0.6 0.9 0)'
    >>> paint_ink("#e57e22 icc-color(press, 0, 0.6, 0.9, 0)", 4, {})
    'icc-color(press, 0, 0.6, 0.9, 0)'
    """
    if isinstance(value, Color):
        if value.shape:
            return None
        return device_text(value, precision, profiles) if value._space.device else value._icc
    index = _marked(value)
    return value[index:].strip() if index > 0 else None


def paint_fallback(value: str) -> str:
    """The sRGB fallback of a paint text, without any ink or profile colour after it.

    Examples
    --------
    >>> from svgwriter.formats.io._color_profiles import paint_fallback
    >>> paint_fallback("#e57e22 device-cmyk(0 0.6 0.9 0)")
    '#e57e22'
    """
    index = _marked(value)
    return value[:index].strip() if index > 0 else value


def uses_ink(root: Element) -> bool:
    """Whether any paint under *root* carries ink or profile data, written beside it as ``<paint>-ink``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.io._color_profiles import uses_ink
    >>> uses_ink(svg.rect(0, 0, 1, 1, fill=svg.Color([0, 0.6, 0.9, 0], space="cmyk")))
    True
    """
    return any(paint_ink(element.attributes.get(key), 0, {}) is not None
               for element in root.iter() for key in ICC_PAINTS)


def profile_plan(root: Element) -> tuple[dict[bytes, str], list[str]]:
    """The name of every profile the colours under *root* are in, by profile key, and the ``<color-profile>``
    markup for those the document does not declare yet.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from lcms2 import Profile
    >>> from svgwriter.formats.io._color_profiles import profile_plan
    >>> rect = svg.rect(0, 0, 1, 1, fill=svg.Color([1, 0, 0], profile=Profile.srgb()))
    >>> names, markup = profile_plan(rect)
    >>> list(names.values())[0].startswith("srgb-built-in-"), markup[0].startswith("<color-profile name=")
    (True, True)
    """
    used: dict[bytes, Any] = {}
    for element in root.iter():
        for value in element.attributes.values():
            for color in _colors(value):
                if color.space.profile is not None:
                    used.setdefault(color.space.key, color.space)
    if not used:
        return {}, []
    declared: dict[bytes, str] = {}
    for name, ref in profile_table(root).items():
        loaded = load_profile(ref.data) if ref.data and not name.startswith("#") else None
        if loaded is not None:
            declared.setdefault(profile_key(loaded), name)
    names = {key: declared.get(key) or profile_name(space) for key, space in used.items()}
    markup = []
    for key, space in used.items():
        if key not in declared:
            data = base64.b64encode(profile_bytes(space.profile)).decode("ascii")
            markup.append(f'<color-profile name="{escape_attribute(names[key])}" '
                          f'xlink:href="{ICC_MEDIA_TYPE};base64,{data}"/>')
    return names, markup


def reopen_colors(root: Element) -> None:
    """Read the ``device-cmyk(...)`` and ``icc-color(...)`` paints under *root* back into ink and profile colours.

    An ``icc-color`` whose profile the document does not hold stays text, drawn with its fallback.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.io._color_profiles import reopen_colors
    >>> rect = svg.rect(0, 0, 1, 1, fill="#e57e22 device-cmyk(0 0.6 0.9 0)")
    >>> reopen_colors(rect)
    >>> rect.attributes["fill"].space
    'cmyk'
    """
    profiles: dict[str, Any] | None = None
    for element in root.iter():
        for key in ICC_PAINTS:
            value = element.attributes.get(key)
            if not isinstance(value, str) or not any(marker in value for marker in DEVICE_MARKERS):
                continue
            if profiles is None:
                profiles = {name: loaded for name, ref in profile_table(root).items()
                            if ref.data and (loaded := load_profile(ref.data)) is not None}
            try:
                color = Color(value, profiles=profiles)
            except ValueError:
                continue
            if color.space.device:
                element.attributes[key] = color
