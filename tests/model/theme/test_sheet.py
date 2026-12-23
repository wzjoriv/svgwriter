from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError
from svgwriter.model.theme.sheet import STYLE_ID


DARK = svg.themes.get("default").dark
SIDES = {"default": svg.themes.get("default"), "default-dark": DARK, "paper": svg.themes.get("paper"),
         "noir": svg.themes.get("paper").dark, "print": svg.themes.get("print"), "mono": svg.themes.get("mono"),
         "alucard": svg.themes.get("dracula").light}


def _themed(theme: str | svg.Theme = DARK) -> svg.Document:
    doc = svg.Document(60, 40, theme=theme)
    doc.rect(0, 0, 60, 40).as_role("background")
    doc.rect(10, 10, 40, 20).as_role("box")
    doc.circle(30, 20, 4).as_role("dot")
    return doc


def _inline(theme: str | svg.Theme = DARK) -> svg.Document:
    styles = svg.Theme.of(theme)
    doc = svg.Document(60, 40)
    doc.rect(0, 0, 60, 40, style=styles.style("background"))
    doc.rect(10, 10, 40, 20, style=styles.style("box"))
    doc.circle(30, 20, 4, style=styles.style("dot"))
    return doc


class TestSheet:
    def test_only_used_roles_and_tree_restored(self) -> None:
        doc = _themed()
        text = doc.to_string()
        assert f'<style id="{STYLE_ID}"' in text and ".role-dot" in text and ".role-title" not in text
        assert [e.tag for e in doc.root] == ["rect", "rect", "circle"]

    def test_nothing_written_without_roles(self) -> None:
        doc = svg.Document(10, 10, color_scheme="dark")
        doc.circle(5, 5, 2)
        assert "<style" not in doc.to_string()

    def test_title_stays_first(self) -> None:
        doc = _themed()
        doc.accessible_title("Chart")
        assert [e.tag for e in svg.io.parse(doc.to_string())][:2] == ["title", "style"]

    def test_restyle_parsed_document(self) -> None:
        parsed = svg.Document.from_string(_themed(DARK).to_string(), theme="default")
        text = parsed.to_string()
        assert text.count("<style") == 1 and svg.themes.get("default").palette.surface.hex in text
        assert svg.themes.get("default").dark.palette.surface.hex in str(parsed.root[0])

    def test_unknown_role_class(self) -> None:
        doc = svg.Document(10, 10)
        doc.circle(5, 5, 2, class_="role-nope")
        with pytest.raises(ThemeError, match="has no role 'nope'"):
            doc.to_string()

    def test_explicit_attributes_win(self) -> None:
        doc = svg.Document(20, 20, color_scheme="dark")
        doc.rect(0, 0, 20, 20, fill="#ff0000").as_role("box")
        pixel = doc.rasterize()[10, 10]
        assert tuple(pixel[:3]) == (1.0, 0.0, 0.0)

    def test_theme_setter_and_context(self) -> None:
        doc = _themed()
        doc.theme = svg.themes.get("paper")
        assert svg.themes.get("paper").palette.surface.hex in doc.to_string()
        with svg.themes.get("print"):
            assert svg.Document().theme.name == "print"


class TestRenderers:
    @pytest.mark.parametrize("name", SIDES)
    def test_png_matches_inline_styles(self, name: str) -> None:
        assert np.array_equal(_themed(SIDES[name]).rasterize(), _inline(SIDES[name]).rasterize())

    def test_a_color_scheme_rasterizes_as_its_side(self) -> None:
        doc = _themed("paper")
        doc.color_scheme = "dark"
        assert np.array_equal(doc.rasterize(), _inline(SIDES["noir"]).rasterize())

    def test_pdf_matches_inline_styles(self) -> None:
        pytest.importorskip("skia")
        themed, inline = _themed().export("pdf"), _inline().export("pdf")
        assert isinstance(themed, bytes) and len(themed) == len(inline)

    def test_pptx_carries_colors(self) -> None:
        pytest.importorskip("pptx")
        import io

        from pptx import Presentation

        data = _themed().export("pptx")
        shapes = Presentation(io.BytesIO(data)).slides[0].shapes  # type: ignore[arg-type]
        fills = {str(s.fill.fore_color.rgb) for s in shapes if s.fill.type is not None}
        assert {"111827", "1F2937", "B45309"} <= fills


