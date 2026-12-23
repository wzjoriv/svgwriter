"""Mockups: the phone and the browser fit their content, every mockup takes a color scheme, and they reopen."""

from __future__ import annotations

from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.library.mockups._constants import BROWSER_TABS, BROWSER_TOOLBAR, PHONE_BEZEL

ALL_MOCKUPS = [svg.mockups.Phone, svg.mockups.Browser, svg.mockups.Tablet, svg.mockups.Laptop, svg.mockups.Window,
               svg.mockups.Editor, svg.mockups.Terminal]


def fitted_box(frame: svg.mockups.Mockup) -> svg.BBox:
    """The box of the group the frame fitted its content with."""
    content = frame.content
    assert content is not None and content.parent is not None
    box = content.parent.bbox
    assert box is not None
    return box


def box_of(element: svg.Element) -> svg.BBox:
    box = element.bbox
    assert box is not None
    return box


def roles(element: svg.Element) -> set[str]:
    """The mockup roles *element* uses, by name (``mockup.bezel``)."""
    return {name.removeprefix("role-").replace("-", ".") for node in element.iter() for name in node.classes
            if name.startswith("role-mockup-")}


@pytest.mark.parametrize(("content", "box"), [
    (svg.rect(0, 0, 360, 760), (14, 14, 360, 760)),
    (svg.rect(0, 0, 36, 38), (14, 14, 360, 380)),
    (svg.rect(0, 0, 760, 360), (14, 14, 360, 360 * 360 / 760)),
])
def test_the_phone_fits_its_content_to_the_screen_from_the_top(content: svg.Rect,
                                                                box: tuple[float, float, float, float]) -> None:
    frame = svg.mockups.Phone(content)
    assert frame.content is content
    assert fitted_box(frame) == pytest.approx(svg.BBox(*box))


def test_cover_fills_the_screen_and_fill_stretches_the_content() -> None:
    covered = fitted_box(svg.mockups.Phone(svg.rect(0, 0, 100, 100), fit="cover"))
    stretched = fitted_box(svg.mockups.Phone(svg.rect(0, 0, 100, 100), fit="fill"))
    assert covered.height == pytest.approx(760) and covered.width == pytest.approx(760)
    assert stretched == pytest.approx(svg.BBox(PHONE_BEZEL, PHONE_BEZEL, 360, 760))


def test_the_phone_clips_its_screen_to_the_rounded_corners() -> None:
    frame = svg.mockups.Phone(svg.rect(0, 0, 360, 760), corner_radius=30)
    clipped = frame.screen.parent
    assert clipped is not None and clipped.clip_region is not None
    assert frame.screen.rx == 30


def test_the_phone_options_change_what_is_drawn() -> None:
    plain = svg.mockups.Phone(None)
    bare = svg.mockups.Phone(None, status=False, shape=None)
    assert len(list(bare.iter())) < len(list(plain.iter()))
    assert "9:41" in plain.to_string()
    assert "12:30" in svg.mockups.Phone(None, status="12:30").to_string()
    assert {icon.name for icon in plain.iter() if isinstance(icon, svg.icons.Icon)} == {"devices.signal", "devices.wifi",
                                                                                          "devices.battery"}


@pytest.mark.parametrize("make", ALL_MOCKUPS)
def test_a_dark_mockup_shows_itself_and_its_content_in_the_dark_theme(make: object) -> None:
    content = svg.group(svg.text("Hi", x=10, y=30), svg.text("note", x=10, y=60).as_role("caption"))
    frame = make(content, color_scheme="dark")  # type: ignore[operator]
    assert frame.color_scheme == "dark" and roles(frame) == roles(make(None))  # type: ignore[operator]
    doc = svg.Document(1400, 1000)
    doc.add(frame)
    out = doc.to_string()
    dark = svg.themes.get("default").dark
    assert f".theme-default-dark.theme-default-dark.role-mockup-screen {{ fill:{dark.palette.background.hex}" in out
    assert f".theme-default-dark.theme-default-dark.role-scope {{ fill:{dark.palette.foreground.hex}" in out
    assert f".theme-default-dark.theme-default-dark.role-caption {{ fill:{dark.palette.muted.hex}" in out


