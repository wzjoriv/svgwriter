"""Helpers shared by the chart tests."""

from __future__ import annotations

import svgwriter as svg


def texts(element: svg.Element) -> list[str]:
    """The text of every ``<text>`` in *element*, in drawing order."""
    return [text.text_content for text in element.find_all("text")]
