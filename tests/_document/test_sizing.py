from __future__ import annotations

import pytest

import svgwriter as svg

THEMES = svg.themes.list()


def page(doc: svg.Document) -> svg.Rect:
    assert doc.has_background
    return doc.background


def _rgb(theme: str, scheme: str | None = None) -> tuple[float, float, float]:
    side = svg.Theme.of(theme) if scheme is None else svg.Theme.of(theme).side(scheme)
    color = svg.Color.from_string(str(side.palette["background"]))
    return tuple(int(v) / 255 for v in color.uint8[:3])  # type: ignore[return-value]


@pytest.mark.parametrize("theme", THEMES)
def test_a_themed_background_paints_the_page_in_the_theme(theme) -> None:
    doc = svg.Document(40, 20, theme=theme, background=True)
    pixels = doc.rasterize()
    assert tuple(pixels[0, 0, :3]) == pytest.approx(_rgb(theme), abs=2 / 255)
    assert tuple(pixels[-1, -1, :3]) == pytest.approx(_rgb(theme), abs=2 / 255)


@pytest.mark.parametrize("theme", ["default", "paper"])
def test_the_background_follows_the_dark_side(theme) -> None:
    doc = svg.Document(40, 20, theme=theme, color_scheme="dark", background=True)
    assert tuple(doc.rasterize()[0, 0, :3]) == pytest.approx(_rgb(theme, "dark"), abs=2 / 255)


@pytest.mark.parametrize("resize", [
    lambda doc: setattr(doc, "width", 300),
    lambda doc: setattr(doc, "height", 40),
    lambda doc: setattr(doc, "view_box", (-50, -20, 400, 120)),
    lambda doc: doc.root.update(viewBox="10 10 50 50"),
    lambda doc: doc.fit_to_content(padding=5),
])
def test_the_background_covers_the_page_after_any_resize(resize) -> None:
    doc = svg.Document(200, 100, background=True)
    doc.circle(150, 60, 70)
    resize(doc)
    area = doc.view_box
    assert page(doc).bbox == (area.min_x, area.min_y, area.width, area.height)
    written = svg.Document.from_string(doc.to_string())
    assert page(written).bbox == (area.min_x, area.min_y, area.width, area.height)


def test_an_auto_sized_page_gets_a_background_the_size_of_its_content() -> None:
    doc = svg.Document(background="#123456")
    doc.rect(10, 20, 30, 40)
    assert doc.content_bbox() == svg.BBox(10, 20, 30, 40)
    assert doc.view_box == (10, 20, 30, 40)
    assert page(doc).bbox == (10, 20, 30, 40)


def test_an_empty_auto_sized_page_waits_for_content() -> None:
    doc = svg.Document(background=True)
    assert doc.has_background
    doc.circle(0, 0, 5)
    assert page(doc).bbox == (-5, -5, 10, 10)


@pytest.mark.parametrize(("value", "classes", "fill"), [
    (True, ["role-background"], None), ("background", ["role-background"], None),
    ("surface", ["role-surface"], None), ("#ff0000", [], "#ff0000"), ("tomato", [], "tomato"),
    (svg.Color.from_string("navy"), [], "navy")])
def test_a_background_is_a_role_or_a_paint(value, classes, fill) -> None:
    doc = svg.Document(10, 10, background=value)
    assert page(doc).classes == classes
    assert (None if page(doc).fill is None else str(page(doc).fill)) == fill


def test_a_gradient_background_lands_in_defs() -> None:
    doc = svg.Document(100, 50)
    doc.background = svg.gradients.sky()
    assert str(page(doc).fill).startswith("url(#")
    assert "<linearGradient" in doc.to_string()


def test_an_unknown_word_is_neither_role_nor_color() -> None:
    with pytest.raises(ValueError, match="not a color"):
        svg.Document(10, 10, background="backdrop")


def test_reassigning_restyles_the_same_rect_and_none_removes_it() -> None:
    doc = svg.Document(100, 50, background=True)
    rect = page(doc)
    rect.rx = 12
    rect.add_class("page")
    doc.background = "white"
    assert doc.background is rect and rect.rx == 12 and rect.classes == ["page"]
    doc.background = "surface"
    assert rect.classes == ["page", "role-surface"] and rect.fill is None
    doc.background = False
    assert not doc.has_background and "data-svgwriter-background" not in doc.to_string()


def test_an_off_background_is_the_undrawn_page_box_and_keeps_its_style() -> None:
    doc = svg.Document(100, 50)
    spare = doc.background
    assert not doc.has_background and spare.parent is None
    assert spare.bbox == (0, 0, 100, 50) and spare.bottom_center == (50, 50)
    spare.rx = 12
    doc.width = 200
    assert doc.background is spare and spare.bbox == (0, 0, 200, 50)
    assert "data-svgwriter-background" not in doc.to_string() and len(doc.root) == len(svg.Document(200, 50).root)
    doc.background = "white"
    assert doc.has_background and page(doc) is spare and spare.rx == 12 and str(spare.fill) == "white"
    doc.background = None
    doc.background = True
    assert page(doc) is spare and spare.rx == 12 and spare.classes == ["role-background"]


def test_a_clone_keeps_an_off_background_apart() -> None:
    doc = svg.Document(100, 50)
    doc.background.rx = 4
    twin = doc.clone()
    twin.background = True
    assert twin.background.rx == 4 and twin.background is not doc.background and not doc.has_background


def test_the_background_is_drawn_first_but_is_not_content() -> None:
    doc = svg.Document(100, 50)
    assert doc.root.defs is not None
    first = doc.circle(10, 10, 5)
    doc.background = True
    drawn = [child for child in doc.root if child.tag not in ("defs", "style", "title", "desc", "metadata")]
    assert drawn[0] is doc.background and drawn[1] is first
    assert len(doc) == 1 and doc[0] is first and list(doc) == [first]


@pytest.mark.parametrize("fmt", ["svg", "svgz"])
def test_the_background_comes_back_on_reopen(tmp_path, fmt) -> None:
    doc = svg.Document(120, 80, theme="paper", background=True)
    doc.circle(60, 40, 10)
    page(doc).rx = 8
    path = tmp_path / f"card.{fmt}"
    doc.save(path)
    again = svg.Document.open(path)
    assert again.has_background and page(again).rx == 8
    assert page(again).classes == ["role-background"] and len(again) == 1
    again.width = 240
    assert page(again).bbox == (0, 0, 240, 80)


def test_a_clone_keeps_its_own_background() -> None:
    doc = svg.Document(50, 50, background=True)
    copy = doc.clone()
    copy.width = 80
    assert copy.background is not doc.background
    assert (page(copy).bbox, page(doc).bbox) == ((0, 0, 80, 50), (0, 0, 50, 50))


@pytest.mark.parametrize("fmt", ["png", "pdf", "pptx"])
def test_exports_paint_the_background(fmt) -> None:
    doc = svg.Document(60, 30, background="#204060")
    doc.circle(30, 15, 5, fill="white")
    assert doc.export(fmt)
