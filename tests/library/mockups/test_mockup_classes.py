"""Mockup classes: the phone shapes, redrawing on set, parts that survive, tags, shadows and the former names."""

from __future__ import annotations

import warnings
from pathlib import Path

import pytest

import vecscript as vs
from vecscript.library.mockups._constants import PHONE_BEZEL, PHONE_SCREENS, WINDOW_TITLE

SHAPES = ["island", "notch", "punch_hole", "foldable", "flip"]


def words(element: vs.Element) -> list[str]:
    return [text.text_content for text in element.find_all("text")]


def reopened(*elements: vs.Element) -> list[vs.mockups.Mockup]:
    doc = vs.Document(3000, 2000)
    for element in elements:
        doc.add(element)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        opened = vs.Document.from_string(doc.to_string())
    return [node for node in opened.root.iter() if isinstance(node, vs.mockups.Mockup)]


@pytest.mark.parametrize(("shape", "camera"), [("island", "island"), ("notch", "notch"), ("punch_hole", "punch_hole"),
                                               ("foldable", "punch_hole"), ("flip", "punch_hole")])
def test_each_phone_shape_draws_its_camera(shape: str, camera: str) -> None:
    phone = vs.mockups.Phone(shape=shape)  # type: ignore[arg-type]
    assert camera in phone.parts and {"bezel", "glass", "screen", "status_bar", "home_indicator"} <= set(phone.parts)
    assert ("crease" in phone.parts) == (shape in ("foldable", "flip"))
    assert ("hinge" in phone.parts) == (shape == "flip")
    assert (phone.screen.width, phone.screen.height) == PHONE_SCREENS.get(shape, (360.0, 760.0))


def test_the_status_bar_parts_around_a_cutout_and_sits_at_the_edges_beside_a_hole() -> None:
    anchors = {shape: vs.mockups.Phone(shape=shape).parts.status_bar.find_all("text")[0].get("text-anchor")  # type: ignore[arg-type]
               for shape in SHAPES}
    assert anchors == {"island": "middle", "notch": "middle", "punch_hole": "start", "foldable": "start", "flip": "start"}
    assert "island" not in vs.mockups.Phone(shape=None).parts


def test_the_fold_runs_down_a_foldable_and_across_a_flip_phone() -> None:
    fold = vs.mockups.Phone(shape="foldable").parts.crease.bbox
    flip = vs.mockups.Phone(shape="flip").parts.crease.bbox
    assert fold.height == PHONE_SCREENS["foldable"][1] and fold.center.x == pytest.approx(PHONE_BEZEL + 340)
    assert flip.width == PHONE_SCREENS["flip"][0] and flip.center.y == pytest.approx(PHONE_BEZEL + 430)


def test_an_unknown_phone_shape_names_the_shapes() -> None:
    with pytest.raises(ValueError, match="unknown phone shape 'slab'.*'punch_hole'"):
        vs.mockups.Phone(shape="slab")  # type: ignore[arg-type]


def test_setting_a_parameter_draws_the_mockup_again() -> None:
    phone = vs.mockups.Phone()
    phone.status = "10:10"
    assert "10:10" in words(phone) and "9:41" not in words(phone)
    phone.shape = "notch"
    assert "notch" in phone.parts and "island" not in phone.parts
    phone.size = (300, 600)
    assert phone.screen.bbox == vs.BBox(PHONE_BEZEL, PHONE_BEZEL, 300, 600)
    browser = vs.mockups.Browser(size=(640, 400))
    browser.tabs = ["Docs", "Blog"]
    assert browser.screen.y == 94 and "Docs" in words(browser)
    browser.address = "https://example.org/a"
    assert [span.text_content for span in browser.parts.url.find_all("tspan")] == ["example.org", "/a"]
    window = vs.mockups.Window(size=(300, 200))
    window.title, window.chrome = "Tools", "windows"
    assert window.parts.title.text_content == "Tools" and window.parts.title.get("text-anchor") is None
    shell = vs.mockups.Terminal("> ls\nout", prompt="> ")
    shell.prompt = "$ "
    assert [span for span in shell.find_all("tspan") if "role-code-prompt" in span.classes] == []


def test_setting_the_content_swaps_it_and_a_new_size_refits_it() -> None:
    phone = vs.mockups.Phone(vs.rect(0, 0, 360, 760))
    page = vs.rect(0, 0, 36, 76, fill="teal")
    phone.content = page
    assert phone.content is page and page.parent is not None
    assert page.parent.bbox == pytest.approx(phone.screen.bbox)
    page.height = 38
    assert page.parent.bbox == pytest.approx(vs.BBox(PHONE_BEZEL, PHONE_BEZEL, 360, 380))
    phone.content = None
    assert phone.content is None and page.parent is None


