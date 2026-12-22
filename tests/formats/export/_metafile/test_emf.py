"""EMF out: a well-formed record stream, and on Windows a picture GDI draws like the original."""

from __future__ import annotations

import struct
import sys
import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.errors import ExportLossWarning
from svgwriter.formats.export._metafile._constants import EMR

NAMES = {number: name for name, number in EMR.items()}


def _emf(doc: svg.Document) -> bytes:
    data = doc.export("emf")
    assert isinstance(data, bytes)
    return data


def _records(data: bytes) -> list[tuple[str, bytes]]:
    found, offset = [], 0
    while offset < len(data):
        kind, size = struct.unpack_from("<II", data, offset)
        assert size % 4 == 0 and size >= 8
        found.append((NAMES.get(kind, str(kind)), data[offset + 8:offset + size]))
        offset += size
    return found


def _drawing() -> svg.Document:
    doc = svg.Document(120, 60)
    doc.rect(5, 5, 50, 30, rx=5, fill="gold", stroke="navy", stroke_width=3)
    doc.circle(90, 25, 18, fill="teal")
    doc.path("M10 50 C40 40 80 60 110 50", fill="none", stroke="crimson", stroke_width=2, stroke_dasharray="6 3")
    return doc


def test_the_stream_is_well_formed():
    data = _emf(_drawing())
    records = _records(data)
    assert records[0][0] == "HEADER" and records[-1][0] == "EOF"
    signature, _, size, count = struct.unpack_from("<IIII", records[0][1], 32)
    assert signature == 0x464D4520 and size == len(data) and count == len(records)


def test_shapes_become_paths_with_pens_and_brushes():
    kinds = [name for name, _ in _records(_emf(_drawing()))]
    assert kinds.count("BEGINPATH") == 3 and kinds.count("EXTCREATEPEN") == 3
    assert "POLYBEZIERTO" in kinds and "STROKEANDFILLPATH" in kinds and "STROKEPATH" in kinds


def test_text_stays_text():
    doc = svg.Document(100, 30)
    doc.text("Hi there", x=10, y=20, font_size=14, font_family="Arial", font_weight="bold")
    records = dict(_records(_emf(doc)))
    font = records["EXTCREATEFONTINDIRECTW"]
    height, weight = struct.unpack_from("<i", font, 4)[0], struct.unpack_from("<i", font, 20)[0]
    face = font[32:96].decode("utf-16-le").rstrip("\x00")
    assert height == -14 * 16 and weight == 700 and face == "Arial"
    text = records["EXTTEXTOUTW"]
    count, offset = struct.unpack_from("<II", text, 36)
    assert text[offset - 8:offset - 8 + count * 2].decode("utf-16-le") == "Hi there"


def test_pictures_and_losses_are_reported():
    doc = svg.Document(40, 40)
    doc.add(svg.Image(np.ones((4, 4, 4)) * 0.5, 0, 0, 20, 20))
    doc.circle(30, 30, 8, fill="blue", fill_opacity=0.5)
    with pytest.warns(ExportLossWarning, match="translucent shape written opaque"):
        kinds = [name for name, _ in _records(_emf(doc))]
    assert "ALPHABLEND" in kinds


@pytest.mark.skipif(sys.platform != "win32", reason="GDI plays metafiles on Windows only")
def test_gdi_draws_it_like_the_original():
    from tests.formats.export._metafile._gdi import play

    doc = _drawing()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExportLossWarning)
        drawn = play(_emf(doc), 120, 60)
    expected = doc.rasterize(background="white")[..., :3]
    assert drawn.shape == expected.shape and np.abs(drawn - expected).mean() < 0.03
