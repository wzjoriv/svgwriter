from __future__ import annotations

from typing import Any

import pytest

import svgwriter as svg
from svgwriter import formats


def exported(doc: svg.Document, fmt: str) -> Any:
    return doc.export(fmt)


def opened(fmt: str, data: Any) -> Any:
    return formats.reader(fmt).read(data)

def read(data: Any) -> Any:
    return opened("pdf", data)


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


def masked_group(doc: Any) -> tuple[Any, Any]:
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
    back = read(exported(doc, "pdf"))
    assert any(e.tag == "mask" for e in back.root.iter())
    assert svg.Document.from_string(back.to_string()) is not None


def test_translucent_gradient_stops_come_back() -> None:
    doc = svg.Document(100, 60)
    fade = svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue", stop_opacity=0.5))
    doc.rect(10, 10, 80, 40, fill=fade)
    gradient = next(e for e in read(exported(doc, "pdf")).root.iter() if e.tag == "linearGradient")
    assert [stop.get("stop-opacity") for stop in gradient] == [None, pytest.approx(0.5, abs=0.01)]
    assert [stop.get("stop-color") for stop in gradient] == ["#ff0000", "#0000ff"]


def texts(doc: Any) -> list[Any]:
    return [e for e in doc.root.iter() if e.tag == "text"]


def test_embedded_fonts_give_family_and_weight() -> None:
    import skia

    family = skia.Typeface("serif").getFamilyName()
    doc = svg.Document(200, 40)
    doc.text("Plain", x=10, y=20, font_family=family, font_size=12)
    doc.text("Heavy", x=10, y=35, font_family=family, font_size=12, font_weight="bold")
    plain, heavy = texts(read(exported(doc, "pdf")))
    assert plain.get("font-family") == heavy.get("font-family") == family
    assert plain.get("font-weight") is None and heavy.get("font-weight") == "bold"


def test_base_names_map_to_installed_families(monkeypatch) -> None:
    from svgwriter.formats.export._vector import _pdf_content

    monkeypatch.setattr(_pdf_content, "_installed_families", lambda: {"dejavuserif": "DejaVu Serif"})
    assert _pdf_content._family("DejaVuSerif") == "DejaVu Serif"
    assert _pdf_content._family("NoSuchFamilyAnywhere") == "NoSuchFamilyAnywhere"


def test_runs_on_one_baseline_become_one_text_with_spans() -> None:
    doc = svg.Document(300, 40)
    line = doc.text("Hello ", x=10, y=25, font_size=16)
    line.span("Bold", font_weight="bold", fill="red")
    line.append(" again")
    (text,) = texts(read(exported(doc, "pdf")))
    assert text.text_content == "Hello Bold again"
    (span,) = [e for e in text.iter() if e.tag == "tspan"]
    assert span.text_content == "Bold" and span.get("font-weight") == "bold" and span.get("fill") == "#ff0000"
    assert span.get("x") is None


def test_separate_lines_stay_separate_texts() -> None:
    doc = svg.Document(200, 60)
    doc.text("First", x=10, y=20, font_size=12)
    doc.text("Second", x=10, y=45, font_size=12)
    doc.text("Far", x=150, y=45, font_size=12)
    first, second = texts(read(exported(doc, "pdf")))
    assert (first.text_content, second.text_content) == ("First", "Second Far")
    (far,) = [e for e in second.iter() if e.tag == "tspan"]
    assert far.get("x") == pytest.approx(140, abs=0.5)
