from __future__ import annotations

import numpy as np
import pytest

import vecscript as vs

BLUE = (0.0, 0.0, 1.0)


def write_png(path, color=BLUE) -> None:
    path.write_bytes(vs.Image(np.tile(color, (4, 4, 1))).encode("png"))


def page(href: str, **group) -> str:
    doc = vs.Document(8, 8)
    doc.group(**group).add(vs.Image(href, 0, 0, 8, 8))
    return doc.to_string()


def test_relative_link_resolves_against_the_file(tmp_path) -> None:
    (tmp_path / "img").mkdir()
    write_png(tmp_path / "img" / "a.png")
    (tmp_path / "doc.svg").write_text(page("img/a.png"), encoding="utf-8")
    pixels = vs.Document.open(tmp_path / "doc.svg").rasterize()
    assert np.allclose(pixels[4, 4], (*BLUE, 1), atol=0.02)


def test_xml_base_on_ancestor(tmp_path) -> None:
    (tmp_path / "assets").mkdir()
    write_png(tmp_path / "assets" / "b.png")
    (tmp_path / "doc.svg").write_text(page("b.png", xml_base="assets/"), encoding="utf-8")
    assert vs.Document.open(tmp_path / "doc.svg").rasterize()[4, 4, 3] == pytest.approx(1)


def test_linked_svg_renders(tmp_path) -> None:
    inner = vs.Document(4, 4)
    inner.rect(0, 0, 4, 4, fill="lime")
    inner.save(tmp_path / "inner.svg")
    (tmp_path / "doc.svg").write_text(page("inner.svg"), encoding="utf-8")
    assert np.allclose(vs.Document.open(tmp_path / "doc.svg").rasterize()[4, 4], (0, 1, 0, 1), atol=0.02)


def test_missing_and_remote_links_are_skipped_and_document_unchanged(tmp_path) -> None:
    (tmp_path / "doc.svg").write_text(page("missing.png"), encoding="utf-8")
    doc = vs.Document.open(tmp_path / "doc.svg")
    assert doc.rasterize()[..., 3].max() == 0
    remote = vs.Document.from_string(page("https://example.org/x.png"))
    assert remote.rasterize()[..., 3].max() == 0 and not remote.root.find(vs.Image).has_pixels


def test_links_relative_to_cwd_for_documents_built_in_code(tmp_path, monkeypatch) -> None:
    write_png(tmp_path / "c.png")
    monkeypatch.chdir(tmp_path)
    doc = vs.Document(8, 8)
    doc.add(vs.Image("c.png", 0, 0, 8, 8))
    assert doc.rasterize()[4, 4, 3] == pytest.approx(1) and not doc[0].has_pixels


def test_percentage_image_size_fills_the_viewport(tmp_path) -> None:
    write_png(tmp_path / "a.png")
    doc = vs.Document(8, 8)
    doc.add(vs.Image("a.png", width="100%", height="100%"))
    doc.save(tmp_path / "doc.svg")
    pixels = vs.Document.open(tmp_path / "doc.svg").rasterize()
    assert np.allclose(pixels[[0, 7], [0, 7]], (*BLUE, 1), atol=0.02)


def test_unsized_linked_svg_takes_the_image_viewport(tmp_path) -> None:
    (tmp_path / "inner.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg">'
                                        '<rect width="100%" height="100%" fill="lime"/></svg>', encoding="utf-8")
    (tmp_path / "doc.svg").write_text(page("inner.svg"), encoding="utf-8")
    pixels = vs.Document.open(tmp_path / "doc.svg").rasterize()
    assert np.allclose(pixels[[0, 7], [0, 7]], (0, 1, 0, 1), atol=0.02)


@pytest.mark.parametrize("compress", [False, True])
def test_svg_data_uri_renders(compress: bool) -> None:
    import base64
    import gzip

    inner = b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="100%" height="100%" fill="lime"/></svg>'
    payload = base64.b64encode(gzip.compress(inner) if compress else inner).decode()
    doc = vs.Document.from_string(page(f"data:image/svg+xml;base64,{payload}"))
    assert np.allclose(doc.rasterize()[4, 4], (0, 1, 0, 1), atol=0.02)


@pytest.mark.parametrize("ratio, painted, empty", [("xMinYMin meet", (2, 2), (7, 2)), ("xMaxYMax meet", (7, 2), (2, 2)),
                                                   ("none", (2, 2), None)])
def test_linked_svg_takes_the_image_aspect_ratio(tmp_path, ratio: str, painted, empty) -> None:
    (tmp_path / "inner.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4">'
                                        '<rect width="4" height="4" fill="lime"/></svg>', encoding="utf-8")
    doc = vs.Document(10, 4)
    doc.add(vs.Image("inner.svg", 0, 0, 10, 4, preserve_aspect_ratio=ratio))
    doc.save(tmp_path / "doc.svg")
    pixels = vs.Document.open(tmp_path / "doc.svg").rasterize()
    assert np.allclose(pixels[painted[::-1]], (0, 1, 0, 1), atol=0.02)
    if empty is not None:
        assert pixels[empty[::-1]][3] == pytest.approx(0)


def test_an_image_linking_back_to_its_document_is_not_drawn(tmp_path) -> None:
    doc = vs.Document(8, 8)
    doc.rect(0, 0, 8, 8, fill="lime")
    doc.add(vs.Image("doc.svg", 0, 0, 8, 8, opacity=0.5))
    doc.save(tmp_path / "doc.svg")
    assert np.allclose(vs.Document.open(tmp_path / "doc.svg").rasterize()[4, 4], (0, 1, 0, 1), atol=0.02)


def test_linked_svg_without_view_box_is_clipped_not_scaled(tmp_path) -> None:
    (tmp_path / "inner.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20">'
                                        '<rect x="4" width="16" height="20" fill="lime"/></svg>', encoding="utf-8")
    (tmp_path / "doc.svg").write_text(page("inner.svg"), encoding="utf-8")
    pixels = vs.Document.open(tmp_path / "doc.svg").rasterize()
    assert pixels[4, 2, 3] == pytest.approx(0) and np.allclose(pixels[4, 6], (0, 1, 0, 1), atol=0.02)
