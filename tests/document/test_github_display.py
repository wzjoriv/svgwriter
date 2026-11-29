"""Notebook display bundle: SVG where GitHub's preview draws it, PNG where its sanitizer would lose part of it."""

import re

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._drawable import shows_on_github


def _github(markup: str) -> str:
    """A rough model of GitHub's notebook sanitizer: filters emptied, ``data:`` hrefs dropped."""
    markup = re.sub(r"<filter([^>]*)>.*?</filter>", r"<filter\1></filter>", markup, flags=re.S)
    return re.sub(r"""\s(?:xlink:)?href=["']data:[^"']*["']""", "", markup)


def _plain() -> svg.Document:
    doc = svg.Document(width=40, height=20)
    doc.rect(0, 0, 40, 20, fill=svg.LinearGradient.horizontal("red", "white"))
    return doc


def test_plain_drawing_shows_as_svg_and_survives_sanitizing():
    markup = _plain()._repr_svg_()
    assert markup and _github(markup) == markup
    assert _plain()._repr_html_()


def test_embedded_raster_shows_as_png():
    doc = svg.Document(width=4, height=4)
    doc += svg.Image(np.zeros((4, 4, 4), dtype=np.float32), 0, 0, 4, 4)
    assert 'href="data:' in doc.to_string()
    assert doc._repr_svg_() is None and doc._repr_html_() is None
    assert doc._repr_png_().startswith(b"\x89PNG")


@pytest.mark.parametrize("name", svg.filters.__all__)
def test_every_filter_preset_falls_back_to_png(name):
    doc = _plain()
    doc[0].filter = getattr(svg.filters, name)()
    markup = doc.to_string()
    assert not shows_on_github(markup)  # GitHub empties the filter: the drawing would show unfiltered
    assert "<filter" in markup and "<fe" not in _github(markup)
    assert doc._repr_svg_() is None and doc._repr_png_()


def test_element_with_filter_falls_back_to_png():
    circle = svg.circle(5, 5, 5)
    circle.filter = svg.filters.long_shadow()
    assert circle._repr_svg_() is None and circle._repr_png_()
