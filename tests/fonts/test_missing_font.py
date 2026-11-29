from __future__ import annotations

import pytest

from svgwriter._internal._typography import _fonts


def test_hint_names_the_closest_registered_font(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_fonts.FONTS, "list", lambda: ["Robotoqx"])
    assert _fonts._font_hint(["Robotoqxx"]).startswith(" (did you mean 'Robotoqx'")
    assert _fonts._font_hint(["Qqqqqqqqqqqqqqqq"]) == ""


def test_missing_font_warning_suggests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_fonts.FONTS, "list", lambda: ["Robotoqx"])
    with pytest.warns(UserWarning, match=r"font 'Robotoqxx' not found \(did you mean 'Robotoqx'.*\); using"):
        _fonts._resolve_font("Robotoqxx", 12.25, "normal", False)
