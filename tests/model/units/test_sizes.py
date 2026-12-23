from __future__ import annotations

import dataclasses
import typing
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.__main__ import main
from svgwriter.model.units._constants import BUILTIN_SIZES, IDENTIFIER_SEPARATORS
from svgwriter.model.units.sizes import resolve_size


class TestDocumentSize:
    def test_paper_in_millimeters(self) -> None:
        doc = svg.Document(size="a4")
        assert str(doc.root.get("width")) == "210mm" and str(doc.root.get("height")) == "297mm"
        box = doc.root.get("viewBox")
        assert (box.width, box.height) == (210.0, 297.0)

    @pytest.mark.parametrize("size", [("60mm", "40mm"), (svg.mm(60), "40mm"), (60 * svg.mm, 40 * svg.mm)])
    def test_unit_strings_count_the_view_box_in_that_unit(self, size: tuple[typing.Any, typing.Any]) -> None:
        doc = svg.Document(*size)
        box = doc.root.get("viewBox")
        assert (box.width, box.height) == (60.0, 40.0)
        doc.rect(0, 0, 10, 10)
        assert 'viewBox="0 0 60 40"' in doc.to_string()

    def test_inches_and_pixels(self) -> None:
        letter = svg.Document(size="letter").root.get("viewBox")
        assert (letter.width, letter.height) == (8.5, 11.0)
        slide = svg.Document(size="slide-16:9").root
        assert slide.get("width").value == 1280 and slide.get("viewBox").height == 720

    @pytest.mark.parametrize(("name", "expected"), [
        ("a4-landscape", (297.0, 210.0)),
        ("a4-portrait", (210.0, 297.0)),
        ("business-card-portrait", (2.0, 3.5)),
        ("instagram-portrait", (1080.0, 1350.0)),
        ("instagram-portrait-landscape", (1350.0, 1080.0)),
        ("phone", (360.0, 760.0)),
        ("desktop", (1280.0, 800.0)),
        ("tablet", (820.0, 1180.0)),
        ("laptop-portrait", (900.0, 1440.0)),
    ])
    def test_orientation_suffixes(self, name: str, expected: tuple[float, float]) -> None:
        page = svg.sizes.get(name)
        assert isinstance(page, svg.PageSize) and tuple(side.value for side in page.lengths) == expected

    @pytest.mark.parametrize("name", sorted(BUILTIN_SIZES))
    def test_every_builtin_makes_a_document_of_its_size(self, name: str) -> None:
        page = svg.sizes.get(name)
        box = svg.Document(size=name).root.get("viewBox")
        assert box is not None
        assert page.width > 0 and page.height > 0 and (box.width, box.height) == (page.width, page.height)
        turned = svg.sizes.get(f"{name}-landscape")
        assert turned.width >= turned.height and {turned.width, turned.height} == {page.width, page.height}

    @pytest.mark.parametrize(("name", "expected"), [
        ("a7", ("74mm", "105mm")),
        ("b5", ("176mm", "250mm")),
        ("executive", ("7.25in", "10.5in")),
        ("photo-4x6", ("4in", "6in")),
        ("envelope-dl", ("220mm", "110mm")),
        ("video-4k", ("3840", "2160")),
        ("x-header", ("1500", "500")),
        ("ad-rectangle", ("300", "250")),
        ("app-store-icon", ("1024", "1024")),
    ])
    def test_print_screen_social_and_icon_sizes(self, name: str, expected: tuple[str, str]) -> None:
        assert tuple(str(side) for side in svg.sizes.get(name).lengths) == expected

    def test_size_with_width_is_an_error(self) -> None:
        with pytest.raises(TypeError, match="either size= or width"):
            svg.Document(100, size="a4")

    def test_unknown_size_suggests(self) -> None:
        with pytest.raises(ValueError, match="did you mean 'a4'"):
            svg.Document(size="a44")
        with pytest.raises(ValueError, match="unknown size 'zzz'"):
            svg.sizes.get("zzz")

    def test_rendered_size_follows_units(self) -> None:
        pixels = svg.Document(size="a6").rasterize()
        assert pixels.shape[:2] == (560, 397)


class TestRegistry:
    def test_register_and_remove(self) -> None:
        added = svg.registry.size("square-card", "60mm", svg.mm(60))
        try:
            assert "square-card" in svg.registry.size.list()
            assert svg.registry.size.get("square-card") == added == svg.PageSize(60.0, 60.0, svg.Unit.MM)
            assert str(svg.sizes.get("square-card").lengths[0]) == "60mm" and "square-card" in svg.sizes
            with pytest.raises(ValueError, match="already registered"):
                svg.registry.size("square-card", 1, 1)
            assert svg.registry.size("square-card", 1, 2, replace=True).height == 2.0
        finally:
            svg.registry.size.unregister("square-card")
        with pytest.raises(KeyError):
            svg.registry.size.unregister("square-card")

    def test_builtin_is_replaced_not_removed(self) -> None:
        with pytest.raises(KeyError, match="built in"):
            svg.registry.size.unregister("a4")

    def test_units_must_match(self) -> None:
        with pytest.raises(ValueError, match="one unit"):
            svg.registry.size("mixed", "10mm", "2in")

    def test_cli_lists_sizes(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["sizes"]) == 0
        out = capsys.readouterr().out
        assert "a4" in out and "210mm x 297mm" in out and "slide-16:9" in out


