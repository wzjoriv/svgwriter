from __future__ import annotations

import sys
import types

import pytest

from svgwriter._internal._backend import BACKENDS, active, select
from svgwriter.errors import UnknownNameError

pytestmark = pytest.mark.usefixtures("fresh")


def test_skia_and_canvaskit_are_built_in() -> None:
    assert {"skia", "canvaskit"} <= set(BACKENDS.list())
    assert "pdf" in BACKENDS.get("skia").features
    assert not BACKENDS.get("canvaskit").features


def test_automatic_selection_picks_skia_and_caches_it() -> None:
    import skia

    assert active("drawing") is skia
    assert active("another action") is skia


def test_canvaskit_is_not_tried_outside_the_browser() -> None:
    assert not BACKENDS.get("canvaskit").usable()


def test_selecting_canvaskit_explains_it_is_not_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    select("canvaskit")
    with pytest.raises(ImportError, match=r"^raster output needs skia .*CanvasKit is not supported yet"):
        active("raster output")


def test_an_unknown_backend_names_the_closest(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(UnknownNameError, match="skia"):
        select("skai")


def test_without_skia_in_the_browser_canvaskit_is_tried(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "skia", None)
    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setitem(sys.modules, "js", types.SimpleNamespace(CanvasKit=object()))
    assert BACKENDS.get("canvaskit").usable()
    with pytest.raises(ImportError, match=r"^path geometry needs skia .*CanvasKit is not supported yet"):
        active("path geometry")


def test_without_skia_elsewhere_the_error_names_the_install(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "skia", None)
    with pytest.raises(ImportError, match=r"^measuring text needs skia .*pip install skia-python") as caught:
        active("measuring text")
    assert isinstance(caught.value.__cause__, ImportError)


def test_a_failed_resolution_is_not_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    import skia

    with monkeypatch.context() as blocked:
        blocked.setitem(sys.modules, "skia", None)
        with pytest.raises(ImportError):
            active("drawing")
    assert active("drawing") is skia
