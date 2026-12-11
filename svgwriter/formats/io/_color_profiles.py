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
from ...model.color import Color, profile_name
from ...model.elements.core import Element
from ._constants import DEVICE_MARKERS, ICC_MEDIA_TYPE

__all__ = ["profile_plan", "reopen_colors"]


def _colors(value: Any) -> Iterator[Color]:
    if isinstance(value, Color):
        if not value.shape:
            yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _colors(item)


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
