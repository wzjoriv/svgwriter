"""
CMYK pages: the sRGB colours, gradients and images skia writes, separated through a print profile.
"""

from __future__ import annotations

import hashlib
import zlib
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
    INLINE_IMAGE_END_RE,
    JPEG_ADOBE,
    JPEG_FRAMES,
    OBJECT_RE,
    PDF_MAX_DEPTH,
    RGB_COLOR_OPERATORS,
    SPACE_OPERATORS,
    STITCHING,
    TRAILER_SIZE_RE,
)
from ._pdf_objects import Name, Ref, Stream, _decode, _Lexer, _stream_raw

if TYPE_CHECKING:
    from ...._internal._color._icc_output import OutputProfile
    from ...._internal._color._sentinels import DeviceTable
    from ....document import Document

__all__ = ["kept_images", "to_cmyk"]

_RGB, _CMYK = Name("DeviceRGB"), Name("DeviceCMYK")


@dataclass
class _Edit:
    """A run of colour numbers in a content stream to replace with ink values."""

    start: int
    end: int
    rgb: tuple[float, float, float] | None
    suffix: bytes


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
            self.profiles[data] = Ref(self.first_new + len(self.added))
            self.added.append(_stream({"N": components}, data, compress=True))
        return [Name("ICCBased"), self.profiles[data]]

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
        from ._pdf_device import press_values

        if self.device is not None and (color := self.device.lookup(rgb)) is not None:
            return press_values(color, self.target)
        self.ink([rgb])
        return [round(v, CMYK_PRECISION) for v in self.colors[rgb]]


def kept_images(documents: Iterable[Document]) -> dict[bytes, bytes]:
    """The original JPEG files of unedited images, keyed by the pixels skia will embed for them.

    Parameters
    ----------
    documents : iterable of Document
        The pages being exported.

    Returns
    -------
    dict of bytes to bytes
        A digest of the ``uint8`` RGB pixels an image is drawn with, mapped to the JPEG file it
        was opened from, for opaque images still exactly as decoded.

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

    kept: dict[bytes, bytes] = {}
    for document in documents:
        for element in document.root.iter():
            pixels = element.pixels if isinstance(element, Image) else None
            original = pixels._unedited_source() if pixels is not None else None
            if pixels is not None and original is not None:
                rgb = pixels.rgba()[..., :3]
                kept[_digest(np.clip(np.rint(rgb * 255.0), 0, 255).astype(np.uint8))] = original
    return kept


def to_cmyk(data: bytes, target: OutputProfile, *, intent: str | None = None,
            kept: dict[bytes, bytes] | None = None, device: DeviceTable | None = None) -> bytes:
    """Rewrite a skia PDF so its page colours are CMYK ink for *target*.

    Solid fills and strokes (``rg``/``RG``) become ``k``/``K``, gradient shadings and images
    become ``DeviceCMYK``; the profile itself is declared by the output intent added after this.
    Soft masks stay as they are, since their luminosity is a mask and not ink. An image listed in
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

    spans, objects = _spans(data), _objects(data)
    separation = _Separation(target, intent, max(spans) + 1, device)
    masks, contents = _mask_objects(objects), _page_contents(objects)
    edits: dict[int, list[_Edit]] = {}
    shadings: dict[int, Any] = {}
    images: list[int] = []
    for number, value in objects.items():
        if number in masks or number not in spans:
            continue
        info = value.info if isinstance(value, Stream) else value
        if not isinstance(info, dict):
            continue
        if isinstance(value, Stream) and (number in contents or info.get("Subtype") == "Form" or info.get("PatternType") == 1):
            found = _color_edits(_decode(value))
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
        replaced[number] = _stream(info, _apply(_decode(stream), found, separation), compress=True)
    for number, value in shadings.items():
        if isinstance(value, dict) and (shading := _cmyk_shading(objects, value, separation)) is not None:
            replaced[number] = _serialize(shading)
    for number in images:
        body = _cmyk_image(objects[number], separation, kept or {})
        if body is not None:
            replaced[number] = body
    return _rebuilt(data, spans, replaced, separation.added)


def _digest(rgb: np.ndarray) -> bytes:
    return hashlib.blake2b(np.ascontiguousarray(rgb).data, digest_size=16).digest() + b"%dx%d" % rgb.shape[:2]


