from __future__ import annotations

import hashlib
import struct
import warnings

import pytest

import svgwriter as svg
from svgwriter.errors import ExportLossWarning
from svgwriter.formats.export._plotter._fcm import encode
from svgwriter.formats.export._plotter._fcm_read import parse_fcm

MACHINE_TESTED = "ffa0e48d8d82f4a1e93df681e433adafa22f57b9b1e7ba8f46b56bbb16463840"
"""SHA-256 of ``samples/vectorcraft-test-sheet.fcm`` in github.com/plasticbugs/vectorcraft-scanncut (commit
7466f07), the test sheet its author cut on a ScanNCut."""
KAPPA = 0.5522847498


def u32(data: bytes, at: int) -> int:
    return struct.unpack_from("<I", data, at)[0]


def circle(cx: float, cy: float, r: float):
    k = KAPPA * r
    return ((cx + r, cy), [((cx + r, cy + k), (cx + k, cy + r), (cx, cy + r)),
                           ((cx - k, cy + r), (cx - r, cy + k), (cx - r, cy)),
                           ((cx - r, cy - k), (cx - k, cy - r), (cx, cy - r)),
                           ((cx + k, cy - r), (cx + r, cy - k), (cx + r, cy))], True)


def units(subpath):
    start, segments, closed = subpath
    scaled = [tuple((x * 100.0, y * 100.0) for x, y in segment) for segment in segments]
    if closed and scaled[-1][-1] != (start[0] * 100.0, start[1] * 100.0):
        scaled.append(((start[0] * 100.0, start[1] * 100.0),))
    return ((start[0] * 100.0, start[1] * 100.0), scaled, closed)


def machine_sheet():
    """The six shapes of the machine-tested sheet, in millimeters: a rectangle, a disc, a washer, a D, a zigzag, an S."""
    return [[((10, 10), [((50, 10),), ((50, 40),), ((10, 40),)], True)],
            [circle(80, 25, 15)],
            [circle(125, 25, 15), circle(125, 25, 7)],
            [((10, 60), [((30, 60),), ((52, 60), (52, 100), (30, 100)), ((10, 100),)], True)],
            [((65, 100), [((75, 60),), ((85, 100),), ((95, 60),), ((105, 100),)], False)],
            [((115, 100), [((150, 100), (110, 60), (140, 60))], False)]]


def cut_sheet() -> svg.Document:
    doc = svg.Document(120 * svg.mm, 80 * svg.mm)
    doc.rect(0, 0, 120, 80, fill="lavender")
    with doc.layer("Cut", operation="cut"):
        doc.rect(10, 10, 40, 30)
        doc.circle(80, 25, 15)
        doc.path("M10 60 L30 60 C52 60 52 100 30 100 L10 100 Z")
        doc.polyline([(65, 70), (75, 50), (85, 70)], fill="none", stroke="black")
    with doc.layer("Pen", operation="draw"):
        doc.line(60, 75, 110, 75, stroke="black")
    return doc


def fcm(doc: svg.Document, **options) -> bytes:
    data = doc.export("fcm", **options)
    assert isinstance(data, bytes)
    return data


def quiet_export(doc: svg.Document, **options) -> bytes:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExportLossWarning)
        return fcm(doc, **options)


def test_the_writer_reproduces_a_file_the_machine_cut():
    data = encode([([units(subpath) for subpath in piece], 0x6) for piece in machine_sheet()], (15000, 15000))
    assert hashlib.sha256(data).hexdigest() == MACHINE_TESTED


def test_the_header_is_as_brother_software_writes_it():
    data = quiet_export(cut_sheet())
    assert data[:8] == b"#FCM0100" and u32(data, 8) == 400000002
    header = u32(data, 12)
    body = data[16:16 + header]
    assert body[:8] == bytes(8)
    assert body[8:17] == b"\x01 \x00" * 3
    assert body[17:19] == b"\x03\x03"
    thumb_len = u32(body, 19)
    bmp = body[23:23 + thumb_len]
    assert bmp[:2] == b"BM" and u32(bmp, 2) == len(bmp) == 62 + 88 * 12
    assert struct.unpack_from("<IiiHH", bmp, 14) == (40, 88, 88, 1, 1)
    assert struct.unpack_from("<ii", bmp, 38) == (3780, 3780)
    assert bmp[54:62] == b"\x00\x00\x00\xff\xff\xff\xff\xff"
    assert body[23 + thumb_len:] == b"1PLG" + bytes(4)
    cut = 16 + header
    assert [u32(data, cut + 4 * i) for i in range(5)] == [0x10, 0, 12000, 8000, 2000]


def test_the_piece_table_indexes_every_piece():
    data = quiet_export(cut_sheet())
    table = 16 + u32(data, 12) + 20
    count = u32(data, table)
    offsets = [u32(data, table + 4 + 4 * i) for i in range(count)]
    total = u32(data, table + 4 + 4 * count)
    assert count == 5 and offsets[0] == 0 and offsets == sorted(offsets)
    assert u32(data, table + 8 + 4 * count) == count
    ids = struct.unpack_from(f"<{count}H", data, table + 12 + 4 * count)
    assert ids == tuple(range(count))
    base = table + 12 + 4 * count + 2 * count
    assert base + total == len(data)


