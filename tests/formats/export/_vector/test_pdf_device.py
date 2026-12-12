"""Ink and profile colours in PDF and EPS: their own values written directly."""

from __future__ import annotations

import re
import zlib

import pytest

import svgwriter as svg

lcms2 = pytest.importorskip("lcms2")

INK = svg.Color([0, 0.6, 0.9, 0], space="cmyk")
BLACK = svg.Color([0, 0, 0, 1], space="cmyk")


def _streams(pdf: bytes) -> bytes:
    found = []
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf, re.S):
        try:
            found.append(zlib.decompress(match.group(1)))
        except zlib.error:
            continue
    return b"\n".join(found)


def _document() -> svg.Document:
    doc = svg.Document(20, 20)
    doc.rect(0, 0, 10, 10, fill=INK, stroke=BLACK)
    gradient = doc.add(svg.LinearGradient(svg.Stop(0, INK), svg.Stop(1, BLACK)))
    doc.rect(0, 10, 20, 10, fill=gradient)
    return doc


def _press() -> bytes:
    return lcms2.Profile.from_space(lcms2.spaces.cmyk).to_bytes()


def test_screen_pdf_writes_ink_as_device_cmyk() -> None:
    pdf = svg.export.export(_document(), "pdf")
    content = _streams(pdf)
    assert b"0 0.6 0.9 0 k" in content and b"0 0 0 1 K" in content
    assert b"/ColorSpace /DeviceCMYK" in pdf and b"/C0 [0 0.6 0.9 0]" in pdf


def test_profile_colour_is_iccbased_on_screen() -> None:
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill=svg.Color([1, 0, 0], profile=lcms2.Profile.srgb()))
    pdf = svg.export.export(doc, "pdf")
    assert b"/ICCBased" in pdf
    assert b"/SWICC0 cs 1 0 0 scn" in _streams(pdf)


def test_press_pdf_keeps_ink_and_black_plate() -> None:
    pdf = svg.export.export(_document(), "pdf", icc=_press())
    content = _streams(pdf)
    assert b"0 0.6 0.9 0 k" in content
    assert b"0 0 0 1 K" in content
    assert b"/C0 [0 0.6 0.9 0]\n/C1 [0 0 0 1]" in pdf


def test_srgb_only_pdf_is_unchanged() -> None:
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill="#e57e22")
    content = _streams(svg.export.export(doc, "pdf"))
    assert b".898 .4941 .1333 rg" in content and b" k\n" not in content


def test_filtered_ink_keeps_its_srgb_view() -> None:
    doc = svg.Document(10, 10)
    blur = doc.add(svg.Filter(svg.FeGaussianBlur(std_deviation=1)))
    doc.rect(0, 0, 10, 10, fill=INK, filter=blur)
    assert b"0 0.6 0.9 0 k" not in _streams(svg.export.export(doc, "pdf"))


def test_eps_sets_ink_with_setcmykcolor() -> None:
    text = svg.export.export(_document(), "eps")
    text = text.decode() if isinstance(text, bytes) else text
    assert "0 0.6 0.9 0 setcmykcolor" in text and "0 0 0 1 setcmykcolor" in text
    assert "/ColorSpace /DeviceCMYK" in text


SPOT_INKS = ("Cyan", "Magenta", "PANTONE 185 C", "Black")


@pytest.fixture(scope="module")
def spot_press() -> bytes:
    import numpy as np
    from lcms2.icc._io.colorant_tags import encode_colorant_table
    from lcms2.icc._pcs import encode_lab_pcs

    profile = lcms2.Profile("Coated CMYK")
    labs = np.array([[50.0, -20.0, 30.0], [60.0, 40.0, 10.0], [45.0, 70.0, 40.0], [5.0, 0.0, 0.0]])
    codes = np.rint(encode_lab_pcs(labs) * 65535.0).astype(int)
    profile.write_tag_raw("clrt", encode_colorant_table(zip(SPOT_INKS, codes.tolist(), strict=True)))
    return profile.to_bytes()


def _spot_document(press: bytes) -> svg.Document:
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill=svg.Color({"PANTONE 185 C": 0.4}, profile=press))
    return doc


@pytest.mark.parametrize("icc", [None, "press"])
def test_spot_ink_is_a_devicen_space(spot_press: bytes, icc: str | None) -> None:
    pdf = svg.export.export(_spot_document(spot_press), "pdf", **({"icc": spot_press} if icc else {}))
    assert b"/DeviceN [/Cyan /Magenta /PANTONE#20185#20C /Black] [/ICCBased" in pdf
    assert b"/SWSPOT0 cs 0 0 0.4 0 scn" in _streams(pdf)