@pytest.mark.parametrize("make", ALL_MOCKUPS)
def test_dark_is_now_the_color_scheme(make: object) -> None:
    with pytest.raises(TypeError, match=r"\(dark=True\) is now color_scheme='dark'$"):
        make(None, dark=True)  # type: ignore[operator]


def test_every_mockup_role_is_in_every_theme() -> None:
    used = roles(svg.mockups.Phone(None)) | roles(svg.mockups.Browser(None, address="https://a.org/b", tabs=["A", "B", "C"]))
    for name in svg.themes.list():
        theme = svg.themes.get(name)
        assert used <= set(theme.roles), name
    assert len(used) == 11


@pytest.mark.parametrize(("screen", "radius"), [((0, 760), None), ((360, -1), None), ((360, 760), 200),
                                                ((360, 760), -2)])
def test_a_phone_needs_a_screen_with_area_and_a_radius_that_fits(screen: tuple[float, float],
                                                                 radius: float | None) -> None:
    with pytest.raises(ValueError, match="phone screen"):
        svg.mockups.Phone(None, screen, corner_radius=radius)


def test_the_browser_page_sits_under_its_tabs_and_toolbar() -> None:
    page = svg.rect(0, 0, 640, 400)
    with_tabs = svg.mockups.Browser(page, (640, 400), address="https://example.org/docs", tabs=["Docs"])
    without = svg.mockups.Browser(None, (640, 400))
    assert with_tabs.screen.bbox == svg.BBox(0, BROWSER_TABS + BROWSER_TOOLBAR, 640, 400)
    assert without.screen.bbox == svg.BBox(0, BROWSER_TOOLBAR, 640, 400)
    assert fitted_box(with_tabs) == pytest.approx(with_tabs.screen.bbox)


def test_the_address_drops_the_secure_scheme_and_shows_a_lock() -> None:
    secure = svg.mockups.Browser(None, address="https://example.org/a/b")
    plain = svg.mockups.Browser(None, address="http://example.org")
    names = {icon.name for icon in secure.iter() if isinstance(icon, svg.icons.Icon)}
    assert "ui.lock" in names
    assert "ui.lock" not in {icon.name for icon in plain.iter() if isinstance(icon, svg.icons.Icon)}
    spans = [span.text_content for span in secure.find_all("tspan")]
    assert spans == ["example.org", "/a/b"]
    assert "http://example.org" in plain.to_string()


def test_long_tab_titles_are_shortened() -> None:
    window = svg.mockups.Browser(None, (480, 300), tabs=["A very long title that cannot fit in a tab", "B", "C"])
    titles = [text.text_content for text in window.find_all("text")]
    assert titles[0].endswith("\u2026") and len(titles[0]) < 20
    assert titles[1:] == ["B", "C"]


def test_a_browser_needs_a_page_with_area() -> None:
    with pytest.raises(ValueError, match="page area"):
        svg.mockups.Browser(None, (100, 0))


def test_the_screen_is_a_placement_target_wherever_the_frame_moves() -> None:
    doc = svg.Document(800, 900)
    frame = doc.add(svg.mockups.Phone(svg.rect(0, 0, 360, 760))).translate(100, 50)
    tag = doc.add(svg.rect(0, 0, 20, 10)).place(frame.screen.top_right, at="top_right")
    assert box_of(tag).right == pytest.approx(100 + PHONE_BEZEL + 360)
    assert box_of(tag).y == pytest.approx(50 + PHONE_BEZEL)