def _spans(data: bytes) -> dict[int, tuple[int, int]]:
    """Where each ``N 0 obj ... endobj`` lies, streams skipped by their length."""
    spans: dict[int, tuple[int, int]] = {}
    floor = 0
    for match in OBJECT_RE.finditer(data):
        if match.start() < floor:
            continue
        lexer = _Lexer(data, match.end())
        token = lexer.token()
        if token is None:
            break
        value = lexer.value(token, refs=True)
        end = lexer.pos
        if isinstance(value, dict) and (stream := _stream_raw(data, value, end)) is not None:
            end = stream[1]
        close = data.find(b"endobj", end)
        if close < 0:
            break
        floor = close + len(b"endobj")
        spans[int(match.group(1))] = (match.start(), floor)
    return spans


def _mask_objects(objects: dict[int, Any]) -> set[int]:
    """Soft mask groups and everything they draw with, which must stay as written."""
    marked: set[int] = set()
    pending: list[Any] = []
    for value in objects.values():
        if isinstance(value, dict) and isinstance(mask := _resolved(objects, value.get("SMask")), dict):
            pending.append(mask.get("G"))
        elif isinstance(value, Stream) and isinstance(value.info.get("SMask"), Ref):
            pending.append(value.info["SMask"])
    while pending:
        item = pending.pop()
        if isinstance(item, Ref):
            if item.number in marked:
                continue
            marked.add(item.number)
            item = objects.get(item.number)
        if isinstance(item, Stream):
            pending.append(item.info)
        elif isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return marked


def _page_contents(objects: dict[int, Any]) -> set[int]:
    """The content streams of every page."""
    numbers: set[int] = set()
    for page in objects.values():
        if isinstance(page, dict) and page.get("Type") == "Page":
            contents = _resolved(objects, page.get("Contents"))
            items = contents if isinstance(contents, list) else [page.get("Contents")]
            numbers |= {item.number for item in items if isinstance(item, Ref)}
    return numbers


def _color_edits(content: bytes) -> list[_Edit]:
    """The RGB colour operations of a content stream, with the byte span each replacement covers."""
    lexer = _Lexer(content)
    operands: list[tuple[str, bytes, int]] = []
    edits: list[_Edit] = []
    spaces, stack = {"fill": False, "stroke": False}, []
    while (token := lexer.token()) is not None:
        kind, text = token
        if kind != "word":
            operands.append((kind, text, lexer.pos - len(text)))
            continue
        numbers = operands[-3:]
        rgb = len(numbers) == 3 and all(item[0] == "num" for item in numbers)
        stroke = text[:1].isupper()
        if text in RGB_COLOR_OPERATORS and rgb:
            edits.append(_Edit(numbers[0][2], lexer.pos, _rgb(numbers), b"K" if stroke else b"k"))
        elif text in SPACE_OPERATORS and operands and operands[-1][0] == "name":
            name, start = operands[-1][1], operands[-1][2]
            spaces["stroke" if stroke else "fill"] = name == b"/DeviceRGB"
            if name == b"/DeviceRGB":
                edits.append(_Edit(start, lexer.pos, None, text))
        elif text in (b"sc", b"scn", b"SC", b"SCN") and rgb and spaces["stroke" if stroke else "fill"]:
            edits.append(_Edit(numbers[0][2], lexer.pos, _rgb(numbers), text))
        elif text == b"q":
            stack.append(dict(spaces))
        elif text == b"Q" and stack:
            spaces = stack.pop()
        elif text == b"BI":
            end = INLINE_IMAGE_END_RE.search(content, lexer.pos)
            lexer.pos = end.end() if end else len(content)
        operands = []
    return edits


def _rgb(numbers: list[tuple[str, bytes, int]]) -> tuple[float, float, float]:
    red, green, blue = (min(max(float(item[1]), 0.0), 1.0) for item in numbers)
    return red, green, blue


def _apply(content: bytes, edits: list[_Edit], separation: _Separation) -> bytes:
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
    shading = _resolved(objects, value.get("Shading", value))
    if not isinstance(shading, dict) or _resolved(objects, shading.get("ColorSpace")) != _RGB:
        return None
    if separation.device is not None:
        from ._pdf_device import press_shading

        shading = press_shading(objects, shading, separation)
        if shading.get("ColorSpace") == _CMYK:
            return {**value, "Shading": shading} if "Shading" in value else shading
    function = _cmyk_function(objects, shading.get("Function"), separation)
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
    function = _resolved(objects, function)
    if not isinstance(function, dict):
        return None
    kind = function.get("FunctionType")
    if kind == STITCHING:
        parts = [_cmyk_function(objects, part, separation) for part in _resolved(objects, function.get("Functions", []))]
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


def _resolved(objects: dict[int, Any], value: Any) -> Any:
    for _ in range(PDF_MAX_DEPTH):
        if not isinstance(value, Ref):
            return value
        value = objects.get(value.number)
    return None


