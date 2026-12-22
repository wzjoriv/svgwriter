"""Device frames: the tablet and the laptop size to their screens, draw their parts and reopen."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.library.frames._constants import LAPTOP_BEZEL, TABLET_BEZEL


def test_the_tablet_has_an_even_bezel_around_its_default_screen() -> None:
    frame = svg.frames.tablet(None)
    assert frame.screen.bbox == svg.BBox(TABLET_BEZEL, TABLET_BEZEL, 820, 1180)
    assert frame.bbox == svg.BBox(0, 0, 820 + 2 * TABLET_BEZEL, 1180 + 2 * TABLET_BEZEL)
    assert frame.screen.rx == pytest.approx(0.03 * 820)
    assert "9:41" in frame.to_string()


def test_the_tablet_options_change_what_is_drawn() -> None:
    plain = svg.frames.tablet(None, status=False)
    assert "9:41" not in plain.to_string() and "10:30" in svg.frames.tablet(None, status="10:30").to_string()
    assert svg.frames.tablet(None, "tablet-landscape").screen.width == 1180
    assert svg.frames.tablet(None, radius=0).screen.get("rx") in (None, 0, 0.0)
    with pytest.raises(ValueError, match="tablet screen"):
        svg.frames.tablet(None, (100, 100), radius=80)
    with pytest.raises(ValueError, match="tablet screen"):
        svg.frames.tablet(None, (0, 100))


def test_the_tablet_fits_its_content_to_the_screen() -> None:
    content = svg.rect(0, 0, 410, 590)
    frame = svg.frames.tablet(content)
    assert frame.display is content and content.parent is not None
    assert content.parent.bbox == pytest.approx(svg.BBox(TABLET_BEZEL, TABLET_BEZEL, 820, 1180))


def test_the_laptop_lid_sits_on_a_wider_base() -> None:
    frame = svg.frames.laptop(None)
    assert frame.screen.bbox == svg.BBox(LAPTOP_BEZEL["side"], LAPTOP_BEZEL["top"], 1440, 900)
    box = frame.bbox
    assert box is not None
    lid = 1440 + 2 * LAPTOP_BEZEL["side"]
    assert box.x < 0 and box.right > lid
    assert box.bottom > 900 + LAPTOP_BEZEL["top"] + LAPTOP_BEZEL["bottom"]
    with pytest.raises(ValueError, match="laptop screen"):
        svg.frames.laptop(None, (10, 10), radius=6)


def test_a_browser_fits_on_a_laptop_screen() -> None:
    page = svg.frames.browser(None, (1440, 806))
    frame = svg.frames.laptop(page, fit="fill")
    assert frame.display is page and page.parent is not None
    assert page.parent.bbox == pytest.approx(frame.screen.bbox)


def test_dark_devices_use_the_dark_roles() -> None:
    for make in (svg.frames.tablet, svg.frames.laptop):
        used = {name.removeprefix("role-").replace("-", ".") for node in make(None, dark=True).iter()
                for name in node.classes if name.startswith("role-")}
        assert used and not {name for name in used if name != "frame.camera" and not name.endswith(".dark")}


def test_device_frames_reopen_from_a_file() -> None:
    doc = svg.Document(2400, 1300)
    doc.add(svg.frames.tablet(svg.rect(0, 0, 820, 1180, fill="teal")))
    doc.add(svg.frames.laptop(svg.rect(0, 0, 1440, 900, fill="navy"))).translate(900, 0)
    opened = svg.Document.from_string(doc.to_string())
    frames = [node for node in opened.root.iter() if isinstance(node, svg.frames.DeviceFrame)]
    assert [type(frame.display).__name__ for frame in frames] == ["Rect", "Rect"]
