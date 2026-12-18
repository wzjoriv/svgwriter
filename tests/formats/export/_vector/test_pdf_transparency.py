from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter import formats


def read(data: bytes) -> svg.Document:
    return formats.reader("pdf").read(data)


def pdf_with(content: bytes, resources: bytes, extra: list[bytes]) -> bytes:
    """A one-page PDF whose page uses *resources*; *extra* objects are numbered from 4."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 100 100] >>",
               b"<< /Type /Page /Parent 2 0 R /Contents %d 0 R /Resources << %s >> >>" % (4 + len(extra), resources),
               *extra,
               b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream"]
    body = b"".join(b"%d 0 obj\n" % (n + 1) + obj + b"\nendobj\n" for n, obj in enumerate(objects))
    return b"%PDF-1.4\n" + body + b"trailer << /Root 1 0 R >>\n%%EOF\n"


def form(content: bytes) -> bytes:
    return (b"<< /Type /XObject /Subtype /Form /BBox [0 0 100 100] /Group << /S /Transparency >> /Length %d >>\n"
            b"stream\n" % len(content) + content + b"\nendstream")


def masked_group(doc: svg.Document) -> tuple[svg.Element, svg.Element]:
    group = next(e for e in doc.root.iter() if e.tag == "g" and e.get("mask") is not None)
    return group, group.get("mask").element


def test_luminosity_mask_comes_back_as_mask() -> None:
    data = pdf_with(b"/M gs 1 0 0 rg 0 0 100 100 re f",
                    b"/ExtGState << /M << /SMask << /S /Luminosity /G 4 0 R >> >> >>",
                    [form(b"1 g 0 0 50 100 re f")])
    group, mask = masked_group(read(data))
    assert group[0].get("fill") == "#ff0000"
    assert [e.get("fill") for e in mask] == ["#ffffff"]
    assert mask[0].bbox == pytest.approx((0, 0, 50 / 0.75, 100 / 0.75), abs=0.01)


def test_alpha_mask_content_is_painted_white() -> None:
    data = pdf_with(b"/M gs 1 0 0 rg 0 0 100 100 re f",
                    b"/ExtGState << /M << /SMask << /S /Alpha /G 4 0 R >> >> >>",
                    [form(b"0 0 1 rg 0 0 50 100 re f")])
    _, mask = masked_group(read(data))
    assert [e.get("fill") for e in mask] == ["#ffffff"]


def test_inverting_transfer_function_adds_a_white_backdrop() -> None:
    inverse = b"<< /FunctionType 4 /Domain [0 1] /Range [0 1] /Length 12 >>\nstream\n{1 exch sub}\nendstream"
    data = pdf_with(b"/M gs 1 0 0 rg 0 0 100 100 re f",
                    b"/ExtGState << /M << /SMask << /S /Alpha /G 4 0 R /TR 5 0 R >> >> >>",
                    [form(b"0 0 50 100 re f"), inverse])
    _, mask = masked_group(read(data))
    assert [(e.tag, e.get("fill")) for e in mask] == [("rect", "white"), ("path", "#000000")]


def test_soft_mask_none_ends_the_mask() -> None:
    data = pdf_with(b"/M gs 1 0 0 rg 0 0 10 10 re f /N gs 0 0 1 rg 20 20 10 10 re f",
                    b"/ExtGState << /M << /SMask << /S /Luminosity /G 4 0 R >> >> /N << /SMask /None >> >>",
                    [form(b"1 g 0 0 50 100 re f")])
    doc = read(data)
    assert [e.tag for e in doc] == ["g", "path"]
    assert doc[1].get("fill") == "#0000ff"


def test_masked_drawing_round_trips() -> None:
    doc = svg.Document(100, 60)
    fade = svg.LinearGradient(svg.Stop(0, "white"), svg.Stop(1, "black"))
    doc.rect(10, 10, 80, 40, fill="orange", mask=svg.Mask(svg.Rect(10, 10, 80, 40, fill=fade)))
    back = read(doc.export("pdf"))
    assert any(e.tag == "mask" for e in back.root.iter())
    assert svg.Document.from_string(back.to_string()) is not None


def test_translucent_gradient_stops_come_back() -> None:
    doc = svg.Document(100, 60)
    fade = svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue", stop_opacity=0.5))
    doc.rect(10, 10, 80, 40, fill=fade)
    gradient = next(e for e in read(doc.export("pdf")).root.iter() if e.tag == "linearGradient")
    assert [stop.get("stop-opacity") for stop in gradient] == [None, pytest.approx(0.5, abs=0.01)]
    assert [stop.get("stop-color") for stop in gradient] == ["#ff0000", "#0000ff"]