def test_mockups_are_components_that_reopen_from_a_file(tmp_path: Path) -> None:
    assert svg.components.list("mockups") == ["mockups.browser", "mockups.editor", "mockups.laptop", "mockups.phone",
                                              "mockups.tablet", "mockups.terminal", "mockups.window"]
    doc = svg.Document(1200, 900)
    doc.add(svg.mockups.Phone(svg.VStack(svg.text("Hi", font_size=20), width=360, height=760), color_scheme="dark",
                             status="10:10"))
    doc.add(svg.mockups.Browser(svg.rect(0, 0, 300, 200, fill="tomato"), (300, 200), address="https://a.org",
                               tabs=["A"])).translate(420, 0)
    path = tmp_path / "mockups.svg"
    doc.save(path)
    opened = svg.Document.open(path)
    frames = [node for node in opened.root.iter() if isinstance(node, svg.mockups.Mockup)]
    assert [type(frame.content).__name__ for frame in frames] == ["VStack", "Rect"]
    assert [frame.color_scheme for frame in frames] == ["dark", "auto"]
    assert opened.to_string().count("<clipPath") == doc.to_string().count("<clipPath")


def test_a_cloned_mockup_saves_its_own_content() -> None:
    frame = svg.mockups.Phone(svg.rect(0, 0, 360, 760, fill="teal"))
    copy = frame.clone()
    doc = svg.Document(400, 800)
    doc.add(copy)
    assert "$element" not in doc.to_string()
    assert copy.content is not frame.content


def test_a_mockup_changed_after_drawing_names_the_missing_part() -> None:
    frame = svg.mockups.Phone(None)
    screen = frame.screen
    assert screen.parent is not None
    screen.parent.remove(screen)
    with pytest.raises(LookupError, match="no screen"):
        _ = frame.screen


def test_the_default_screens_are_the_device_sizes() -> None:
    phone, desktop = svg.sizes.phone, svg.sizes.desktop
    assert (phone.width, phone.height) == (360.0, 760.0) and (desktop.width, desktop.height) == (1280.0, 800.0)
    view = svg.Document(size="phone").root.get("viewBox")
    assert view is not None and view.width == svg.mockups.Phone(None).screen.width
    assert svg.mockups.Browser(None).screen.height == desktop.height


@pytest.mark.parametrize("given", ["phone", svg.sizes.phone, (360, 760), (360.0, 760.0)])
def test_a_phone_screen_takes_a_name_a_page_size_or_a_pair(given: str | svg.PageSize | tuple[float, float]) -> None:
    frame = svg.mockups.Phone(None, given)
    assert frame.bbox == svg.mockups.Phone(None).bbox and frame.screen.rx == svg.mockups.Phone(None).screen.rx


def test_sizes_turn_and_convert_for_mockups() -> None:
    assert svg.mockups.Phone(None, "phone-landscape").screen.width == 760.0
    assert svg.mockups.Browser(None, svg.PageSize.of("10in", "5in")).screen.width == 960.0
    assert svg.mockups.Browser(None, "slide-16:9").screen.height == 720.0
    with pytest.raises(svg.errors.UnknownNameError):
        svg.mockups.Phone(None, "watch")


@pytest.mark.parametrize("use", [
    lambda: svg.rect(0, 0, 4, 4).as_role("frame.bezel"),
    lambda: svg.themes.get("default").style("frame.screen"),
    lambda: svg.themes.get("default").replace(name="old", roles={"frame.icon": {"fill": "red"}}),
    lambda: svg.themes.get("default").replace(name="old", roles={"frame": {"chrome": {"fill": "red"}}}),
    lambda: svg.Theme.from_toml('name = "old"\nextends = "default"\n[roles."frame.status.hover"]\nfill = "red"\n'),
])
def test_former_frame_roles_name_their_mockup_role(use):
    with pytest.raises(svg.errors.ThemeError, match=r"is now 'mockup\.(bezel|screen|icon|chrome|status\.hover)'"):
        use()


def test_frame_is_still_free_for_other_roles():
    theme = svg.themes.get("default").replace(name="photos", roles={"frame.photo": {"stroke": "gold"}})
    assert str(theme.style("frame.photo")["stroke"]) == "gold"
    assert "mockup.bezel" in theme.roles
