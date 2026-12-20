"""One-slide PowerPoint decks the reader and text tests build around a shape."""

from __future__ import annotations

import io
from collections.abc import Callable
from typing import Any

import pytest


def deck_bytes(build: Callable[[Any], None]) -> bytes:
    """A deck with one blank slide, handed to *build* before it is saved."""
    pptx = pytest.importorskip("pptx")
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    build(slide)
    buffer = io.BytesIO()
    deck.save(buffer)
    return buffer.getvalue()
