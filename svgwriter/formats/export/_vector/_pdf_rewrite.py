"""
Rewriting a PDF skia wrote: finding its objects and colour operators, and writing it back with a fresh
cross-reference table.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from typing import Any

from ...._internal._numbers import format_number
from ._constants import (
    INLINE_IMAGE_END_RE,
    OBJECT_RE,
    PDF_MAX_DEPTH,
    RGB_COLOR_OPERATORS,
    SPACE_OPERATORS,
    TRAILER_SIZE_RE,
)
from ._pdf_objects import Name, Ref, Stream, _Lexer, _stream_raw

__all__ = ["Edit", "color_edits", "mask_objects", "object_spans", "page_contents", "rebuilt", "resolved", "serialize",
           "stream_object"]


@dataclass
class Edit:
    """A run of colour numbers in a content stream to replace with ink values."""

    start: int
    end: int
    rgb: tuple[float, float, float] | None
    suffix: bytes


def object_spans(data: bytes) -> dict[int, tuple[int, int]]:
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


def mask_objects(objects: dict[int, Any]) -> set[int]:
    """Soft mask groups and everything they draw with, which must stay as written."""
    marked: set[int] = set()
    pending: list[Any] = []
    for value in objects.values():
        if isinstance(value, dict) and isinstance(mask := resolved(objects, value.get("SMask")), dict):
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


def page_contents(objects: dict[int, Any]) -> set[int]:
    """The content streams of every page."""
    numbers: set[int] = set()
    for page in objects.values():
        if isinstance(page, dict) and page.get("Type") == "Page":
            contents = resolved(objects, page.get("Contents"))
            items = contents if isinstance(contents, list) else [page.get("Contents")]
            numbers |= {item.number for item in items if isinstance(item, Ref)}
    return numbers


def color_edits(content: bytes) -> list[Edit]:
    """The RGB colour operations of a content stream, with the byte span each replacement covers."""
    lexer = _Lexer(content)
    operands: list[tuple[str, bytes, int]] = []
    edits: list[Edit] = []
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
            edits.append(Edit(numbers[0][2], lexer.pos, _rgb(numbers), b"K" if stroke else b"k"))
        elif text in SPACE_OPERATORS and operands and operands[-1][0] == "name":
            name, start = operands[-1][1], operands[-1][2]
            spaces["stroke" if stroke else "fill"] = name == b"/DeviceRGB"
            if name == b"/DeviceRGB":
                edits.append(Edit(start, lexer.pos, None, text))
        elif text in (b"sc", b"scn", b"SC", b"SCN") and rgb and spaces["stroke" if stroke else "fill"]:
            edits.append(Edit(numbers[0][2], lexer.pos, _rgb(numbers), text))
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


def resolved(objects: dict[int, Any], value: Any) -> Any:
    for _ in range(PDF_MAX_DEPTH):
        if not isinstance(value, Ref):
            return value
        value = objects.get(value.number)
    return None


def stream_object(info: dict[str, Any], body: bytes, *, compress: bool) -> bytes:
    if compress:
        body = zlib.compress(body)
        info = {**info, "Filter": Name("FlateDecode")}
    head = serialize({**{k: v for k, v in info.items() if k != "Length"}, "Length": len(body)})
    return head + b"\nstream\n" + body + b"\nendstream"


def serialize(value: Any) -> bytes:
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
        return b"[" + b" ".join(serialize(item) for item in value) + b"]"
    if isinstance(value, dict):
        return b"<<" + b"\n".join(serialize(Name(key)) + b" " + serialize(item) for key, item in value.items()) + b">>"
    raise TypeError(f"cannot write {type(value).__name__} into a PDF")


def rebuilt(data: bytes, spans: dict[int, tuple[int, int]], replaced: dict[int, bytes], extra: list[bytes]) -> bytes:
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