def test_a_piece_is_centered_on_its_true_bounding_box():
    data = quiet_export(cut_sheet())
    table = 16 + u32(data, 12) + 20
    base = table + 12 + 4 * 5 + 2 * 5
    circle_at = base + u32(data, table + 8)
    assert data[circle_at:circle_at + 8] == bytes(8)
    assert (u32(data, circle_at + 8), u32(data, circle_at + 12)) == (3000, 3000)
    assert u32(data, circle_at + 16) == 1
    assert struct.unpack_from("<6f", data, circle_at + 20) == pytest.approx((1, 0, 0, 1, 8000, 2500))
    assert [u32(data, circle_at + 44 + 4 * i) for i in range(5)] == [0, 0, 0x4, 4, 0]


def test_tools_say_cut_draw_or_either_and_open_or_closed():
    _, paths = parse_fcm(quiet_export(cut_sheet()))
    assert [path.tool for path in paths] == [0x2, 0x2, 0x2, 0x3, 0x5]
    plain = svg.Document(50 * svg.mm, 50 * svg.mm)
    plain.rect(5, 5, 10, 10)
    plain.line(20, 20, 40, 40, stroke="black")
    assert [path.tool for path in parse_fcm(fcm(plain))[1]] == [0x6, 0x7]


def test_closed_paths_end_on_their_start_and_runs_alternate():
    data = quiet_export(cut_sheet())
    _, paths = parse_fcm(data)
    d_shape = paths[2]
    assert d_shape.segments[-1][-1] == d_shape.start
    kinds = [len(segment) for segment in d_shape.segments]
    assert kinds == [1, 3, 1, 1]
    assert data.count(struct.pack("<I", 0x3F000000)) == 3


def test_a_round_trip_keeps_the_cut_and_draw_lines_in_place():
    back = svg.Document.from_string(quiet_export(cut_sheet()), "fcm", unit_mm=1)
    assert (str(back.width), str(back.height)) == ("120mm", "80mm")
    cut, pen = back.layers["Cut"], back.layers["Draw"]
    assert (cut.operation, pen.operation) == ("cut", "draw")
    boxes = [element.bbox for element in cut]
    expected = [(10, 10, 40, 30), (65, 10, 30, 30), (10, 60, 36.5, 40), (65, 50, 20, 20)]
    for box, (x, y, width, height) in zip(boxes, expected, strict=True):
        assert (box.x, box.y, box.width, box.height) == pytest.approx((x, y, width, height), abs=0.02)
    assert pen[0].bbox.width == pytest.approx(50, abs=0.01)


def test_a_read_file_is_in_css_pixels_unless_asked_for_millimeters():
    back = svg.Document.from_string(quiet_export(cut_sheet()), "fcm")
    assert (back.width, back.height) == pytest.approx((120 * 96 / 25.4, 80 * 96 / 25.4), abs=0.01)
    assert back.layers["Cut"][0].bbox.width == pytest.approx(40 * 96 / 25.4, abs=0.05)
    with pytest.raises(ValueError, match="unit_mm must be positive"):
        svg.Document.from_string(quiet_export(cut_sheet()), "fcm", unit_mm=0)


def test_written_again_a_read_file_gives_the_same_paths():
    first = parse_fcm(quiet_export(cut_sheet()))
    second = parse_fcm(fcm(svg.Document.from_string(quiet_export(cut_sheet()), "fcm")))
    assert first[0] == second[0]
    assert [(p.tool, p.segments) for p in first[1]] == [(p.tool, p.segments) for p in second[1]]


def test_art_outside_the_operation_layers_is_left_out_and_reported():
    with pytest.warns(ExportLossWarning, match="1 art element left out"):
        cut_sheet().export("fcm")


def test_the_mat_follows_the_page_or_the_option():
    tall = svg.Document(200 * svg.mm, 400 * svg.mm)
    tall.rect(10, 10, 20, 20)
    data = fcm(tall)
    cut = 16 + u32(data, 12)
    assert u32(data, cut + 4) == 1
    small = svg.Document(100 * svg.mm, 100 * svg.mm)
    small.rect(10, 10, 20, 20)
    assert u32(fcm(small, mat="12x24"), cut + 4) == 1
    with pytest.raises(ValueError, match="larger than the 12x12 in mat"):
        tall.export("fcm", mat="12x12")
    with pytest.raises(ValueError, match="larger than the 12x24 in mat"):
        svg.Document(200 * svg.mm, 700 * svg.mm).export("fcm")
    with pytest.raises(ValueError, match="mat"):
        small.export("fcm", mat="A4")


def test_fcm_files_are_found_by_extension_and_content(tmp_path):
    doc = svg.Document(50 * svg.mm, 50 * svg.mm)
    doc.circle(25, 25, 10)
    path = doc.save(tmp_path / "disc.fcm")
    found = svg.formats.detect(path.read_bytes())
    assert found is not None and found.name == "fcm"
    assert svg.Document.open(path, unit_mm=1).root[0].bbox.width == pytest.approx(20, abs=0.01)


def test_damaged_files_raise():
    data = fcm(svg.Document(50 * svg.mm, 50 * svg.mm))
    with pytest.raises(ValueError, match="not an FCM file"):
        parse_fcm(b"#XYZ" + data[4:])
    doc = svg.Document(50 * svg.mm, 50 * svg.mm)
    doc.circle(25, 25, 10)
    with pytest.raises(ValueError, match="ends early"):
        parse_fcm(fcm(doc)[:-10])
