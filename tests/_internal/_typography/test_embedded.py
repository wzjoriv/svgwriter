from __future__ import annotations

import base64
import warnings
from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._typography._embedded import document_faces, document_fonts, face_rules

pytest.importorskip("fontTools.ttLib")

FAMILY = "Embedded Block"
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">'
       '<style>@font-face {{ font-family: "{family}"; src: url({src}) format("opentype"); }}</style>'
       '<text x="0" y="90" font-family="{family}" font-size="100" fill="#ff0000">A</text></svg>')


def _block_font(file_format: str = "otf") -> bytes:
    builder = svg.FontBuilder(family=FAMILY)
    builder.glyph("A", svg.rect(0, -900, 1000, 1000), advance=1000)
    return builder.to_bytes(file_format)


def _data_url(file_format: str = "otf") -> str:
    return f"data:font/{file_format};base64," + base64.b64encode(_block_font(file_format)).decode("ascii")


def _red(path: Path) -> float:
    pixels = svg.Document.open(path).rasterize()
    return float(np.mean((pixels[..., 0] > 0.9) & (pixels[..., 1] < 0.1) & (pixels[..., 3] > 0.9)))


def test_face_rules_read_family_sources_and_descriptors() -> None:
    css = '@font-face { font-family: "A B"; src: local(x), url("a.otf"), url(data:font/otf;base64,AAAA); font-style: italic }'
    assert face_rules(css) == [("A B", ["a.otf", "data:font/otf;base64,AAAA"], None, "italic")]


def test_data_url_face_draws_its_glyphs(tmp_path: Path) -> None:
    path = tmp_path / "data.svg"
    path.write_text(SVG.format(family=FAMILY, src=_data_url()), encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _red(path) > 0.85


@pytest.mark.parametrize("file_format", ["woff", "woff2"])
def test_web_font_faces_draw_their_glyphs(tmp_path: Path, file_format: str) -> None:
    if file_format == "woff2":
        pytest.importorskip("brotli")
    path = tmp_path / f"{file_format}.svg"
    path.write_text(SVG.format(family=FAMILY, src=_data_url(file_format)), encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _red(path) > 0.85


def test_woff2_without_brotli_says_how_to_add_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from svgwriter._internal._typography import _embedded

    woff2 = pytest.importorskip("fontTools.ttLib.woff2")
    pytest.importorskip("brotli")
    source = _data_url("woff2")
    monkeypatch.setattr(woff2, "haveBrotli", False)
    _embedded._load.cache_clear()
    path = tmp_path / "woff2.svg"
    path.write_text(SVG.format(family=FAMILY, src=source), encoding="utf-8")
    with pytest.warns(UserWarning, match=r"pysvgwriter\[fonts\]"):
        assert _red(path) < 0.85
    _embedded._load.cache_clear()


def test_relative_file_face_resolves_against_the_document(tmp_path: Path) -> None:
    (tmp_path / "fonts").mkdir()
    (tmp_path / "fonts" / "block.otf").write_bytes(_block_font())
    path = tmp_path / "file.svg"
    path.write_text(SVG.format(family=FAMILY, src='"fonts/block.otf"'), encoding="utf-8")
    assert _red(path) > 0.85
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        svg.Document.open(path).save(tmp_path / "file.pdf")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert _red(tmp_path / "file.pdf") > 0.85


def test_missing_source_falls_back_with_a_warning(tmp_path: Path) -> None:
    path = tmp_path / "missing.svg"
    path.write_text(SVG.format(family=FAMILY, src="nowhere.otf"), encoding="utf-8")
    with pytest.warns(UserWarning, match="not found"):
        assert _red(path) < 0.5


def test_faces_are_scoped_to_the_document(tmp_path: Path) -> None:
    path = tmp_path / "scoped.svg"
    path.write_text(SVG.format(family=FAMILY, src=_data_url()), encoding="utf-8")
    document = svg.Document.open(path)
    with document_fonts(document.root):
        assert list(document_faces().families) == [FAMILY.lower()]
    assert document_faces().families == {}
    plain = svg.Document(100, 100)
    plain.text("A", x=0, y=90, font_family=FAMILY, font_size=100, fill="#ff0000")
    with pytest.warns(UserWarning, match="not found"):
        pixels = plain.rasterize()
    assert float(np.mean(pixels[..., 3] > 0.9)) < 0.5


def test_texts_of_a_drawn_document_reuse_its_faces(monkeypatch: pytest.MonkeyPatch) -> None:
    from svgwriter._internal._typography import _embedded

    calls = []
    read = _embedded._faces
    monkeypatch.setattr(_embedded, "_faces", lambda root: calls.append(root) or read(root))
    doc = svg.Document(200, 200)
    for row in range(20):
        doc.text(f"line {row}", x=0, y=10 * row)
    doc.rasterize()
    assert 1 <= len([root for root in calls if root is doc.root]) <= 2


def test_laying_out_a_document_reads_its_faces_once(monkeypatch: pytest.MonkeyPatch) -> None:
    from svgwriter._internal._typography import _embedded

    doc = svg.Document(200, 400)
    doc.add(svg.VStack(*(svg.VStack(svg.text(f"line {row}"), svg.text("more")) for row in range(10))))
    calls = []
    read = _embedded._faces
    monkeypatch.setattr(_embedded, "_faces", lambda root: calls.append(root) or read(root))
    svg.ops.settle(doc.root)
    assert len([root for root in calls if root is doc.root]) == 1


def test_faces_are_read_again_only_after_the_tree_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    from svgwriter._internal._typography import _embedded

    doc = svg.Document(200, 200)
    stack = doc.add(svg.VStack(svg.text("one"), svg.text("two")))
    calls = []
    read = _embedded._read_faces
    monkeypatch.setattr(_embedded, "_read_faces", lambda root: calls.append(root) or read(root))
    for _ in range(5):
        stack.bbox  # noqa: B018
    assert len(calls) == 1
    doc.add_style(f'@font-face {{ font-family: "{FAMILY}"; src: url({_data_url()}) }}')
    stack.bbox  # noqa: B018
    assert len(calls) == 2
    with document_fonts(doc.root):
        assert FAMILY.lower() in document_faces().families
