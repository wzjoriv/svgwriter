"""Device mockups: the tablet and the laptop size to their screens, draw their parts and reopen."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.library.mockups._constants import LAPTOP_BEZEL, TABLET_BEZEL


def test_the_tablet_has_an_even_bezel_around_its_default_screen() -> None:
    frame = svg.mockups.Tablet(None)
    assert frame.screen.bbox == svg.BBox(TABLET_BEZEL, TABLET_BEZEL, 820, 1180)
    assert frame.bbox == svg.BBox(0, 0, 820 + 2 * TABLET_BEZEL, 1180 + 2 * TABLET_BEZEL)
    assert frame.screen.rx == pytest.approx(0.03 * 820)
    assert "9:41" in frame.to_string()


def test_the_tablet_options_change_what_is_drawn() -> None:
    plain = svg.mockups.Tablet(None, status=False)
    assert "9:41" not in plain.to_string() and "10:30" in svg.mockups.Tablet(None, status="10:30").to_string()
    assert svg.mockups.Tablet(None, "tablet-landscape").screen.width == 1180
    assert svg.mockups.Tablet(None, corner_radius=0).screen.get("rx") in (None, 0, 0.0)
    with pytest.raises(ValueError, match="tablet screen"):
        svg.mockups.Tablet(None, (100, 100), corner_radius=80)
    with pytest.raises(ValueError, match="tablet screen"):
        svg.mockups.Tablet(None, (0, 100))


def test_the_tablet_fits_its_content_to_the_screen() -> None:
    content = svg.rect(0, 0, 410, 590)
    frame = svg.mockups.Tablet(content)
    assert frame.content is content and content.parent is not None
    assert content.parent.bbox == pytest.approx(svg.BBox(TABLET_BEZEL, TABLET_BEZEL, 820, 1180))


def test_the_laptop_lid_sits_on_a_wider_base() -> None:
    frame = svg.mockups.Laptop(None)
    assert frame.screen.bbox == svg.BBox(LAPTOP_BEZEL["side"], LAPTOP_BEZEL["top"], 1440, 900)
    box = frame.bbox
    assert box is not None
    lid = 1440 + 2 * LAPTOP_BEZEL["side"]
    assert box.x < 0 and box.right > lid
    assert box.bottom > 900 + LAPTOP_BEZEL["top"] + LAPTOP_BEZEL["bottom"]
    with pytest.raises(ValueError, match="laptop screen"):
        svg.mockups.Laptop(None, (10, 10), corner_radius=6)


def test_a_browser_fits_on_a_laptop_screen() -> None:
    page = svg.mockups.Browser(None, (1440, 806))
    frame = svg.mockups.Laptop(page, fit="fill")
    assert frame.content is page and page.parent is not None
    assert page.parent.bbox == pytest.approx(frame.screen.bbox)


def test_device_mockups_reopen_from_a_file() -> None:
    doc = svg.Document(2400, 1300)
    doc.add(svg.mockups.Tablet(svg.rect(0, 0, 820, 1180, fill="teal")))
    doc.add(svg.mockups.Laptop(svg.rect(0, 0, 1440, 900, fill="navy"))).translate(900, 0)
    opened = svg.Document.from_string(doc.to_string())
    frames = [node for node in opened.root.iter() if isinstance(node, svg.mockups.Mockup)]
    assert [type(frame.content).__name__ for frame in frames] == ["Rect", "Rect"]