class TestPageSize:
    def test_orientation(self) -> None:
        a4 = svg.sizes.a4
        assert (a4.width, a4.height, a4.unit) == (210.0, 297.0, svg.Unit.MM)
        assert (a4.landscape.width, a4.landscape.height) == (297.0, 210.0)
        assert a4.landscape.landscape == a4.landscape and a4.landscape.portrait == a4
        assert svg.sizes.slide_16_9.portrait.height == 1280.0

    def test_document_scene_and_project_take_a_page_size(self, tmp_path: Path) -> None:
        box = svg.Document(size=svg.sizes.letter.landscape).root.get("viewBox")
        assert (box.width, box.height) == (11.0, 8.5)

        class Story(svg.video.Scene):
            size = svg.sizes.instagram_story

        assert (Story.width, Story.height) == (1080.0, 1920.0)
        (tmp_path / "svgwriter.toml").write_text('[project]\nname = "demo"\nsize = "icon"\n')
        config = svg.Project.load(tmp_path).config
        assert config.size == "icon"
        assert dataclasses.replace(config, size=svg.sizes.icon).size.width == 512.0

    def test_catalog_lookup(self) -> None:
        assert isinstance(svg.sizes, svg.Catalog) and svg.sizes.find("a4-landscape") == svg.sizes.a4.landscape
        assert svg.sizes.find("nope") is None and svg.sizes.get("letter") == svg.sizes.letter
        assert not hasattr(svg, "page_size") and not hasattr(svg, "size")

    def test_namespace_names_are_identifiers(self) -> None:
        assert svg.sizes.slide_16_9 == svg.registry.size.get("slide-16:9")
        assert svg.sizes.business_card.unit is svg.Unit.IN
        with pytest.raises(AttributeError, match="no size 'nope'"):
            _ = svg.sizes.nope

    def test_namespace_follows_registrations(self) -> None:
        svg.registry.size("poster-50x70", "50cm", "70cm")
        try:
            assert svg.sizes.poster_50x70.portrait.height == 70.0
            assert "poster_50x70" in dir(svg.sizes)
        finally:
            svg.registry.size.unregister("poster-50x70")
        assert "poster_50x70" not in dir(svg.sizes)

    def test_static_attributes_cover_the_builtins(self) -> None:
        hints = typing.get_type_hints(type(svg.sizes), localns={"PageSize": svg.PageSize})
        declared = {name for name, kind in hints.items() if kind is svg.PageSize}
        assert declared == {IDENTIFIER_SEPARATORS.sub("_", name).strip("_") for name in BUILTIN_SIZES}


class TestScene:
    def test_named_size_sets_width_and_height(self) -> None:
        class Story(svg.video.Scene):
            size = "instagram-story"

        assert (Story.width, Story.height) == (1080.0, 1920.0)
        assert Story().document.root.get("viewBox").height == 1920.0

    def test_subclass_width_overrides_inherited_size(self) -> None:
        class Base(svg.video.Scene):
            size = "favicon"

        class Wide(Base):
            width, height = 50, 20

        assert Wide.size is None and Wide().document.root.get("width") == 50


@pytest.mark.parametrize(("size", "width", "height"), [
    ((800, 600), 800.0, 600.0),
    ((svg.mm(210), "297mm"), svg.mm(210), svg.mm(297)),
    (["5cm", svg.mm(20)], svg.cm(5), svg.mm(20)),
])
def test_document_takes_a_width_height_pair(size: object, width: object, height: object) -> None:
    doc = svg.Document(size=size)
    assert doc.root.get("width") == width and doc.root.get("height") == height


def test_resolve_size_takes_a_pair_and_rejects_other_shapes() -> None:
    assert resolve_size(("50cm", "70cm")) == svg.PageSize.of("50cm", "70cm")
    with pytest.raises(TypeError, match="width, height"):
        svg.Document(size=(1, 2, 3))
    with pytest.raises(TypeError, match="not both"):
        svg.Document(10, size=(1, 2))


def test_a_size_draws_as_its_page_outline() -> None:
    doc = svg.Document()
    doc.add(svg.sizes.a4)
    page = doc.root.find(svg.Rect)
    assert page is not None
    box = page.bbox
    assert box is not None and box.height > box.width
