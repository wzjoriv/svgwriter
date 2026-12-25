"""
The font tables a typeface answers from in Python: the table directory, ``head``, ``maxp``, ``OS/2`` and ``fvar``.
"""

from __future__ import annotations

import struct
from typing import Final, NamedTuple

__all__ = ["Axis", "FaceTables", "read_tables", "tag_name", "tag_number"]

SFNT_MAGICS: Final = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1")
COLLECTION_MAGIC: Final = b"ttcf"
HEADER: Final = ">4sHHHH"
RECORD: Final = ">4sIII"
COLLECTION_OFFSET: Final = ">I"
COLLECTION_OFFSETS_AT: Final = 12
UNITS_PER_EM_AT: Final = 18
GLYPH_COUNT_AT: Final = 4
WEIGHT_AT: Final = 4
WIDTH_AT: Final = 6
SELECTION_AT: Final = 62
X_HEIGHT_AT: Final = 86
CAP_HEIGHT_AT: Final = 88
AVERAGE_WIDTH_AT: Final = 2
HEIGHTS_VERSION: Final = 2
ITALIC_BIT: Final = 1
OBLIQUE_BIT: Final = 1 << 9
FVAR_HEADER: Final = ">HHHHHH"
FVAR_AXIS: Final = ">4siiiHH"
FIXED_ONE: Final = 65536.0
HIDDEN_AXIS: Final = 1
DEFAULT_UNITS: Final = 1000
NORMAL_WEIGHT: Final = 400
NORMAL_WIDTH: Final = 5
WEIGHT_STEP: Final = 100
SMALL_WEIGHTS: Final = range(1, 10)


def tag_number(tag: str) -> int:
    """A four-letter table or axis tag as skia's number."""
    return int.from_bytes(tag.encode("latin-1"), "big")


def tag_name(tag: int) -> str:
    """skia's number for a tag as its four letters."""
    return tag.to_bytes(4, "big").decode("latin-1")


class Axis(NamedTuple):
    """One variation axis: its tag, range, default and whether it is hidden."""

    tag: str
    minimum: float
    default: float
    maximum: float
    hidden: bool


class FaceTables(NamedTuple):
    """What text needs from one face's tables, read once."""

    tables: dict[str, bytes]
    units_per_em: int
    glyph_count: int
    weight: int
    width: int
    slant: int
    x_height: float
    cap_height: float
    average_width: float
    axes: tuple[Axis, ...]


def _directory(data: bytes, index: int) -> dict[str, bytes] | None:
    """The tables of face *index* by tag, or None when *data* is not an OpenType font or collection."""
    try:
        start = 0
        if data[:4] == COLLECTION_MAGIC:
            start = struct.unpack_from(COLLECTION_OFFSET, data, COLLECTION_OFFSETS_AT + 4 * index)[0]
        elif index:
            return None
        magic, count = struct.unpack_from(HEADER, data, start)[:2]
        if magic not in SFNT_MAGICS:
            return None
        found = {}
        for number in range(count):
            tag, _, offset, length = struct.unpack_from(RECORD, data, start + struct.calcsize(HEADER)
                                                        + number * struct.calcsize(RECORD))
            if offset + length > len(data):
                return None
            found[tag.decode("latin-1")] = data[offset:offset + length]
    except (struct.error, UnicodeDecodeError):
        return None
    return found


def _number(table: bytes, at: int, layout: str = ">H") -> int:
    """The number at *at* in *table*, or 0 past its end."""
    return struct.unpack_from(layout, table, at)[0] if len(table) >= at + struct.calcsize(layout) else 0


def _axes(fvar: bytes) -> tuple[Axis, ...]:
    if len(fvar) < struct.calcsize(FVAR_HEADER):
        return ()
    _, _, offset, _, count, size = struct.unpack_from(FVAR_HEADER, fvar)
    found = []
    for number in range(count):
        at = offset + number * size
        if at + struct.calcsize(FVAR_AXIS) > len(fvar):
            break
        tag, low, default, high, flags, _ = struct.unpack_from(FVAR_AXIS, fvar, at)
        found.append(Axis(tag.decode("latin-1"), low / FIXED_ONE, default / FIXED_ONE, high / FIXED_ONE,
                          bool(flags & HIDDEN_AXIS)))
    return tuple(found)


def read_tables(data: bytes, index: int = 0) -> FaceTables | None:
    """The tables of face *index* of a font file, or None when it is not one.

    Weight, width and slant follow skia: the OS/2 classes (weights 1 to 9 meaning hundreds) and its italic and
    oblique selection bits.
    """
    tables = _directory(data, index)
    if tables is None or "head" not in tables:
        return None
    os2 = tables.get("OS/2", b"")
    weight = _number(os2, WEIGHT_AT) or NORMAL_WEIGHT
    weight = weight * WEIGHT_STEP if weight in SMALL_WEIGHTS else weight
    selection = _number(os2, SELECTION_AT)
    slant = 2 if selection & OBLIQUE_BIT else int(bool(selection & ITALIC_BIT))
    heights = _number(os2, 0) >= HEIGHTS_VERSION
    return FaceTables(
        tables, _number(tables["head"], UNITS_PER_EM_AT) or DEFAULT_UNITS, _number(tables.get("maxp", b""), GLYPH_COUNT_AT),
        weight, _number(os2, WIDTH_AT) or NORMAL_WIDTH, slant,
        float(_number(os2, X_HEIGHT_AT, ">h")) if heights else 0.0,
        float(_number(os2, CAP_HEIGHT_AT, ">h")) if heights else 0.0,
        float(_number(os2, AVERAGE_WIDTH_AT, ">h")), _axes(tables.get("fvar", b"")))