def test_a_value_that_cannot_be_drawn_is_refused_and_the_old_one_kept() -> None:
    phone = vs.mockups.Phone(corner_radius=20)
    with pytest.raises(ValueError, match="phone screen's radius"):
        phone.corner_radius = 1000
    assert phone.corner_radius == 20 and phone.screen.rx == 20
    with pytest.raises(ValueError, match="shadow"):
        phone.shadow = -1
    with pytest.raises(ValueError, match=r"^fit is 'contain', 'cover', 'fill' or 'none', got None$"):
        phone.content_fit = None  # type: ignore[assignment]
    with pytest.raises(ValueError, match=r"got 'containn'; did you mean 'contain'\?$"):
        phone.content_fit = "containn"  # type: ignore[assignment]


def test_part_edits_survive_a_redraw_and_reset() -> None:
    phone = vs.mockups.Phone()
    phone.parts.bezel.opacity = 0.5
    phone.parts.status_bar.translate(0, 4)
    phone.status = "8:00"
    assert phone.parts.bezel.opacity == 0.5 and phone.parts.status_bar.transform is not None
    phone.parts.reset("bezel")
    assert phone.parts.bezel.opacity is None and phone.parts.status_bar.transform is not None
    with pytest.raises(AttributeError, match="no part 'keypad'"):
        _ = phone.parts.keypad


def test_mockups_reopen_as_their_classes_with_parameters_and_part_edits() -> None:
    phone = vs.mockups.Phone(vs.rect(0, 0, 360, 760, fill="teal"), shape="flip", status="7:30")
    phone.parts.bezel.opacity = 0.5
    editor = vs.mockups.Editor("x = 1", tabs=["a.py"], files=["a.py"], highlight=[1], title="ed")
    terminal = vs.mockups.Terminal("$ ls", font_size=13, color_scheme="auto")
    opened = reopened(phone, editor, terminal)
    assert [type(node).__name__ for node in opened] == ["Phone", "Editor", "Terminal"]
    again, code, shell = opened
    assert isinstance(again, vs.mockups.Phone) and again.shape == "flip" and again.status == "7:30"
    assert again.parts.bezel.opacity == 0.5 and again.content is not None and again.content.get("fill") == "teal"
    assert isinstance(code, vs.mockups.Editor) and code.tabs == ("a.py",) and code.highlight == (1,)
    assert isinstance(shell, vs.mockups.Terminal) and shell.font_size == 13 and shell.color_scheme == "auto"


def test_a_dark_scope_is_not_saved_as_part_edits() -> None:
    doc = vs.Document(500, 900)
    doc.add(vs.mockups.Phone(color_scheme="dark"))
    doc.add(vs.VStack(vs.rect(0, 0, 10, 10), fill="surface", color_scheme="dark"))
    out = doc.to_string()
    assert "theme-default-dark" in out and "parts" not in out


def test_frames_files_open_as_mockups() -> None:
    doc = vs.Document(800, 600)
    doc.add(vs.mockups.Window(vs.rect(0, 0, 200, 100, fill="teal"), title="W", corner_radius=6))
    old = doc.to_string().replace('"mockups.window"', '"frames.window"').replace("corner_radius", "radius")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        opened = vs.Document.from_string(old)
    windows = [node for node in opened.root.iter() if isinstance(node, vs.mockups.Window)]
    assert len(windows) == 1 and windows[0].corner_radius == 6 and windows[0].title == "W"


@pytest.mark.parametrize(("make", "old", "new"), [
    (lambda: vs.mockups.Phone(screen="phone"), "screen=", "size="),  # type: ignore[call-arg]
    (lambda: vs.mockups.Tablet(radius=4), "radius=", "corner_radius="),  # type: ignore[call-arg]
    (lambda: vs.mockups.Phone(notch=False), "notch=False", "shape=None"),  # type: ignore[call-arg]
    (lambda: vs.mockups.Browser(url="https://a.org"), "url=", "address="),  # type: ignore[call-arg]
    (lambda: vs.mockups.Window(dark=True), "dark=True", "color_scheme='dark'"),  # type: ignore[call-arg]
    (lambda: vs.VStack(radius=4), "radius=", "corner_radius="),
])
def test_former_keywords_name_the_current_ones(make: object, old: str, new: str) -> None:
    with pytest.raises(TypeError) as caught:
        make()  # type: ignore[operator]
    assert str(caught.value).endswith(f"({old}) is now {new}")


def test_layout_keywords_that_do_not_apply_are_refused() -> None:
    with pytest.raises(TypeError, match="takes no padding="):
        vs.mockups.Phone(padding=8)  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="takes no width="):
        vs.mockups.Window(width=300)  # type: ignore[call-arg]


