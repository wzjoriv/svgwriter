from __future__ import annotations

import io
import re

import numpy as np
import pytest
from lcms2 import Profile

import svgwriter as svg
from svgwriter.formats.export._vector._pdf_objects import (
    Name,
    Stream,
    _content,
    _decode,
    _objects,
    _operations,
    _pages,
)

ImageFile = pytest.importorskip("PIL.Image")

BLUE = "#5a6f99"


def poster() -> svg.Document:
    doc = svg.Document("80mm", "40mm")
    doc.rect(0, 0, 20, 20, fill=BLUE, stroke="#cc3300", stroke_width=1)
    doc.text("Print me", x=2, y=32, font_size=6, fill="#226622")
    doc.rect(25, 0, 30, 20, fill=svg.LinearGradient(svg.Stop(0, "white"), svg.Stop(1, "navy")))
    link = doc.add(svg.A(href="https://example.com"))
    link.add(svg.Rect(60, 0, 10, 10, fill="gold"))
    return doc


def streams(data: bytes) -> dict[int, Stream]:
    return {n: v for n, v in _objects(data).items() if isinstance(v, Stream)}


def contents(data: bytes) -> list[bytes]:
    objects = _objects(data)
    forms = [_decode(s) for s in streams(data).values() if s.info.get("Subtype") == "Form"]
    return [_content(objects, page) for page in _pages(objects)] + forms


def operators(data: bytes) -> dict[str, list[list[float]]]:
    found: dict[str, list[list[float]]] = {}
    for content in contents(data):
        for op, operands in _operations(content):
            found.setdefault(op, []).append(operands)
    return found


def images(data: bytes) -> list[Stream]:
    return [s for s in streams(data).values() if s.info.get("Subtype") == "Image"]


def check_xref(data: bytes) -> None:
    tables = [m.start() for m in re.finditer(rb"(?m)^xref\s", data)]
    assert tables
    for start in tables:
        header = re.match(rb"xref\s+(\d+) (\d+)\s", data[start:])
        assert header is not None
        for entry in re.finditer(rb"(\d{10}) \d{5} n", data[start:start + 20 * int(header.group(2)) + 40]):
            offset = int(entry.group(1))
            assert re.match(rb"\d+ 0 obj", data[offset:offset + 20]), offset


def test_solid_colors_become_ink(cmyk_press):
    data = poster().export("pdf", icc=cmyk_press)
    ops = operators(data)
    assert "rg" not in ops and "RG" not in ops
    assert {len(operands) for operands in ops["k"] + ops["K"]} == {4}
    check_xref(data)


def test_ink_reads_back_as_the_same_color(cmyk_press):
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill=BLUE)
    ink = [v for v in operators(doc.export("pdf", icc=cmyk_press))["k"] if any(v)][0]
    back = Profile.from_bytes(cmyk_press).transform(np.array(ink, float), Profile.srgb(), intent="relative", normalized=True)
    assert back.tolist() == pytest.approx(list(svg.colors.as_color(BLUE).rgb), abs=0.03)


def test_pure_black_prints_as_black_ink_only(cmyk_press):
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill="black")
    ink = operators(doc.export("pdf", icc=cmyk_press))["k"]
    assert [0.0, 0.0, 0.0, 1.0] in ink


def test_text_links_boxes_and_intent_are_kept(cmyk_press):
    plain, data = poster().export("pdf"), poster().export("pdf", icc=cmyk_press)
    assert b"/Subtype /Link" in data and b"example.com" in data
    assert re.findall(rb"/MediaBox \[[^\]]*\]", data) == re.findall(rb"/MediaBox \[[^\]]*\]", plain)
    assert b"/S /GTS_PDFX" in data and b"/OutputIntents [" in data
    ops = operators(data)
    assert "Tj" in ops or "TJ" in ops
    texts = [e for e in svg.formats.reader("pdf").read(data).root.iter() if e.tag == "text"]
    assert texts and texts[0].get("fill") != "#000000"


