from __future__ import annotations

import gzip

import numpy as np
import pytest

import vecscript as vs


def drawing() -> vs.Document:
    doc = vs.Document(40, 20)
    doc.rect(0, 0, 40, 20, fill="red", id="bg")
    doc.link(href="https://example.org").add(vs.Circle(10, 10, 5, fill="blue"))
    return doc


class TestRegistry:
    def test_builtin_formats_and_lookup(self) -> None:
        names = set(vs.formats.writers())
        assert {"svg", "svgz", "png", "jpeg", "webp", "pdf", "tikz", "eps"} <= names
        assert vs.formats.writer("x/y/figure.JPG").name == "jpeg"
        assert vs.formats.writer(".tex").name == "tikz" and vs.formats.writer("PNG").name == "png"
        assert vs.formats.get("png").description
        assert vs.formats.writer("a.svgz").name == "svgz" and vs.formats.reader("a.svgz").name == "svg"
        assert vs.formats.reader("md").name == "markdown" and vs.formats.writer("jpg").name == "jpeg"

    def test_unknown_format(self) -> None:
        with pytest.raises(ValueError, match="no format can write 'figure.xyz'"):
            vs.formats.writer("figure.xyz")
        with pytest.raises(KeyError, match="did you mean .*'png'"):
            vs.formats.writer("pnf")
        with pytest.raises(vs.errors.UnknownNameError, match="no format can read"):
            vs.formats.reader("x.emf")

    def test_register_custom_and_duplicates(self) -> None:
        class Count(vs.formats.Format, name="count-test", extensions=(".cnt",), binary=False):
            """Number of top-level elements."""

            def write(self, document, **options):
                return str(len(document))

        assert drawing().export("count-test") == "2" and vs.formats.writer("a.cnt").description.startswith("Number")
        assert vs.formats.writer("a.cnt").writable and not vs.formats.get("count-test").readable
        with pytest.raises(ValueError, match="already registered"):
            type("Again", (vs.formats.Format,), {}, name="count-test")
        with pytest.raises(NotImplementedError, match="cannot be read"):
            vs.formats.get("count-test").read(b"")
        vs.registry.format.unregister("count-test")
        assert "count-test" not in vs.formats.list()
        with pytest.raises(KeyError, match="unknown format 'count-test'"):
            vs.registry.format.unregister("count-test")
        with pytest.raises(KeyError, match="built in"):
            vs.registry.format.unregister("png")

    def test_save_and_open_round_trip(self, tmp_path) -> None:
        doc = drawing()
        for name in ("a.svg", "a.svgz", "a.png", "a.jpg", "a.webp", "a.pdf", "a.tex", "a.eps"):
            doc.save(tmp_path / name)
            assert (tmp_path / name).stat().st_size > 0
        assert gzip.decompress((tmp_path / "a.svgz").read_bytes()).startswith(b"<?xml")
        again = vs.Document.open(tmp_path / "a.svgz")
        assert again["bg"].tag == "rect" and 'href="https://example.org"' in again.to_string()
        image = vs.Document.open(tmp_path / "a.png")
        assert isinstance(image[0], vs.Image) and image[0].shape == (20, 40)
        assert np.allclose(image.rasterize()[2, 30], (1, 0, 0, 1), atol=0.02)

    def test_explicit_format_overrides_extension(self, tmp_path) -> None:
        drawing().save(tmp_path / "picture.bin", format="png")
        assert (tmp_path / "picture.bin").read_bytes()[:4] == bytes.fromhex("89504e47")

    def test_streams_still_write_svg(self) -> None:
        import io

        buffer = io.StringIO()
        drawing().save(buffer)
        assert buffer.getvalue().startswith("<?xml")


class TestFormats:
    def test_raster_options(self) -> None:
        doc = drawing()
        png = doc.export("png", scale=2)
        assert int.from_bytes(png[16:20], "big") == 80
        assert doc.export("jpeg", quality=50)[:2] == bytes.fromhex("ffd8")

    def test_pdf_is_vector_with_metadata(self) -> None:
        data = drawing().export("pdf", title="Figure 1")
        assert data.startswith(b"%PDF") and b"Figure 1" in data

    def test_tikz_standalone_and_colors(self) -> None:
        text = drawing().export("tikz", standalone=True)
        assert text.startswith(r"\documentclass[tikz]{standalone}")
        assert r"\definecolor{svgc0}{RGB}{255,0,0}" in text and "-- cycle" in text and ".. controls" in text

    def test_tikz_color_lines_add_no_spaces_when_input(self) -> None:
        lines = drawing().export("tikz").splitlines()
        colors = [line for line in lines if line.startswith(r"\definecolor")]
        assert colors and all(line.endswith("%") for line in colors)

    def test_eps_header_and_flip(self) -> None:
        text = drawing().export("eps").decode()
        assert text.startswith("%!PS-Adobe-3.0 EPSF-3.0") and "%%BoundingBox: 0 0 30 15" in text
        assert "0 20 moveto" in text and text.rstrip().endswith("%%EOF")

    def test_formats_without_images_warn_about_them(self) -> None:
        doc = drawing()
        doc += vs.Image(np.zeros((2, 2, 3)))
        with pytest.warns(UserWarning, match="<image>"):
            doc.export("tikz")

    def test_flatten_transforms_opacity_and_paint_fallbacks(self) -> None:
        from vecscript._internal._flat._flatten import flatten

        doc = vs.Document(100, 100)
        g = doc.group(opacity=0.5).translate(10, 0)
        g.add(vs.Rect(0, 0, 10, 10, fill=vs.LinearGradient.horizontal("lime", "red"), stroke="black",
                       stroke_width=2)).scale(2, about=(0, 0))
        doc.rect(0, 0, 1, 1, fill="none", display="none")
        (item,) = flatten(doc).items
        assert item.data.bbox == (10, 0, 20, 20) and item.fill.hex == "#808000"
        assert item.fill_opacity == 0.5 and item.stroke_width == pytest.approx(4)


def _losses(doc: vs.Document, *expected: str) -> list[str]:
    import warnings

    with warnings.catch_warnings(record=True) as caught, vs.formats.expect_losses(*expected):
        warnings.simplefilter("always")
        doc.export("png")
    return [str(w.message) for w in caught if w.category is vs.errors.ExportLossWarning]


def _card() -> vs.Document:
    doc = drawing()
    doc.rect(0, 0, 5, 5).interact.hover(fill="gold")
    return doc


class TestExpectLosses:
    def test_named_losses_leave_the_warning_and_others_stay(self) -> None:
        assert _losses(_card()) == ["png: 1 hover interaction dropped (resting state); 1 link dropped"]
        assert _losses(_card(), "hover") == ["png: 1 link dropped"]
        assert _losses(_card(), "HOVER", "links") == []

    def test_blocks_nest_and_end(self) -> None:
        with vs.formats.expect_losses("hover"):
            assert _losses(_card(), "links") == []
            assert _losses(_card()) == ["png: 1 link dropped"]
        assert len(_losses(_card())) == 1 and "hover" in _losses(_card())[0]

    def test_names_are_strings(self) -> None:
        with pytest.raises(TypeError, match=r"expect_losses\('hover', 'links'\); got list"):
            with vs.formats.expect_losses(["hover"]):  # type: ignore[arg-type]
                pass
