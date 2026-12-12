"""
CMYK pages: the sRGB colours, gradients and images skia writes, separated through a print profile.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._numbers import format_number
from ._constants import (
    ADOBE_INVERTED_DECODE,
    CMYK_PRECISION,
    EXPONENTIAL,
    GRADIENT_SEGMENTS,
    JPEG_ADOBE,
    JPEG_FRAMES,
    STITCHING,
)
from ._pdf_masks import gray_masks
from ._pdf_objects import Name, Ref, Stream, _decode
from ._pdf_rewrite import (
    Edit,
    color_edits,
    mask_objects,
    object_spans,
    page_contents,
    rebuilt,
    resolved,
    serialize,
    stream_object,
)

if TYPE_CHECKING:
    from ...._internal._color._icc_output import OutputProfile
    from ...._internal._color._sentinels import DeviceTable
    from ....document import Document

__all__ = ["ink_stream", "kept_images", "kept_original", "to_cmyk"]

_RGB, _CMYK = Name("DeviceRGB"), Name("DeviceCMYK")


@dataclass
class _Separation:
    """One export's colour work: the conversions made and the objects to add."""

    target: OutputProfile
    intent: str | None
    first_new: int
    device: DeviceTable | None = None
    colors: dict[tuple[float, float, float], tuple[float, ...]] = field(default_factory=dict)
    added: list[bytes] = field(default_factory=list)
    profiles: dict[bytes, Ref] = field(default_factory=dict)

    def profile(self, data: bytes, components: int) -> list[Any]:
        """An ``ICCBased`` colour space for profile *data*, its stream added once."""
        if data not in self.profiles:
            self.profiles[data] = self.add(stream_object({"N": components}, data, compress=True))
        return [Name("ICCBased"), self.profiles[data]]

    def add(self, body: bytes) -> Ref:
        """Append a new object to the file and return a reference to it."""
        self.added.append(body)
        return Ref(self.first_new + len(self.added) - 1)

    def srgb(self) -> list[Any]:
        """The sRGB colour space, for what cannot be separated here and is left to the press."""
        from ...._internal._color._icc_output import output_profile

        return self.profile(output_profile("srgb").data, 3)

    def ink(self, rgb: Iterable[tuple[float, float, float]]) -> None:
        """Convert every colour not seen yet in one LittleCMS call."""
        from ...._internal._color._icc_output import colors_to_profile

        missing = sorted({color for color in rgb if color not in self.colors
                          and (self.device is None or self.device.lookup(color) is None)})
        if missing:
            values = colors_to_profile(np.array(missing), self.target, self.intent)
            self.colors.update(zip(missing, (tuple(float(v) for v in row) for row in values), strict=True))

    def numbers(self, rgb: tuple[float, float, float]) -> list[float]:
        from ...._internal._color._icc_output import press_values

        if self.device is not None and (color := self.device.lookup(rgb)) is not None:
            return press_values(color, self.target)
        self.ink([rgb])
        return [round(v, CMYK_PRECISION) for v in self.colors[rgb]]


def kept_images(documents: Iterable[Document], *, ink_only: bool = False) -> dict[bytes, Any]:
    """The original JPEG files of unedited images, keyed by the pixels skia will embed for them.

    Parameters
    ----------
    documents : iterable of Document
        The pages being exported.
    ink_only : bool, optional
        Keep only CMYK ink images, not original JPEG files. Defaults to False.

    Returns
    -------
    dict of bytes to bytes or Pixels
        A digest of the ``uint8`` RGB pixels an image is drawn with, mapped to the JPEG file it
        was opened from (for opaque images still exactly as decoded) or to the pixels themselves
        when they are CMYK ink.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._pdf_cmyk import kept_images
    >>> doc = svg.Document(4, 4)
    >>> _ = doc.add(svg.Image(np.zeros((2, 2, 3))))
    >>> kept_images([doc])
    {}
    """
    from ....model.elements.structure import Image

    kept: dict[bytes, Any] = {}
    for document in documents:
        for element in document.root.iter():
            pixels = element.pixels if isinstance(element, Image) else None
            if pixels is None:
                continue
            space = pixels.color.space
            ink = space.device and space.size == 4 and (space.profile is None or space.channels[-1] in ("k", "black"))
            original = pixels if ink else None if ink_only else pixels._unedited_source()
            if original is not None:
                rgb = pixels.rgba()[..., :3]
                kept[_digest(np.clip(np.rint(rgb * 255.0), 0, 255).astype(np.uint8))] = original
    return kept


