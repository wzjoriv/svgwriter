"""
PDF content beyond paths: images, clipping paths and text, as handlers for the PDF reader.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Final

import numpy as np

from ...._internal._backend import lazy_backend
from ...._internal._constants import BOLD_WEIGHT
from ....model.transform.matrix import Matrix
from ._constants import (
    BF_CHAR_RE,
    BF_RANGE_RE,
    CHANNEL_MAX,
    COMPONENTS,
    DEFAULT_TEXT_SIZE,
    FONT_FILES,
    GAP_TOLERANCE,
    HEX_RE,
    MATRIX_TOLERANCE,
    RANGE_RE,
    SPACE_FRACTION,
    STYLE_RE,
    SUBSET_RE,
    TEXT_DIGITS,
    WORD_RE,
)

if TYPE_CHECKING:
    import skia as sk

    from ._pdf_painter import _Painter
else:
    sk = lazy_backend(globals(), "PDF export")

__all__ = ["CONTENT_HANDLERS", "draw_image"]


def _filters(info: dict[str, Any]) -> list[str]:
    value = info.get("Filter")
    return [str(v) for v in value] if isinstance(value, list) else [str(value)] if value else []


def _image_space(painter: _Painter, value: Any) -> tuple[int | None, dict[str, Any]]:
    """The channel count of an image color space, and the ``Image`` keywords keeping four-channel ink."""
    from ._pdf_objects import Stream, _decode, _resolve

    space = _resolve(painter.objects, value)
    name = str(space[0] if isinstance(space, list) else space)
    if name == "ICCBased" and len(space) > 1 and isinstance(profile := _resolve(painter.objects, space[1]), Stream):
        channels = profile.info.get("N")
        return (channels, {"profile": _decode(profile)}) if channels in (1, 3, 4) else (None, {})
    channels = COMPONENTS.get(name)
    return channels, {"space": "cmyk"} if channels == 4 else {}


def _samples(painter: _Painter, stream: Any) -> tuple[np.ndarray, dict[str, Any]] | None:
    """An image XObject's pixels as straight floats with alpha last, and the ``Image`` keywords of their space.

    Gray becomes RGB; CMYK stays ink, in its ICC profile when it has one.
    """
    from ....model.elements.structure import Pixels

    info = stream.info
    filters = _filters(info)
    if "DCTDecode" in filters or "JPXDecode" in filters:
        try:
            return Pixels.decode(stream.raw).rgba(), {}
        except ValueError:
            return None
    if any(f not in ("FlateDecode",) for f in filters) or int(info.get("BitsPerComponent", 8)) != 8:
        return None
    width, height = int(info.get("Width", 0)), int(info.get("Height", 0))
    channels, keywords = _image_space(painter, info.get("ColorSpace"))
    if channels is None or not width or not height:
        return None
    from ._pdf_objects import _decode, _resolve

    data = _decode(stream) if filters else stream.raw
    raw = np.frombuffer(data[:width * height * channels], np.uint8)
    if raw.size < width * height * channels:
        return None
    pixels = raw.reshape(height, width, channels).astype(np.float32) / CHANNEL_MAX
    if channels == 1:
        pixels, keywords = np.repeat(pixels, 3, axis=2), {}
    alpha = np.ones((height, width, 1), np.float32)
    mask = _resolve(painter.objects, info.get("SMask"))
    if mask is not None and hasattr(mask, "info"):
        soft = _samples(painter, mask)
        if soft is not None and soft[0].shape[:2] == (height, width):
            alpha = soft[0][..., :1]
    return np.concatenate([pixels, alpha], axis=2), keywords


def draw_image(painter: _Painter, stream: Any) -> None:
    """``Do`` on an image XObject: an ``<image>`` mapped through the CTM onto the unit square."""
    from ....model.elements.structure import Image

    found = _samples(painter, stream)
    if found is None:
        return
    pixels, keywords = found
    rows, columns = pixels.shape[:2]
    image = Image(pixels, 0, 0, columns, rows, preserve_aspect_ratio="none", **keywords)
    if stream.info.get("Interpolate") is False:
        image.set("image-rendering", "pixelated")
    image.matrix = painter.state.ctm @ Matrix(1 / columns, 0, 0, -1 / rows, 0, 1)
    if painter.state.clip:
        _clip(image, painter.state.clip)
    painter.shapes.append(image)


def _clip(element: Any, ops: list[Any]) -> None:
    """Clip *element* (in page space) to the outline *ops*, given in page space too."""
    from ._reading import Shape, _path

    outline = _path(Shape(ops))
    outline.matrix = element.matrix.inverse() if element.matrix is not None else outline.matrix
    element.clip(outline)


def _set_clip(painter: _Painter, evenodd: bool) -> None:
    """``W``/``W*``: the current path becomes the clip once it is painted (or discarded with ``n``)."""
    painter.pending_clip = evenodd


def _text_begin(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    painter.text_matrix = painter.line_matrix = Matrix()


def _font(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    """``Tf``: font resource and size.

    Family, weight and slant come from the embedded font program when there is one, else from the
    descriptor or the base name, matched against the installed families.
    """
    from ._pdf_objects import _numbers

    font = painter.resource(resources, "Font", operands[0]) or {}
    font = font if isinstance(font, dict) else {}
    key = id(font)
    if key not in painter.fonts:
        base = SUBSET_RE.sub("", str(font.get("BaseFont", "")).lstrip("/"))
        style = base.lower()
        face = _embedded(painter, font) or (
            (_family(STYLE_RE.sub("", base)), "bold" in style, "italic" in style or "oblique" in style) if base
            else _described(painter, font))
        painter.fonts[key] = (face, (2 if str(font.get("Subtype", "")).lstrip("/") == "Type0" else 1,
                                     _to_unicode(painter, font.get("ToUnicode"))))
    painter.text_font, painter.text_codes = painter.fonts[key]
    painter.text_size = _numbers(operands[1:], 1)[0]


def _descriptor(painter: _Painter, font: dict[str, Any]) -> dict[str, Any]:
    """The ``/FontDescriptor`` of *font*, or of its descendant font for a composite (Type 0) font."""
    from ._pdf_objects import _resolve

    descendants = _resolve(painter.objects, font.get("DescendantFonts"))
    if isinstance(descendants, list) and descendants:
        child = _resolve(painter.objects, descendants[0])
        font = child if isinstance(child, dict) else font
    descriptor = _resolve(painter.objects, font.get("FontDescriptor"))
    return descriptor if isinstance(descriptor, dict) else {}


def _embedded(painter: _Painter, font: dict[str, Any]) -> tuple[str, bool, bool] | None:
    """Family, bold and italic read from the embedded font program (TrueType or OpenType), if it loads."""

    from ._pdf_objects import Stream, _decode, _resolve

    descriptor = _descriptor(painter, font)
    for key in FONT_FILES:
        program = _resolve(painter.objects, descriptor.get(key))
        if not isinstance(program, Stream):
            continue
        face = sk.Typeface.MakeFromData(sk.Data.MakeWithCopy(_decode(program)))
        if face is None or not face.getFamilyName():
            continue
        style = face.fontStyle()
        return (_family(face.getFamilyName()), style.weight() >= BOLD_WEIGHT,
                style.slant() != sk.FontStyle.Slant.kUpright_Slant)
    return None


def _described(painter: _Painter, font: dict[str, Any]) -> tuple[str, bool, bool]:
    """Family, bold and italic of a font without a base name (Type 3), read from its ``/FontDescriptor``.

    Variable fonts are written as Type 3 glyph procedures, whose descriptor still names the family and weight.
    """
    from ._pdf_objects import _numbers, _resolve

    descriptor = _resolve(painter.objects, font.get("FontDescriptor"))
    descriptor = descriptor if isinstance(descriptor, dict) else {}
    name = SUBSET_RE.sub("", str(descriptor.get("FontName", "")).lstrip("/"))
    raw = descriptor.get("FontFamily", b"")
    family = (raw.decode("latin-1") if isinstance(raw, bytes) else str(raw).strip("()")) or STYLE_RE.sub("", name)
    weight = _numbers([descriptor.get("FontWeight", 400)], 1)[0]
    angle = _numbers([descriptor.get("ItalicAngle", 0)], 1)[0]
    style = name.lower()
    return (_family(family), weight >= BOLD_WEIGHT or "bold" in style,
            bool(angle) or "italic" in style or "oblique" in style)


def _family(name: str) -> str:
    """A font family from a PostScript base name: as written when installed, else the installed family it squashes.

    ``DejaVuSerif`` becomes ``DejaVu Serif`` when that family is installed; an unknown name is split into words.
    """
    if not name:
        return "serif"
    spaced = WORD_RE.sub(" ", name)
    for candidate in dict.fromkeys((name, spaced)):
        if sk.Typeface(candidate).getFamilyName().lower() == candidate.lower():
            return candidate
    from ...._internal._presets import FONTS

    registered = {_squashed(family): family for family in FONTS.list()}
    return registered.get(_squashed(name)) or _installed_families().get(_squashed(name), name)


def _squashed(name: str) -> str:
    return "".join(name.split()).lower()


@lru_cache(maxsize=1)
def _installed_families() -> dict[str, str]:
    """Installed font families keyed by their name without spaces, in lower case."""
    manager = sk.FontMgr.RefDefault()
    return {_squashed(manager.getFamilyName(index)): manager.getFamilyName(index) for index in range(manager.countFamilies())}


def _to_unicode(painter: _Painter, value: Any) -> dict[int, str]:
    """The character codes of a ``/ToUnicode`` CMap mapped to their text (empty when there is none)."""
    from ._pdf_objects import _decode, _resolve

    stream = _resolve(painter.objects, value)
    if stream is None or not hasattr(stream, "info"):
        return {}
    cmap = _decode(stream).decode("latin-1") if stream.info.get("Filter") else stream.raw.decode("latin-1")
    table: dict[int, str] = {}
    for block in BF_CHAR_RE.findall(cmap):
        codes = HEX_RE.findall(block)
        for code, text in zip(codes[::2], codes[1::2], strict=False):
            table[int(code, 16)] = _utf16(text)
    for block in BF_RANGE_RE.findall(cmap):
        for low, high, target in RANGE_RE.findall(block):
            first, last = int(low, 16), int(high, 16)
            if target.startswith("["):
                for offset, text in enumerate(HEX_RE.findall(target)):
                    table[first + offset] = _utf16(text)
            else:
                start = int(target[1:-1], 16)
                width = len(target) - 2
                for offset in range(last - first + 1):
                    table[first + offset] = _utf16(format(start + offset, f"0{width}X"))
    return table


def _utf16(hex_text: str) -> str:
    return bytes.fromhex(hex_text).decode("utf-16-be", errors="replace")


def _move(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    from ._pdf_objects import _numbers

    tx, ty = _numbers(operands, 2)
    painter.line_matrix = painter.line_matrix @ Matrix.translate(tx, ty)
    painter.text_matrix = painter.line_matrix


def _set_matrix(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    from ._pdf_objects import _numbers

    painter.text_matrix = painter.line_matrix = Matrix(*_numbers(operands, 6))


def _next_line(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    painter.line_matrix = painter.line_matrix @ Matrix.translate(0, -painter.leading)
    painter.text_matrix = painter.line_matrix


@dataclass
class TextLine:
    """The ``<text>`` being built for one baseline, and the run that text is appended to.

    Attributes
    ----------
    text : Text
        The element holding the line.
    origin : Matrix
        Page placement of the line's start, before the y flip.
    base : tuple
        Style of the ``<text>`` element itself.
    run : Text or TSpan
        Where text in the current style goes.
    style : tuple
        Style of *run*.
    end : Matrix
        Page placement just after the last character shown.
    """

    text: Any
    origin: Matrix
    base: tuple[Any, ...]
    run: Any
    style: tuple[Any, ...]
    end: Matrix


def _show(painter: _Painter, text: str) -> None:
    """Show *text* at the current text position and advance by its measured width.

    Text on the baseline of the previous run, to its right with nothing painted in between, joins
    that ``<text>``: in the same run when the style matches and the gap is at most a space, else as a
    ``<tspan>`` carrying the style changes (and its own ``x`` when it does not start where the text
    flow puts it).
    """
    from ....model.elements.text import Text
    from ....ops._text_ops import text_width
    from ._reading import _svg_paint

    if not text.strip():
        return
    family, bold, italic = painter.text_font
    size = painter.text_size or DEFAULT_TEXT_SIZE
    style = (family, bold, italic, size, painter.state.fill, painter.state.fill_alpha * painter.state.group_alpha,
             id(painter.state.clip))
    if not _join_line(painter, text, style):
        run = Text(text, x=0, y=0, font_size=size, font_family=family, fill=_svg_paint(painter.state.fill),
                   font_weight="bold" if bold else None, font_style="italic" if italic else None,
                   xml_space="preserve")
        if style[5] < 1:
            run.set("fill-opacity", style[5])
        origin = painter.state.ctm @ painter.text_matrix
        run.matrix = origin @ Matrix.scale(1, -1)
        if painter.state.clip:
            _clip(run, painter.state.clip)
        painter.shapes.append(run)
        painter.line = TextLine(run, origin, style, run, style, origin)
    width = text_width(text, font_family=family, font_size=size,
                       font_weight="bold" if bold else "normal", font_style="italic" if italic else "normal")
    painter.text_matrix = painter.text_matrix @ Matrix.translate(width, 0)
    if painter.line is not None:
        painter.line.end = painter.state.ctm @ painter.text_matrix


def _join_line(painter: _Painter, text: str, style: tuple[Any, ...]) -> bool:
    """Add *text* to the current line's ``<text>`` when it continues that line; False when it starts a new one."""
    from ....ops._text_ops import text_width

    line = painter.line
    if line is None or not painter.shapes or painter.shapes[-1] is not line.text or line.base[6] != style[6]:
        return False
    start = painter.state.ctm @ painter.text_matrix
    try:
        step = line.end.inverse() @ start
        local = line.origin.inverse() @ start
    except ValueError:
        return False
    size = style[3]
    if (abs(step.a - 1) > MATRIX_TOLERANCE or abs(step.d - 1) > MATRIX_TOLERANCE or abs(step.b) > MATRIX_TOLERANCE
            or abs(step.c) > MATRIX_TOLERANCE or abs(step.f) > size * GAP_TOLERANCE
            or step.e < -size * GAP_TOLERANCE):
        return False
    family, bold, italic, previous_size = line.style[:4]
    space = text_width(" ", font_family=family, font_size=previous_size,
                       font_weight="bold" if bold else "normal", font_style="italic" if italic else "normal")
    spaced = step.e > space * SPACE_FRACTION
    flowing = abs(step.e - (space if spaced else 0.0)) <= size * GAP_TOLERANCE
    if style == line.style and flowing:
        line.run.add(" " + text if spaced else text)
        return True
    if spaced:
        line.text.add(" ")
    changes = _style_changes(line.base, style)
    if not changes and flowing:
        line.text.add(text)
        line.run, line.style = line.text, style
        return True
    line.run = line.text.span(text, **changes, **({} if flowing else {"x": round(local.e, TEXT_DIGITS)}))
    line.style = style
    return True


