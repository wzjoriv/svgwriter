"""Ink and profile colours written as a plain fallback plus svgwriter:<paint>-ink, and read back exactly."""

import warnings

import pytest

import svgwriter as svg

lcms2 = pytest.importorskip("lcms2")

INK = svg.Color([0, 0.6, 0.9, 0], space="cmyk")


def _document() -> svg.Document:
    doc = svg.Document(10, 10)
    doc.add(svg.rect(0, 0, 1, 1, fill=svg.Color([1, 0, 0], profile=lcms2.Profile.srgb()), stroke=INK))
    return doc


def _rect(root: svg.Element) -> svg.Element:
    return next(iter(root.iter("rect")))


def test_ink_and_profile_colours_write_spec_and_profile() -> None:
    text = _document().to_string()
    assert text.count("<color-profile ") == 1
    assert 'xlink:href="data:application/vnd.iccprofile;base64,' in text
    assert 'stroke="#e57e22" svgwriter:stroke-ink="device-cmyk(0 0.6 0.9 0)"' in text
    assert 'svgwriter:fill-ink="icc-color(srgb-built-in-' in text
    assert " device-cmyk(" not in text.replace('"device-cmyk(', "")


def test_reopen_is_exact_and_rewrites_the_same() -> None:
    doc = _document()
    text = doc.to_string()
    root = svg.io.parse(text)
    rect = _rect(root)
    assert rect.attributes["stroke"] == INK
    assert rect.attributes["fill"] == _rect(doc.root).attributes["fill"]
    assert rect.attributes["fill"].space.profile is not None
    assert root.to_string() == text


def test_plain_keeps_the_fallback_alone() -> None:
    text = _document().to_string(plain=True)
    assert "color-profile" not in text and "icc-color" not in text and "device-cmyk" not in text
    assert 'stroke="#e57e22"' in text


def test_style_colours_write_the_fallback() -> None:
    rect = svg.rect(0, 0, 1, 1, style={"fill": INK})
    assert 'style="fill:#e57e22"' in rect.to_string()


def test_legacy_profile_text_moves_to_ink_on_save() -> None:
    root = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#f00 icc-color(nope, 1, 0, 0)"/></svg>')
    text = root.to_string()
    assert 'fill="#f00" svgwriter:fill-ink="icc-color(nope, 1, 0, 0)"' in text
    assert _rect(svg.io.parse(text)).attributes["fill"] == "#f00 icc-color(nope, 1, 0, 0)"
    assert "icc-color" not in root.to_string(plain=True)


def test_ink_attributes_are_not_component_data() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        root = svg.io.parse(_document().to_string())
    assert not any(key.endswith("-ink") for key in _rect(root).attributes)


def test_unknown_profile_stays_text() -> None:
    root = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#f00 icc-color(nope, 1, 0, 0)"/></svg>')
    assert isinstance(_rect(root).attributes["fill"], str)


def test_str_and_to_css_use_own_space() -> None:
    assert str(INK) == INK.to_css() == "device-cmyk(0 0.6 0.9 0)"
    assert str(svg.Color("oklch(0.7 0.1 30)")).startswith("oklch(")