def to_cmyk(data: bytes, target: OutputProfile, *, intent: str | None = None,
            kept: dict[bytes, Any] | None = None, device: DeviceTable | None = None) -> bytes:
    """Rewrite a skia PDF so its page colours are CMYK ink for *target*.

    Solid fills and strokes (``rg``/``RG``) become ``k``/``K``, gradient shadings and images
    become ``DeviceCMYK``; the profile itself is declared by the output intent added after this.
    Soft masks are written in DeviceGray of the same luminosity, since they are a mask and not ink. An image listed in
    *kept* is replaced by its original JPEG: a CMYK JPEG keeps its exact ink values, an RGB JPEG
    with a profile is separated from that profile directly.

    Parameters
    ----------
    data : bytes
        A PDF as skia writes it, with a classic cross-reference table.
    target : OutputProfile
        A CMYK profile.
    intent : str, optional
        A rendering intent name. Defaults to relative colorimetric with black point compensation.
    kept : dict of bytes to bytes, optional
        Original JPEG files by pixel digest, from :func:`kept_images`. Defaults to None.
    device : DeviceTable, optional
        The stand-ins of ink and profile colours, written as *target* ink directly. Defaults to None.

    Returns
    -------
    bytes
        The rewritten PDF, every object renumbered in place and a fresh cross-reference table.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from lcms2 import Profile, spaces
    >>> from svgwriter._internal._color._icc_output import output_profile
    >>> from svgwriter.formats.export._vector._pdf_cmyk import to_cmyk
    >>> doc = svg.Document(4, 4)
    >>> _ = doc.rect(0, 0, 4, 4, fill="red")
    >>> pdf = to_cmyk(svg.export.export(doc, "pdf"), output_profile(Profile.from_space(spaces.cmyk).to_bytes()))
    >>> content = __import__("zlib").decompress(pdf[pdf.index(b"stream") + 7:])
    >>> content.count(b" k"), content.count(b" rg")
    (1, 0)
    """
    from ._pdf_objects import _objects

    spans, objects = object_spans(data), _objects(data)
    separation = _Separation(target, intent, max(spans) + 1, device)
    masks, contents = mask_objects(objects), page_contents(objects)
    edits: dict[int, list[Edit]] = {}
    shadings: dict[int, Any] = {}
    images: list[int] = []
    for number, value in objects.items():
        if number in masks or number not in spans:
            continue
        info = value.info if isinstance(value, Stream) else value
        if not isinstance(info, dict):
            continue
        if isinstance(value, Stream) and (number in contents or info.get("Subtype") == "Form" or info.get("PatternType") == 1):
            found = color_edits(_decode(value))
            if found:
                edits[number] = found
        elif isinstance(value, Stream) and info.get("Subtype") == "Image" and info.get("ColorSpace") == _RGB:
            images.append(number)
        if info.get("ShadingType") is not None or isinstance(info.get("Shading"), dict):
            shadings[number] = value
    separation.ink(edit.rgb for found in edits.values() for edit in found if edit.rgb is not None)
    replaced: dict[int, bytes] = {}
    for number, found in edits.items():
        stream = objects[number]
        info = {key: _cmyk_group(value) if key == "Group" else value for key, value in stream.info.items()}
        replaced[number] = stream_object(info, _apply(_decode(stream), found, separation), compress=True)
    for number, value in shadings.items():
        if isinstance(value, dict) and (shading := _cmyk_shading(objects, value, separation)) is not None:
            replaced[number] = serialize(shading)
    for number in images:
        body = _cmyk_image(objects[number], separation, kept or {})
        if body is not None:
            replaced[number] = body
    replaced.update(gray_masks(objects, masks & spans.keys(), separation.add))
    return rebuilt(data, spans, replaced, separation.added)


def _digest(rgb: np.ndarray) -> bytes:
    return hashlib.blake2b(np.ascontiguousarray(rgb).data, digest_size=16).digest() + b"%dx%d" % rgb.shape[:2]


def _apply(content: bytes, edits: list[Edit], separation: _Separation) -> bytes:
    parts, last = [], 0
    for edit in edits:
        if edit.rgb is None:
            replacement = b"/DeviceCMYK " + edit.suffix
        else:
            replacement = _numbers(separation.numbers(edit.rgb)) + b" " + edit.suffix
        parts += [content[last:edit.start], replacement]
        last = edit.end
    parts.append(content[last:])
    return b"".join(parts)