def test_a_box_paints_behind_the_mockup_and_stays_through_a_redraw() -> None:
    phone = vs.mockups.Phone(fill="surface", stroke="red")
    assert phone.has_box and phone.children[0] is phone.box
    phone.box.stroke_dasharray = "4 2"
    phone.status = "8:00"
    assert phone.children[0] is phone.box and phone.box.stroke_dasharray == "4 2"
    assert (phone.box.width, phone.box.height) == (388, 788)
    (again,) = reopened(phone)
    assert again.has_box and again.box.stroke_dasharray == "4 2" and str(again.box.stroke) == "red"


def test_svg_frames_is_gone_and_names_svg_mockups() -> None:
    with pytest.raises(AttributeError, match=r"use vs\.mockups .*vs\.frames\.DeviceFrame is vs\.mockups\.Mockup"):
        _ = vs.frames  # type: ignore[attr-defined]
    with pytest.raises(AttributeError, match=r"use vs\.mockups\.Mockup"):
        _ = vs.mockups.DeviceFrame  # type: ignore[attr-defined]
    with pytest.raises(AttributeError, match=r"use vs\.mockups\.Phone"):
        _ = vs.mockups.phone  # type: ignore[attr-defined]
    assert "frames" not in dir(vs) and "mockups" in dir(vs)


def test_mockups_are_tagged_devices_or_windows() -> None:
    assert vs.mockups.list() == vs.components.list("mockups")
    assert vs.mockups.list("device") == ["mockups.laptop", "mockups.phone", "mockups.tablet"]
    assert vs.components.list("mockups", tag="window") == ["mockups.browser", "mockups.editor", "mockups.terminal",
                                                            "mockups.window"]
    assert vs.registry.component.tags_of("mockups.terminal") == ("window",)
    assert vs.registry.component.tags_of("icon") == () and vs.components.list(tag="nothing") == []
    assert vs.components.get("mockups.phone") is vs.mockups.Phone


def test_a_shadow_token_takes_the_theme_role_and_a_level_the_elevation_filter() -> None:
    raised = vs.mockups.Phone(shadow="raised")
    assert raised.parts.shadow.classes == ["role-raised"] and raised.parts.bezel.parent is raised.parts.shadow
    floating = vs.mockups.Window(shadow=2)
    assert "shadow" not in floating.parts and floating.parts.chrome.get("filter") is not None
    doc = vs.Document(500, 900)
    doc.add(raised)
    assert "<filter" in doc.to_string()
    with pytest.raises(ValueError, match="'card', 'raised', 'overlay'"):
        vs.mockups.Phone(shadow="huge")  # type: ignore[arg-type]


def test_a_shadow_takes_a_role_object_as_its_name() -> None:
    roles = vs.Theme.current().roles
    by_role, by_name = vs.mockups.Phone(shadow=roles.raised), vs.mockups.Phone(shadow="raised")
    assert by_role.shadow == "raised" and by_role.parts.shadow.classes == by_name.parts.shadow.classes
    window = vs.mockups.Window()
    window.shadow = roles.card
    assert window.shadow == "card" and (window.to_params() or {})["shadow"] == "card"
    with pytest.raises(ValueError, match="'card', 'raised', 'overlay'"):
        vs.mockups.Window(shadow=roles.label)


def test_a_terminal_is_dark_by_its_class_default() -> None:
    assert vs.mockups.Terminal.default_color_scheme == "dark" and vs.mockups.Window.default_color_scheme is None
    assert vs.mockups.Terminal().color_scheme == "dark" and vs.mockups.Window().color_scheme == "auto"


def test_mockups_sit_in_layouts_by_what_they_draw() -> None:
    row = vs.HStack(vs.mockups.Phone(), vs.mockups.Window(size=(300, 200)), gap=10)
    phone, window = row.slots
    assert window.visual_bbox.x == pytest.approx(phone.visual_bbox.right + 10)  # type: ignore[union-attr]
    assert window.screen.y == pytest.approx(WINDOW_TITLE) and phone.bbox.height == pytest.approx(788)


def test_a_mockup_of_ones_own_draws_around_its_screen(tmp_path: Path) -> None:
    class Frame(vs.mockups.Mockup):
        def insets(self) -> tuple[float, float, float, float]:
            return (10.0, 10.0, 10.0, 10.0)

        def decorate(self, box: vs.BBox) -> dict[str, vs.Element | None]:
            return {"mat": vs.rect(0, 0, box.right + 10, box.bottom + 10).as_role("mockup.bezel"),
                    "view": self.view(box)}

    frame = Frame(vs.rect(0, 0, 50, 50), (100, 80))
    assert frame.screen.bbox == vs.BBox(10, 10, 100, 80) and list(frame.parts) == ["mat", "view", "screen"]
    frame.size = (40, 40)
    assert frame.parts.mat.bbox == vs.BBox(0, 0, 60, 60)
