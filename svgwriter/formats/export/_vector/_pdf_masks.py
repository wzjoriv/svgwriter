"""
Soft masks of a CMYK page in DeviceGray: their luminosity kept, with no RGB left in a print file.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from ...._internal._numbers import format_number
from ._constants import CMYK_PRECISION, EXPONENTIAL, MASK_LUMA, STITCHING
from ._pdf_objects import Name, Ref, Stream, _decode
from ._pdf_rewrite import color_edits, resolved, serialize, stream_object

__all__ = ["gray_masks"]

_RGB, _GRAY = Name("DeviceRGB"), Name("DeviceGray")
_GRAY_OPERATORS = {b"k": b"g", b"K": b"G"}


def _luma(rgb: Any) -> float:
    return float(np.dot(np.clip(np.asarray(rgb, float), 0.0, 1.0), MASK_LUMA))


def _gray_function(objects: dict[int, Any], function: Any) -> dict[str, Any] | None:
    function = resolved(objects, function)
    if not isinstance(function, dict):
        return None
    kind = function.get("FunctionType")
    if kind == STITCHING:
        parts = [_gray_function(objects, part) for part in resolved(objects, function.get("Functions", []))]
        return None if any(part is None for part in parts) else {**function, "Functions": parts}
    if kind != EXPONENTIAL or len(function.get("C0", ())) != 3 or len(function.get("C1", ())) != 3:
        return None
    return {**function, "C0": [_luma(function["C0"])], "C1": [_luma(function["C1"])]}


def _gray_content(stream: Stream) -> bytes | None:
    content = _decode(stream)
    edits = color_edits(content)
    group = stream.info.get("Group")
    regroup = isinstance(group, dict) and group.get("CS") == _RGB
    info = {**stream.info, "Group": {**group, "CS": _GRAY}} if isinstance(group, dict) and regroup else stream.info
    if not edits and not regroup:
        return None
    parts, last = [], 0
    for edit in edits:
        if edit.rgb is None:
            replacement = b"/DeviceGray " + edit.suffix
        else:
            value = format_number(_luma(edit.rgb), CMYK_PRECISION).encode("ascii")
            replacement = value + b" " + _GRAY_OPERATORS.get(edit.suffix, edit.suffix)
        parts += [content[last:edit.start], replacement]
        last = edit.end
    parts.append(content[last:])
    return stream_object(info, b"".join(parts), compress=True)


def _gray_image(stream: Stream) -> bytes | None:
    info = stream.info
    pixels = _decode(stream)
    width, height = info.get("Width"), info.get("Height")
    if info.get("BitsPerComponent") != 8 or not isinstance(width, int) or not isinstance(height, int) \
            or len(pixels) != width * height * 3 or "DecodeParms" in info:
        return None
    rgb = np.frombuffer(pixels, np.uint8).reshape(-1, 3).astype(float)
    gray = np.clip(np.rint(rgb @ np.array(MASK_LUMA)), 0, 255).astype(np.uint8)
    plain = {key: value for key, value in info.items() if key not in ("Filter", "Length")}
    return stream_object({**plain, "ColorSpace": _GRAY}, gray.tobytes(), compress=True)


def _gray_shading(objects: dict[int, Any], value: dict[str, Any], add: Callable[[bytes], Ref]) -> bytes | None:
    from ._pdf_sampled import sampled_function

    shading = resolved(objects, value.get("Shading", value))
    if not isinstance(shading, dict) or resolved(objects, shading.get("ColorSpace")) != _RGB:
        return None
    function: Any = _gray_function(objects, shading.get("Function"))
    if function is None:
        body = sampled_function(objects, shading.get("Function"), lambda rgb: (rgb @ np.array(MASK_LUMA))[:, None])
        if body is None:
            return None
        function = add(body)
    converted = {key: item for key, item in shading.items() if key != "Background"}
    converted.update(ColorSpace=_GRAY, Function=function)
    return serialize({**value, "Shading": converted} if "Shading" in value else converted)


def gray_masks(objects: dict[int, Any], masks: set[int], add: Callable[[bytes], Ref]) -> dict[int, bytes]:
    """The objects soft masks draw with, rewritten from DeviceRGB to DeviceGray.

    A luminosity soft mask uses only the brightness of what it draws, so its colours, images,
    shadings and group become gray of the same luminosity (``0.3 R + 0.59 G + 0.11 B``) and
    the mask is unchanged, while the file holds no RGB for a print standard to reject.

    Parameters
    ----------
    objects : dict of int to object
        The parsed objects of the file.
    masks : set of int
        The numbers of the soft mask groups and everything they draw with.
    add : callable
        Adds a new stream object to the file and returns a reference to it.

    Returns
    -------
    dict of int to bytes
        The new body of every object that changed.

    Examples
    --------
    >>> from svgwriter.formats.export._vector._pdf_masks import gray_masks
    >>> from svgwriter.formats.export._vector._pdf_objects import Name, Stream
    >>> form = Stream({"Subtype": Name("Form")}, b"1 0 0 rg 0 0 1 1 re f")
    >>> gray_masks({4: form}, {4}, lambda body: None)[4].count(b"/FlateDecode")
    1
    """
    replaced: dict[int, bytes] = {}
    for number in masks:
        value = objects.get(number)
        info = value.info if isinstance(value, Stream) else value
        if not isinstance(info, dict):
            continue
        body: bytes | None = None
        if isinstance(value, Stream) and (info.get("Subtype") == "Form" or info.get("PatternType") == 1):
            body = _gray_content(value)
        elif isinstance(value, Stream) and info.get("Subtype") == "Image" and info.get("ColorSpace") == _RGB:
            body = _gray_image(value)
        elif info.get("ShadingType") is not None or isinstance(info.get("Shading"), dict):
            body = _gray_shading(objects, info, add)
        if body is not None:
            replaced[number] = body
    return replaced