def _cmyk_image(stream: Stream, separation: _Separation, kept: dict[bytes, bytes]) -> bytes | None:
    """An 8-bit RGB image as CMYK, or its original JPEG when it is listed in *kept*."""
    from ...._internal._color._icc_output import to_profile

    info = stream.info
    width, height = info.get("Width"), info.get("Height")
    pixels = _decode(stream)
    if info.get("BitsPerComponent") != 8 or not isinstance(width, int) or not isinstance(height, int) \
            or len(pixels) != width * height * 3 or "DecodeParms" in info:
        return None
    rgb = np.frombuffer(pixels, np.uint8).reshape(height, width, 3)
    original = kept.get(_digest(rgb))
    if original is not None and (body := _kept_jpeg(info, original, separation)) is not None:
        return body
    ink = to_profile(rgb, separation.target, separation.intent)
    plain = {key: value for key, value in info.items() if key not in ("Filter", "Length", "DecodeParms")}
    return _stream({**plain, "ColorSpace": _CMYK}, np.ascontiguousarray(ink).tobytes(), compress=True)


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
        return _stream({**plain, **decode, "ColorSpace": space, "Filter": Name("DCTDecode")}, jpeg, compress=False)
    parsed = load_profile(profile) if profile is not None and components == 3 else None
    if parsed is None or parsed.color_space != "RGB":
        return None
    from lcms2 import convert

    from ...._internal._codecs._skia import skia_rgba

    device = np.ascontiguousarray(skia_rgba(jpeg, managed=False)[..., :3])
    name, bpc = print_intent(separation.intent)
    ink = np.asarray(convert(device, parsed, separation.target.profile, intent=name, bpc=bpc,
                             **keep_black(separation.target)), dtype=np.uint8)
    return _stream({**plain, "ColorSpace": _CMYK}, np.ascontiguousarray(ink).tobytes(), compress=True)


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


def _stream(info: dict[str, Any], body: bytes, *, compress: bool) -> bytes:
    if compress:
        body = zlib.compress(body)
        info = {**info, "Filter": Name("FlateDecode")}
    head = _serialize({**{k: v for k, v in info.items() if k != "Length"}, "Length": len(body)})
    return head + b"\nstream\n" + body + b"\nendstream"


def _serialize(value: Any) -> bytes:
    """PDF syntax for a parsed value; strings are written as hex, which reads back the same bytes."""
    if isinstance(value, bool):
        return b"true" if value else b"false"
    if value is None:
        return b"null"
    if isinstance(value, Ref):
        return b"%d 0 R" % value.number
    if isinstance(value, Name):
        return b"/" + "".join(c if c.isalnum() or c in "-_.+" else f"#{ord(c):02x}" for c in value).encode("latin-1")
    if isinstance(value, int):
        return b"%d" % value
    if isinstance(value, float):
        return format_number(value, 6).encode("ascii")
    if isinstance(value, bytes):
        return b"<" + value.hex().encode("ascii") + b">"
    if isinstance(value, list):
        return b"[" + b" ".join(_serialize(item) for item in value) + b"]"
    if isinstance(value, dict):
        return b"<<" + b"\n".join(_serialize(Name(key)) + b" " + _serialize(item) for key, item in value.items()) + b">>"
    raise TypeError(f"cannot write {type(value).__name__} into a PDF")


def _rebuilt(data: bytes, spans: dict[int, tuple[int, int]], replaced: dict[int, bytes], extra: list[bytes]) -> bytes:
    """*data* with replaced object bodies, new objects appended and a cross-reference table to match."""
    first = min(start for start, _ in spans.values())
    out = bytearray(data[:first])
    offsets: dict[int, int] = {}
    for number in sorted(spans):
        start, end = spans[number]
        offsets[number] = len(out)
        if number in replaced:
            out += b"%d 0 obj\n" % number + replaced[number] + b"\nendobj\n"
        else:
            out += data[start:end] + b"\n"
    size = max(spans) + 1
    for index, body in enumerate(extra):
        offsets[size + index] = len(out)
        out += b"%d 0 obj\n" % (size + index) + body + b"\nendobj\n"
    size += len(extra)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % size
    for number in range(1, size):
        out += b"%010d 00000 n \n" % offsets[number] if number in offsets else b"0000000000 65535 f \n"
    trailer = data[data.rindex(b"trailer"):]
    trailer = trailer[:trailer.index(b"startxref")]
    out += TRAILER_SIZE_RE.sub(b"/Size %d" % size, trailer) + b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)