def _style_changes(base: tuple[Any, ...], style: tuple[Any, ...]) -> dict[str, Any]:
    """``<tspan>`` attributes turning the ``<text>`` style *base* into *style*."""
    from ._reading import _svg_paint

    changes: dict[str, Any] = {}
    if style[0] != base[0]:
        changes["font_family"] = style[0]
    if style[1] != base[1]:
        changes["font_weight"] = "bold" if style[1] else "normal"
    if style[2] != base[2]:
        changes["font_style"] = "italic" if style[2] else "normal"
    if style[3] != base[3]:
        changes["font_size"] = style[3]
    if style[4] != base[4]:
        changes["fill"] = _svg_paint(style[4])
    if style[5] != base[5]:
        changes["fill_opacity"] = style[5]
    return changes


def _string(painter: _Painter, value: Any) -> str:
    """A shown string as text: codes looked up in the font's ``/ToUnicode`` map, else read as Latin-1."""
    if not isinstance(value, bytes | bytearray):
        return str(value)
    width, table = painter.text_codes
    if not table:
        return value.decode("latin-1")
    codes = [int.from_bytes(value[i:i + width], "big") for i in range(0, len(value) - width + 1, width)]
    return "".join(table.get(code, chr(code) if width == 1 else "") for code in codes)


def _show_text(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    _show(painter, _string(painter, operands[-1]))


def _show_array(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    """``TJ``: strings with kerning adjustments (thousandths of an em), shown as one run."""
    parts = operands[-1] if isinstance(operands[-1], list) else []
    _show(painter, "".join(_string(painter, p) for p in parts if not isinstance(p, int | float)))


def _quote(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    _next_line(painter, [], resources)
    _show(painter, _string(painter, operands[-1]))


def _leading(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    from ._pdf_objects import _numbers

    painter.leading = _numbers(operands, 1)[0]


def _move_leading(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    from ._pdf_objects import _numbers

    painter.leading = -_numbers(operands, 2)[1]
    _move(painter, operands, resources)


CONTENT_HANDLERS: Final = {
    "W": lambda p, o, r: _set_clip(p, False),
    "W*": lambda p, o, r: _set_clip(p, True),
    "BT": _text_begin,
    "Tf": _font,
    "Td": _move,
    "TD": _move_leading,
    "Tm": _set_matrix,
    "T*": _next_line,
    "TL": _leading,
    "Tj": _show_text,
    "TJ": _show_array,
    "'": _quote,
    '"': _quote,
}