def test_gradients_are_separated(cmyk_press):
    data = poster().export("pdf", icc=cmyk_press)
    assert b"/DeviceRGB" not in data
    patterns = [v for v in _objects(data).values() if isinstance(v, dict) and v.get("PatternType") == 2]
    assert patterns and all(p["Shading"]["ColorSpace"] == "DeviceCMYK" for p in patterns)


@pytest.mark.parametrize("spread", ["reflect", "repeat"])
def test_reflecting_and_repeating_gradients_are_separated(cmyk_press, spread):
    doc = svg.Document(60, 60)
    doc.rect(0, 0, 60, 60, fill=svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue"), x2=0.3,
                                                   spread_method=spread))
    doc.circle(30, 30, 20, fill=svg.RadialGradient(svg.Stop(0, "gold"), svg.Stop(1, "teal"), r=0.2,
                                                   spread_method=spread))
    data = doc.export("pdf", icc=cmyk_press)
    assert b"/DeviceRGB" not in data and b"/ICCBased" not in data
    assert b"/FunctionType 4" not in data
    patterns = [v for v in _objects(data).values() if isinstance(v, dict) and v.get("PatternType") == 2]
    assert len(patterns) == 2 and all(p["Shading"]["ColorSpace"] == "DeviceCMYK" for p in patterns)
    check_xref(data)


def test_screen_pdf_unrolls_reflecting_gradients_into_shadings_that_read_back():
    doc = svg.Document(60, 60)
    doc.rect(0, 0, 60, 60, fill=svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue"), x2=0.3,
                                                   spread_method="reflect"))
    data = doc.export("pdf")
    assert b"/FunctionType 4" not in data and b"/ShadingType 2" in data
    back = svg.formats.reader("pdf").read(data)
    assert isinstance(back, svg.Document)
    assert any(element.tag == "linearGradient" for element in back.root.iter())
    original, again = (page.rasterize(pixels=(60, 60), background="white")[..., :3] for page in (doc, back))
    assert np.abs(original - again).mean() < 0.01


def test_images_become_four_channel_cmyk(cmyk_press):
    doc = svg.Document(40, 20)
    rng = np.random.default_rng(1)
    doc.add(svg.Image(rng.random((4, 5, 3)), 0, 0, 20, 20))
    doc.add(svg.Image(rng.random((4, 5, 4)), 20, 0, 20, 20))
    found = images(doc.export("pdf", icc=cmyk_press))
    color = [s for s in found if s.info["ColorSpace"] != "DeviceGray"]
    assert len(color) == 2 and all(s.info["ColorSpace"] == "DeviceCMYK" for s in color)
    assert all(len(_decode(s)) == 4 * 5 * 4 for s in color)
    assert sum("SMask" in s.info for s in color) == 1


def test_masks_hold_no_ink(cmyk_press):
    doc = svg.Document(100, 100)
    mask = svg.Mask()
    mask.add(svg.Rect(0, 0, 50, 100, fill="white"))
    doc.rect(0, 0, 100, 100, fill="red", mask=mask)
    data = doc.export("pdf", icc=cmyk_press)
    objects = _objects(data)
    groups = [v["SMask"]["G"].number for v in objects.values() if isinstance(v, dict) and isinstance(v.get("SMask"), dict)]
    assert groups and all(b" k" not in _decode(objects[n]) for n in groups)


def test_intent_is_used_for_the_conversion(cmyk_press):
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill="#00ff00")
    press = Profile.from_bytes(cmyk_press)
    for intent, name, bpc in [(None, "relative", True), ("absolute_colorimetric", "absolute", False),
                              ("perceptual", "perceptual", True)]:
        (ink,) = operators(doc.export("pdf", icc=cmyk_press, intent=intent))["k"]
        expected = Profile.srgb().transform(np.array([0.0, 1.0, 0.0]), press, intent=name, bpc=bpc) / 100
        assert ink == pytest.approx(expected.tolist(), abs=1e-3)
    with pytest.raises(ValueError, match="unknown rendering intent"):
        doc.export("pdf", icc=cmyk_press, intent="vivid")


