"""PDF color spaces on import: spot inks keep their names and amounts."""

from __future__ import annotations

import zlib

import pytest

import svgwriter as svg
from svgwriter import formats

SPOT_INKS = ("Cyan", "Magenta", "PANTONE 185 C", "Black")


def _pdf(content: bytes, spaces: bytes, extra: list[bytes]) -> bytes:
    """A one-page PDF with *spaces* as its ``/ColorSpace`` resources and *extra* objects from number 5 on."""
    packed = zlib.compress(content)
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 100 50] >>",
               b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R /Resources << /ColorSpace << " + spaces + b" >> >> >>",
               b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(packed) + packed + b"\nendstream", *extra]
    body = b"".join(b"%d 0 obj\n" % (n + 1) + obj + b"\nendobj\n" for n, obj in enumerate(objects))
    return b"%PDF-1.4\n" + body + b"trailer << /Root 1 0 R >>\n%%EOF\n"


def _fills(pdf: bytes) -> list[object]:
    return [element.get("fill") for element in formats.reader("pdf").read(pdf)]


def test_separation_reads_through_its_tint_transform() -> None:
    tint = b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 1 1 0] /N 1 >>"
    pdf = _pdf(b"/Spot cs 0.5 scn 0 0 10 10 re f", b"/Spot [/Separation /Red /DeviceCMYK 5 0 R]", [tint])
    assert _fills(pdf)[0] == svg.Color([0, 0.5, 0.5, 0], space="cmyk")


def test_devicen_reads_through_a_calculator_into_rgb() -> None:
    code = b"{ 0 }"
    tint = b"<< /FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1] /Length %d >>\nstream\n" % len(code)
    pdf = _pdf(b"/Inks cs 0.2 0.9 scn 0 0 10 10 re f",
               b"/Inks [/DeviceN [/Orange /Green] /DeviceRGB 5 0 R]", [tint + code + b"\nendstream"])
    assert str(_fills(pdf)[0]) == svg.Color(0.2, 0.9, 0.0).hex


def test_separation_starts_at_full_tint_and_strokes_too() -> None:
    tint = b"<< /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>"
    pdf = _pdf(b"/Spot CS 2 w 0 0 m 10 10 l S", b"/Spot [/Separation /Varnish /DeviceGray 5 0 R]", [tint])
    back = formats.reader("pdf").read(pdf)
    assert str(back[0].get("stroke")) == "#000000"


def test_device_operators_leave_the_spot_space() -> None:
    tint = b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 1 1 0] /N 1 >>"
    pdf = _pdf(b"/Spot cs 1 scn 0 0 10 10 re f 0 0 1 rg 1 sc 20 0 10 10 re f",
               b"/Spot [/Separation /Red /DeviceCMYK 5 0 R]", [tint])
    assert _fills(pdf) == [svg.Color([0, 1, 1, 0], space="cmyk"), "#ffffff"]


@pytest.fixture(scope="module")
def spot_press() -> bytes:
    lcms2 = pytest.importorskip("lcms2")
    import numpy as np
    from lcms2.icc._io.colorant_tags import encode_colorant_table
    from lcms2.icc._pcs import encode_lab_pcs

    profile = lcms2.Profile("Coated CMYK")
    labs = np.array([[50.0, -20.0, 30.0], [60.0, 40.0, 10.0], [45.0, 70.0, 40.0], [5.0, 0.0, 0.0]])
    codes = np.rint(encode_lab_pcs(labs) * 65535.0).astype(int)
    profile.write_tag_raw("clrt", encode_colorant_table(zip(SPOT_INKS, codes.tolist(), strict=True)))
    return profile.to_bytes()


@pytest.mark.parametrize("press", [False, True])
def test_spot_ink_round_trips_exactly(spot_press: bytes, press: bool) -> None:
    ink = svg.Color({"PANTONE 185 C": 0.4}, profile=spot_press)
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill=ink, stroke=ink)
    stop = svg.Color({"PANTONE 185 C": 1.0}, profile=spot_press)
    gradient = doc.add(svg.LinearGradient(svg.Stop(0, ink), svg.Stop(1, stop)))
    doc.rect(0, 0, 10, 5, fill=gradient)
    pdf = doc.export("pdf", **({"icc": spot_press} if press else {}))
    back = formats.reader("pdf").read(pdf)
    assert back[0].get("fill") == ink and back[0].get("stroke") == ink
    stops = [child.get("stop-color") for child in back.root.iter() if child.tag == "stop"]
    assert stops[0] == ink and stops[-1] == stop