def _numbers(values: Iterable[float]) -> bytes:
    return " ".join(format_number(v, CMYK_PRECISION) for v in values).encode("ascii")


def _cmyk_group(group: Any) -> Any:
    if isinstance(group, dict) and group.get("CS") == _RGB:
        return {**group, "CS": _CMYK}
    return group


def _cmyk_shading(objects: dict[int, Any], value: dict[str, Any], separation: _Separation) -> dict[str, Any] | None:
    """A pattern or shading dictionary with its RGB shading separated, or None when it has none."""
    shading = resolved(objects, value.get("Shading", value))
    if not isinstance(shading, dict) or resolved(objects, shading.get("ColorSpace")) != _RGB:
        return None
    if separation.device is not None:
        from ._pdf_device import press_shading

        shading = press_shading(objects, shading, separation)
        if shading.get("ColorSpace") == _CMYK:
            return {**value, "Shading": shading} if "Shading" in value else shading
    function = _cmyk_function(objects, shading.get("Function"), separation)
    if function is None:
        function = _sampled_ink(objects, shading.get("Function"), separation)
    if function is None:
        tagged = {**shading, "ColorSpace": separation.srgb()}
        return {**value, "Shading": tagged} if "Shading" in value else tagged
    converted = {**shading, "ColorSpace": _CMYK, "Function": function}
    background = shading.get("Background")
    if isinstance(background, list) and len(background) == 3:
        red, green, blue = (min(max(float(v), 0.0), 1.0) for v in background)
        converted["Background"] = separation.numbers((red, green, blue))
    return {**value, "Shading": converted} if "Shading" in value else converted


def _cmyk_function(objects: dict[int, Any], function: Any, separation: _Separation) -> dict[str, Any] | None:
    """An exponential or stitched RGB function rebuilt in ink, split so its blends follow the sRGB ones."""
    function = resolved(objects, function)
    if not isinstance(function, dict):
        return None
    kind = function.get("FunctionType")
    if kind == STITCHING:
        parts = [_cmyk_function(objects, part, separation) for part in resolved(objects, function.get("Functions", []))]
        return None if any(part is None for part in parts) else {**function, "Functions": parts}
    if kind != EXPONENTIAL or len(function.get("C0", ())) != 3 or len(function.get("C1", ())) != 3:
        return None
    start, end = np.array(function["C0"], float), np.array(function["C1"], float)
    exponent = float(function.get("N", 1))
    steps = np.linspace(0.0, 1.0, GRADIENT_SEGMENTS + 1)
    blends = np.clip(start + (end - start) * steps[:, None] ** exponent, 0.0, 1.0)
    samples = [(float(red), float(green), float(blue)) for red, green, blue in blends]
    separation.ink(samples)
    inks = [separation.numbers(color) for color in samples]
    low, high = (float(v) for v in function.get("Domain", [0, 1])[:2])
    pieces = [{"FunctionType": EXPONENTIAL, "Domain": [0, 1], "N": 1, "C0": inks[i], "C1": inks[i + 1]}
              for i in range(GRADIENT_SEGMENTS)]
    bounds = [low + (high - low) * t for t in steps[1:-1]]
    return {"FunctionType": STITCHING, "Domain": [low, high], "Functions": pieces, "Bounds": bounds,
            "Encode": [0, 1] * GRADIENT_SEGMENTS}


def _sampled_ink(objects: dict[int, Any], function: Any, separation: _Separation) -> Ref | None:
    """Any other RGB function (repeating and reflecting gradients) sampled densely in ink."""
    from ._pdf_sampled import sampled_function

    def ink(rgb: np.ndarray) -> np.ndarray:
        colors = [(float(red), float(green), float(blue)) for red, green, blue in rgb]
        separation.ink(colors)
        return np.array([separation.numbers(color) for color in colors], float)

    body = sampled_function(objects, function, ink)
    if body is None:
        return None
    return separation.add(body)


def _embedded_rgb(stream: Stream) -> np.ndarray | None:
    """The pixels of an 8-bit RGB image stream as an ``(H, W, 3)`` array, or None for other images."""
    info = stream.info
    width, height = info.get("Width"), info.get("Height")
    pixels = _decode(stream)
    if info.get("BitsPerComponent") != 8 or not isinstance(width, int) or not isinstance(height, int) \
            or len(pixels) != width * height * 3 or "DecodeParms" in info:
        return None
    return np.frombuffer(pixels, np.uint8).reshape(height, width, 3)


