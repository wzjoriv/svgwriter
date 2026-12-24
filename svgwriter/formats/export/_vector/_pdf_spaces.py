"""
PDF color spaces read as paints: device values, and spot inks (``Separation``, ``DeviceN``) as ink colors.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ...._internal._numbers import clamp01
from ._constants import DEVICE_SPACES, PDF_MAX_DEPTH
from ._pdf_functions import pdf_function
from ._pdf_objects import Name, Stream, _decode, _resolve
from ._reading import cmyk_color

if TYPE_CHECKING:
    from ....model.color.color import Color
    from ._reading import RGB

__all__ = ["Space", "color_space", "device_color"]


@dataclass(frozen=True)
class Space:
    """A color space a content stream paints in.

    Attributes
    ----------
    size : int
        The number of color operands.
    read : callable
        Maps the operands to an RGB triple in 0-1, or to a :class:`~svgwriter.Color` kept in its own space.
    initial : tuple of float
        The operands a ``cs`` selecting the space starts with.

    Examples
    --------
    >>> from svgwriter.formats.export._vector._pdf_spaces import color_space
    >>> color_space({}, {}, "DeviceCMYK").read([0, 0, 0, 1])
    Color([0.0, 0.0, 0.0, 1.0], space="cmyk")
    """

    size: int
    read: Callable[[list[float]], RGB | Color]
    initial: tuple[float, ...]


def device_color(values: list[float]) -> RGB | Color:
    """An RGB color from 1 (gray) or 3 (RGB) values, or an ink color from 4 (CMYK), as in DeviceGray/RGB/CMYK.

    Examples
    --------
    >>> from svgwriter.formats.export._vector._pdf_spaces import device_color
    >>> device_color([0.5])
    (0.5, 0.5, 0.5)
    """
    if len(values) == 1:
        return (values[0], values[0], values[0])
    if len(values) == 3:
        return (values[0], values[1], values[2])
    if len(values) == 4:
        return cmyk_color(*values)
    raise ValueError("unsupported color operands")


def _device(size: int) -> Space:
    return Space(size, lambda values: device_color(values[:size]), (0.0, 0.0, 0.0, 1.0) if size == 4 else (0.0,) * size)


def color_space(objects: dict[int, Any], resources: dict[str, Any], value: Any, depth: int = 0) -> Space | None:
    """The color space *value* names (a device name, a ``/ColorSpace`` resource or an array), or None.

    ``Separation`` and ``DeviceN`` spaces whose alternate is an ``ICCBased`` profile listing the same inks read as
    colors in that profile, so the ink names and amounts are kept; other spot spaces read through their tint
    transform into the alternate space. ``Pattern`` and unsupported spaces give None.

    Parameters
    ----------
    objects : dict of int to object
        The file's objects, for indirect references.
    resources : dict of str to object
        The resources of the content being painted.
    value : object
        The operand of ``cs``/``CS``, or a color space array.
    depth : int, optional
        Nesting depth so far. Defaults to 0.

    Returns
    -------
    Space or None
        The space, or None when it is a pattern space or cannot be read.

    Examples
    --------
    >>> from svgwriter.formats.export._vector._pdf_spaces import color_space
    >>> color_space({}, {}, "DeviceGray").size, color_space({}, {}, "Pattern")
    (1, None)
    """
    value = _resolve(objects, value)
    if depth > PDF_MAX_DEPTH:
        return None
    if isinstance(value, str):
        if value in DEVICE_SPACES:
            return _device(DEVICE_SPACES[value])
        table = _resolve(objects, resources.get("ColorSpace"))
        named = _resolve(objects, table.get(value)) if isinstance(table, dict) else None
        return color_space(objects, resources, named, depth + 1) if named is not None else None
    if not isinstance(value, list) or not value:
        return None
    family = value[0]
    if family in ("Separation", "DeviceN") and len(value) >= 4:
        return _spot(objects, resources, value, depth)
    if family == "ICCBased" and len(value) > 1:
        stream = _resolve(objects, value[1])
        size = stream.info.get("N") if isinstance(stream, Stream) else None
        return _device(size) if size in (1, 3, 4) else None
    if family in ("CalGray", "CalRGB"):
        return _device(1 if family == "CalGray" else 3)
    if family == "Lab":
        return Space(3, _lab, (0.0, 0.0, 0.0))
    return None


def _lab(values: list[float]) -> RGB:
    from ....model.color.color import Color

    return Color([values[0], values[1], values[2]], "lab").rgb


def _spot(objects: dict[int, Any], resources: dict[str, Any], value: list[Any], depth: int) -> Space | None:
    from ....model.color.color import Color

    names = _resolve(objects, value[1])
    inks = tuple(str(name) for name in (names if isinstance(names, list) else [names]))
    size = len(inks)
    profile = _ink_profile(objects, value[2], inks)
    if profile is not None:
        return Space(size, lambda values: Color([clamp01(v) for v in values[:size]], profile=profile),
                     (1.0,) * size)
    alternate = color_space(objects, resources, value[2], depth + 1)
    tint = pdf_function(objects, value[3])
    if alternate is None or tint is None:
        return None
    return Space(size, lambda values: alternate.read(tint(values[:size])), (1.0,) * size)


def _ink_profile(objects: dict[int, Any], alternate: Any, inks: tuple[str, ...]) -> bytes | None:
    """The ICC profile of an ``ICCBased`` *alternate* whose colorant table lists exactly *inks*."""
    from ...._internal._color._icc import colorant_names, load_profile

    alternate = _resolve(objects, alternate)
    if not (isinstance(alternate, list) and len(alternate) > 1 and alternate[0] == Name("ICCBased")):
        return None
    stream = _resolve(objects, alternate[1])
    if not isinstance(stream, Stream) or stream.info.get("N") != len(inks):
        return None
    data = _decode(stream)
    try:
        profile = load_profile(data)
    except ImportError:
        return None
    return data if profile is not None and colorant_names(profile) == inks else None
