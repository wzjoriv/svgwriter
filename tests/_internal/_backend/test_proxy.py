from __future__ import annotations

import sys

import pytest

from svgwriter._internal._backend import active, lazy_backend, select

pytestmark = pytest.mark.usefixtures("fresh")


def test_a_resolved_backend_is_bound_directly() -> None:
    import skia

    active("drawing")
    assert lazy_backend({}, "drawing") is skia


def test_loaded_skia_is_bound_directly_before_any_resolution() -> None:
    import skia

    assert lazy_backend({}, "drawing") is skia


def test_the_stand_in_rebinds_the_module_on_first_read(monkeypatch: pytest.MonkeyPatch) -> None:
    import skia

    monkeypatch.delitem(sys.modules, "skia")
    space: dict[str, object] = {}
    space["sk"] = lazy_backend(space, "drawing")
    assert "chosen on first use" in repr(space["sk"])
    monkeypatch.setitem(sys.modules, "skia", skia)
    assert space["sk"].Path is skia.Path  # type: ignore[attr-defined]
    assert space["sk"] is skia


def test_selecting_a_backend_rebinds_bound_modules() -> None:
    import skia

    space: dict[str, object] = {}
    space["sk"] = lazy_backend(space, "raster output")
    assert space["sk"] is skia
    select("canvaskit")
    with pytest.raises(ImportError, match="^raster output needs skia .*CanvasKit stands in once it is loaded$"):
        space["sk"].Path  # type: ignore[attr-defined]  # noqa: B018
    select(None)
    assert space["sk"].Path is skia.Path  # type: ignore[attr-defined]


def test_canvaskit_binds_a_view_naming_each_module_action(canvaskit: object) -> None:
    first: dict[str, object] = {}
    second: dict[str, object] = {}
    first["sk"] = lazy_backend(first, "PDF export")
    second["sk"] = lazy_backend(second, "raster output")
    first["sk"].Path  # type: ignore[attr-defined]  # noqa: B018
    with pytest.raises(ImportError, match="^raster output needs skia's ImageFilters"):
        second["sk"].ImageFilters  # type: ignore[attr-defined]  # noqa: B018
    with pytest.raises(ImportError, match="^PDF export needs skia's PDF"):
        first["sk"].PDF  # type: ignore[attr-defined]  # noqa: B018