def kept_original(stream: Stream, kept: dict[bytes, Any]) -> Any:
    """What :func:`kept_images` holds for the pixels of an RGB image stream, or None."""
    rgb = _embedded_rgb(stream)
    return kept.get(_digest(rgb)) if rgb is not None else None


def ink_stream(info: dict[str, Any], pixels: Any, space: Any) -> bytes:
    """An image stream holding CMYK *pixels* as 8-bit ink in colour *space*."""
    values = np.clip(np.rint(pixels.to_array() * 255.0), 0, 255).astype(np.uint8)
    plain = {key: value for key, value in info.items() if key not in ("Filter", "Length", "DecodeParms")}
    return stream_object({**plain, "ColorSpace": space}, np.ascontiguousarray(values).tobytes(), compress=True)


def _cmyk_image(stream: Stream, separation: _Separation, kept: dict[bytes, Any]) -> bytes | None:
    """An 8-bit RGB image as CMYK: its own ink, its original JPEG, or separated from sRGB."""
    from ...._internal._color._icc_output import to_profile

    info = stream.info
    rgb = _embedded_rgb(stream)
    if rgb is None:
        return None
    original = kept.get(_digest(rgb))
    if original is not None and not isinstance(original, bytes):
        return _ink_image(info, original, separation)
    if original is not None and (body := _kept_jpeg(info, original, separation)) is not None:
        return body
    ink = to_profile(rgb, separation.target, separation.intent)
    plain = {key: value for key, value in info.items() if key not in ("Filter", "Length", "DecodeParms")}
    return stream_object({**plain, "ColorSpace": _CMYK}, np.ascontiguousarray(ink).tobytes(), compress=True)


def _ink_image(info: dict[str, Any], pixels: Any, separation: _Separation) -> bytes:
    """CMYK pixels as their own ink: ``DeviceCMYK`` when they are the press's ink, else in their own profile."""
    from ...._internal._color._transforms import profile_bytes, profile_key

    space = pixels.color.space
    profile = space.profile
    own = profile is None or space.key == profile_key(separation.target.profile)
    return ink_stream(info, pixels, _CMYK if own else separation.profile(profile_bytes(profile), 4))


def _kept_jpeg(info: dict[str, Any], jpeg: bytes, separation: _Separation) -> bytes | None:
    """The image as its original JPEG: CMYK ink kept as is, RGB separated from its own profile."""
    from ...._internal._color._icc import load_profile
    from ...._internal._color._icc_embedded import embedded_profile
    from ...._internal._color._icc_output import keep_black, print_intent

    components, adobe = _jpeg_layout(jpeg)
    profile = embedded_profile(jpeg)
    plain = {key: value for key, value in info.items() if key not in ("Filter", "Length", "DecodeParms", "SMask")}
    if components == 4:
        space: Any = _CMYK
        if profile is not None and profile != separation.target.data:
            space = separation.profile(profile, 4)
        decode = {"Decode": list(ADOBE_INVERTED_DECODE)} if adobe else {}
        return stream_object({**plain, **decode, "ColorSpace": space, "Filter": Name("DCTDecode")}, jpeg, compress=False)
    parsed = load_profile(profile) if profile is not None and components == 3 else None
    if parsed is None or parsed.color_space != "RGB":
        return None
    from lcms2 import convert

    from ...._internal._codecs._skia import skia_rgba

    device = np.ascontiguousarray(skia_rgba(jpeg, managed=False)[..., :3])
    name, bpc = print_intent(separation.intent)
    ink = np.asarray(convert(device, parsed, separation.target.profile, intent=name, bpc=bpc,
                             **keep_black(separation.target)), dtype=np.uint8)
    return stream_object({**plain, "ColorSpace": _CMYK}, np.ascontiguousarray(ink).tobytes(), compress=True)


def _jpeg_layout(data: bytes) -> tuple[int, bool]:
    """The number of colour components of a JPEG and whether an Adobe marker says CMYK is stored inverted."""
    position, components, adobe = 2, 0, False
    while position + 4 <= len(data) and data[position] == 0xFF:
        marker = data[position + 1]
        length = int.from_bytes(data[position + 2:position + 4], "big")
        segment = data[position + 4:position + 2 + length]
        if marker == JPEG_ADOBE[0] and segment.startswith(JPEG_ADOBE[1]):
            adobe = True
        if marker in JPEG_FRAMES and len(segment) >= 6:
            components = segment[5]
            break
        position += 2 + length
    return components, adobe