def test_process_only_profile_has_no_spot_space() -> None:
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill=svg.Color([0, 0, 0, 1], profile=lcms2.Profile("Coated CMYK")))
    assert b"/DeviceN" not in svg.export.export(doc, "pdf")


def test_cmyk_image_keeps_its_ink_in_a_press_pdf() -> None:
    import numpy as np

    values = np.zeros((2, 2, 4))
    values[..., 3] = 1.0
    values[0, 0] = [0.0, 0.6, 0.9, 0.0]
    doc = svg.Document(2, 2)
    doc.add(svg.Image(values, space="cmyk"))
    pdf = svg.export.export(doc, "pdf", icc=_press())
    match = re.search(rb"/ColorSpace /DeviceCMYK[^>]*?/Subtype /Image|/Subtype /Image[^>]*?/ColorSpace /DeviceCMYK", pdf)
    assert match is not None
    expected = np.clip(np.rint(values * 255), 0, 255).astype(np.uint8).tobytes()
    assert expected in _streams(pdf)


def test_tikz_defines_ink_colours_in_cmyk() -> None:
    text = svg.export.export(_document(), "tikz")
    text = text.decode() if isinstance(text, bytes) else text
    assert "{cmyk}{0,0.6,0.9,0}" in text and "{cmyk}{0,0,0,1}" in text


def test_cmyk_tiff_holds_exact_plates_for_ink_fills() -> None:
    from svgwriter._internal._codecs._tiff import decode_tiff

    doc = svg.Document(20, 10)
    doc.rect(0, 0, 10, 10, fill=svg.Color([0, 0, 0, 0.4], space="cmyk"))
    doc.rect(10, 0, 10, 10, fill="#e57e22")
    pixels, space, _ = decode_tiff(svg.export.export(doc, "tiff", icc=_press()))
    assert space == "CMYK"
    assert pixels[5, 3].tolist() == [0, 0, 0, 102]
    assert pixels[5, 15, :3].any()


def _ink_image(**profile: bytes) -> tuple[svg.Document, bytes]:
    import numpy as np

    values = np.zeros((2, 2, 4))
    values[..., 3] = 1.0
    values[0, 0] = [0.0, 0.6, 0.9, 0.0]
    doc = svg.Document(2, 2)
    doc.add(svg.Image(values, **({"profile": profile["profile"]} if profile else {"space": "cmyk"})))
    return doc, np.clip(np.rint(values * 255), 0, 255).astype(np.uint8).tobytes()


@pytest.mark.parametrize("icc", [None, "srgb"])
def test_cmyk_image_keeps_its_ink_in_a_screen_pdf(icc: str | None) -> None:
    doc, expected = _ink_image()
    pdf = svg.export.export(doc, "pdf", **({"icc": icc} if icc else {}))
    assert re.search(rb"/Subtype /Image[^>]*?/ColorSpace /DeviceCMYK|/ColorSpace /DeviceCMYK[^>]*?/Subtype /Image", pdf)
    assert expected in _streams(pdf)


def test_profiled_cmyk_image_is_iccbased_in_a_screen_pdf() -> None:
    press = _press()
    doc, expected = _ink_image(profile=press)
    pdf = svg.export.export(doc, "pdf")
    assert re.search(rb"/ColorSpace \[/ICCBased \d+ 0 R\]", pdf) and b"/DeviceCMYK" not in pdf
    assert expected in _streams(pdf)


def test_rgb_image_stays_rgb_in_a_screen_pdf() -> None:
    import numpy as np

    doc = svg.Document(2, 2)
    doc.add(svg.Image(np.full((2, 2, 3), 0.5)))
    assert b"/DeviceCMYK" not in svg.export.export(doc, "pdf")


@pytest.mark.parametrize("profiled", [False, True])
@pytest.mark.parametrize("icc", [None, "press"])
def test_cmyk_image_reopens_as_its_ink(profiled: bool, icc: str | None) -> None:
    import numpy as np

    from svgwriter import formats

    press = _press()
    doc, expected = _ink_image(**({"profile": press} if profiled else {}))
    pdf = svg.export.export(doc, "pdf", **({"icc": press} if icc else {}))
    image = next(e for e in formats.reader("pdf").read(pdf).root.iter() if isinstance(e, svg.Image))
    assert image.pixels.color.space.size == 4
    ink = np.clip(np.rint(image.to_array() * 255), 0, 255).astype(np.uint8)
    assert ink[..., :4].tobytes() == expected
