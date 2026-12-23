from __future__ import annotations

from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"


@pytest.fixture
def page(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return pytest.importorskip("svgwriter_tools._theme_keys")


def test_theme_key_reference_is_current(page) -> None:
    assert page.check() == [], "run: python scripts/dev.py svgwriter theme-keys write"


def test_reference_lists_component_keys(page) -> None:
    text = page.render()
    assert "dimensions.code.padding" in text and "dimensions.chart.bar.radius" in text