class TestUnknownRoles:
    def test_output_names_the_element_and_suggests(self) -> None:
        doc = svg.Document(10, 10)
        doc += svg.rect(0, 0, 1, 1, id="r").as_role("boxx")
        with pytest.raises(ThemeError, match=r"<rect id='r'>\.as_role\('boxx'\).*did you mean 'box'"):
            doc.to_string()

    def test_as_role_fails_early_in_a_document(self) -> None:
        with pytest.raises(ThemeError, match=r"as_role\('boxx'\): theme 'paper' has no role 'boxx'; did you mean"):
            svg.Document(10, 10, theme="paper", color_scheme="dark").rect(0, 0, 1, 1).as_role("boxx")

    def test_as_role_fails_early_under_an_active_theme(self) -> None:
        with svg.themes.get("mono"), pytest.raises(ThemeError, match="did you mean 'box'"):
            svg.rect(0, 0, 1, 1).as_role("boxx")

    def test_a_default_theme_waits_for_output(self) -> None:
        doc = svg.Document(10, 10)
        doc.rect(0, 0, 1, 1).as_role("badge")
        doc.theme = svg.themes.get("default").replace(roles={"badge": {"fill": "red"}})
        assert ".role-badge { fill:red }" in doc.to_string()

    def test_custom_roles_of_the_document_theme_pass(self) -> None:
        theme = svg.themes.get("default").replace(roles={"badge": {"fill": "red"}})
        doc = svg.Document(10, 10, theme=theme)
        doc.rect(0, 0, 1, 1).as_role("badge")
        assert ".role-badge { fill:red }" in doc.to_string()


def _stars(theme: str | None = None) -> svg.Document:
    doc = svg.Document(120, 40, theme=theme) if theme else svg.Document(120, 40)
    star = doc.define(svg.paths.star(0, 0, 15))
    doc.use(star, (20, 20))
    doc.use(star, (60, 20), fill="red")
    doc.use(star, (100, 20), fill="red", stroke="blue")
    return doc


def test_a_use_paints_a_defined_preset_and_the_role_fills_the_rest():
    pixels = _stars().rasterize()
    teal = svg.themes.get(svg.Theme.current().name).style("shape")["fill"]
    assert np.allclose(pixels[20, 20][:3], svg.Color(str(teal)).rgb, atol=0.02)
    assert np.allclose(pixels[20, 60][:3], (1, 0, 0), atol=0.02)
    assert np.allclose(pixels[20, 100][:3], (1, 0, 0), atol=0.02)


def test_role_instances_are_written_and_the_tree_restored():
    doc = _stars()
    before = [dict(e.attributes) for e in doc.root.iter()]
    text = doc.to_string()
    assert 'class="role-shape" style="fill:inherit;stroke:inherit"' in text
    assert '<use x="60" y="20" xlink:href="#polygon1" style="fill:red" class="role-shape"/>' in text
    assert [dict(e.attributes) for e in doc.root.iter()] == before


def test_a_role_with_uninherited_properties_stays_on_the_definition():
    doc = svg.Document(40, 40)
    card = doc.define(svg.rect(0, 0, 10, 10).as_role("card"))
    doc.use(card, (5, 5), fill="red")
    assert "inherit" not in doc.to_string()


def _height(element: svg.Element) -> float:
    box = element.bbox
    assert box is not None
    return box.height


def test_text_outside_a_document_measures_at_its_role_size() -> None:
    caption = svg.text("Hello world").as_role("caption")
    placed = svg.Document(200, 100).text("Hello world").as_role("caption")
    assert caption.bbox == placed.bbox
    assert _height(caption) < _height(svg.text("Hello world"))


def test_an_active_theme_styles_text_measured_outside_a_document() -> None:
    big = svg.themes.get("default").replace(fonts={"sizes": {"caption": 40}})
    with big:
        caption = svg.text("Hi").as_role("caption")
        loose, height = caption.bbox, _height(caption)
    assert loose == svg.Document(100, 100, theme=big).add(svg.text("Hi").as_role("caption")).bbox
    assert height > _height(svg.text("Hi"))