def test_srgb_keeps_rgb_pages(cmyk_press):
    ops = operators(poster().export("pdf", icc="srgb"))
    assert "rg" in ops and "k" not in ops


def test_multipage_files_are_separated(cmyk_press):
    data = svg.Document.export_all([poster(), poster()], "pdf", icc=cmyk_press)
    assert data.count(b"/Type /Page\n") == 2 and "rg" not in operators(data)
    check_xref(data)


def cmyk_jpeg(profile: bytes | None = None) -> bytes:
    ink = np.zeros((8, 8, 4), np.uint8)
    ink[..., 0], ink[..., 3] = 200, 30
    out = io.BytesIO()
    ImageFile.fromarray(ink, "CMYK").save(out, "jpeg", quality=95, **({"icc_profile": profile} if profile else {}))
    return out.getvalue()


def opened(tmp_path, data: bytes, name: str = "photo.jpg") -> svg.Image:
    path = tmp_path / name
    path.write_bytes(data)
    return svg.Image.open(path)


def test_cmyk_jpeg_keeps_its_ink(tmp_path, cmyk_press):
    jpeg = cmyk_jpeg()
    doc = svg.Document(20, 20)
    doc.add(opened(tmp_path, jpeg))
    (image,) = images(doc.export("pdf", icc=cmyk_press))
    assert image.raw == jpeg and image.info["Filter"] == "DCTDecode" and image.info["ColorSpace"] == "DeviceCMYK"
    assert image.info["Decode"] == [1, 0, 1, 0, 1, 0, 1, 0]
    stored = 255 - np.asarray(ImageFile.open(io.BytesIO(image.raw)))
    assert np.abs(255 - stored.astype(int) - [200, 0, 0, 30]).max() <= 2


def test_cmyk_jpeg_from_another_press_keeps_its_profile(tmp_path, cmyk_press):
    other = Profile.from_bytes(cmyk_press)
    other.description = "Another press"
    jpeg = cmyk_jpeg(other.to_bytes())
    doc = svg.Document(20, 20)
    doc.add(opened(tmp_path, jpeg))
    (image,) = images(doc.export("pdf", icc=cmyk_press))
    space = image.info["ColorSpace"]
    assert image.raw == jpeg and isinstance(space, list) and space[0] == Name("ICCBased")


def test_edited_jpeg_is_separated_again(tmp_path, cmyk_press):
    picture = opened(tmp_path, cmyk_jpeg())
    picture.color = picture.color.darken(1.0)
    doc = svg.Document(20, 20)
    doc.add(picture)
    (image,) = images(doc.export("pdf", icc=cmyk_press))
    assert image.info["Filter"] == "FlateDecode" and image.info["ColorSpace"] == "DeviceCMYK"


def test_rgb_jpeg_is_separated_from_its_own_profile(tmp_path, cmyk_press):
    p3 = Profile.get("Display P3")
    out = io.BytesIO()
    ImageFile.new("RGB", (8, 8), (0, 200, 0)).save(out, "jpeg", quality=100, icc_profile=p3.to_bytes())
    doc = svg.Document(20, 20)
    doc.add(opened(tmp_path, out.getvalue()))
    (image,) = images(doc.export("pdf", icc=cmyk_press))
    device = np.asarray(ImageFile.open(io.BytesIO(out.getvalue())))[:1, :1]
    expected = p3.transform(np.ascontiguousarray(device), Profile.from_bytes(cmyk_press), intent="relative", bpc=True)
    assert np.frombuffer(_decode(image), np.uint8)[:4].tolist() == pytest.approx(expected.ravel().tolist(), abs=2)
