"""The open-license emoji font: downloaded once, checked, cached, and used where no vector emoji font is installed."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import svgwriter as svg
from svgwriter._internal._typography import _emoji_font, _fonts
from svgwriter._internal._typography._color_constants import EMOJI_FONT_URL
from svgwriter.library.fonts import _emoji

from . import _color_fonts as fonts

pytest.importorskip("fontTools")

FAMILY = "Test Fallback Emoji"


@pytest.fixture
def served(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """A built COLRv1 font stands in for the pinned download; the cache is a temporary folder."""
    data = fonts.colrv1()
    fetched: list[str] = []

    def fetch(url: str) -> bytes:
        fetched.append(url)
        return data

    monkeypatch.setattr(_emoji_font, "_fetch", fetch)
    monkeypatch.setattr(_emoji_font, "emoji_font_path", lambda: tmp_path / "fonts" / "emoji.ttf")
    monkeypatch.setattr(_emoji_font, "EMOJI_FONT_SHA256", hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(_emoji_font, "EMOJI_FONT_SIZE", len(data))
    monkeypatch.setattr(_emoji_font, "EMOJI_FONT_FAMILY", FAMILY)
    _emoji_font.forget()
    yield fetched
    _emoji_font.forget()
    if FAMILY in svg.registry.font.list():
        svg.registry.font.unregister(FAMILY)


def test_download_once_into_the_cache(served: list[str]) -> None:
    assert _emoji_font.cached_emoji_font() is None
    path = _emoji_font.download_emoji_font()
    assert path.is_file() and _emoji_font.cached_emoji_font() == path
    assert _emoji_font.download_emoji_font() == path
    assert served == [EMOJI_FONT_URL]


def test_a_different_file_is_not_kept(served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_emoji_font, "EMOJI_FONT_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="SHA-256"):
        _emoji_font.download_emoji_font()
    assert not _emoji_font.emoji_font_path().exists()


def test_offline_names_the_address_and_the_place(served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    def offline(url: str) -> bytes:
        raise OSError("no network")

    monkeypatch.setattr(_emoji_font, "_fetch", offline)
    with pytest.raises(OSError, match="no network") as caught:
        _emoji_font.download_emoji_font()
    assert EMOJI_FONT_URL in str(caught.value) and str(_emoji_font.emoji_font_path()) in str(caught.value)


def test_typeface_without_download(served: list[str]) -> None:
    with pytest.raises(FileNotFoundError, match="not downloaded"):
        svg.fonts.emoji_font(download=False)
    assert svg.fonts.emoji_font().name == FAMILY
    assert svg.fonts.emoji_font(download=False).name == FAMILY


def test_text_falls_back_to_the_cached_font_only(served: list[str]) -> None:
    assert _emoji_font.fallback_emoji("A", 20) is None
    _emoji_font.download_emoji_font()
    found = _emoji_font.fallback_emoji("A", 20)
    assert found is not None and found.getSize() == 20
    assert _emoji_font.fallback_emoji("\u4e00", 20) is None


def _fill(element: svg.Element) -> Any:
    paint = element.get("fill")
    assert paint is not None
    return paint


def test_emoji_uses_the_open_font_without_a_vector_one_installed(served: list[str],
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_emoji, "_installed_vector", lambda: None)
    square, inner = svg.fonts.emoji("A", size=100)
    assert square.get("fill") == "#ff0000" and _fill(inner).element.tag == "linearGradient"
    assert served == [EMOJI_FONT_URL]


def test_offline_without_any_color_font_raises(served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_emoji, "_installed_vector", lambda: None)
    monkeypatch.setattr(_fonts, "color_font", lambda typeface: False)
    monkeypatch.setattr(_emoji_font, "_fetch", lambda url: (_ for _ in ()).throw(OSError("offline")))
    with pytest.raises(OSError, match="no color emoji font is installed"):
        svg.fonts.emoji("A")


def test_offline_with_a_bitmap_font_warns_and_uses_it(served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_emoji, "_installed_vector", lambda: None)
    monkeypatch.setattr(_fonts, "color_font", lambda typeface: True)
    monkeypatch.setattr(_emoji_font, "_fetch", lambda url: (_ for _ in ()).throw(OSError("offline")))
    with pytest.warns(UserWarning, match="draws bitmaps"):
        assert _emoji._default_family() == _fonts.font_for("\U0001f600", "sans-serif", 64).getTypeface().getFamilyName()


@pytest.mark.skipif(_emoji_font.cached_emoji_font() is None,
                    reason="the open-license emoji font is not downloaded (svg.fonts.emoji_font() fetches it)")
def test_noto_draws_fox_as_layers() -> None:
    noto = svg.fonts.emoji_font(download=False)
    fox = svg.fonts.emoji("\U0001f98a", font=noto)
    assert len(fox) > 5 and fox.get("aria-label") == "\U0001f98a"
    flag = svg.fonts.emoji("\U0001f1ef\U0001f1f5", font=noto)
    assert flag.get("aria-label") == "\U0001f1ef\U0001f1f5"
