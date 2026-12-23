from __future__ import annotations

import asyncio
import sys
import types
from collections.abc import Iterator

import pytest

from svgwriter._internal._backend import BACKENDS, active, backend_instance, require, select
from svgwriter.errors import UnknownNameError

pytestmark = pytest.mark.usefixtures("fresh")


def test_skia_and_canvaskit_are_built_in() -> None:
    assert {"skia", "canvaskit"} <= set(BACKENDS.list())
    assert "pdf" in BACKENDS.get("skia").features
    assert BACKENDS.get("canvaskit").features == {"jpeg", "webp"}
    assert BACKENDS.get("canvaskit").title == "CanvasKit"


def test_require_passes_features_the_backend_has() -> None:
    require("pdf", "PDF export")


@pytest.mark.parametrize(("feature", "title"), [("pdf", "a PDF writer"), ("svgcanvas", "an SVG canvas"),
                                               ("svgdom", "an SVG renderer")])
def test_require_names_the_action_and_the_backend(canvaskit: object, feature: str, title: str) -> None:
    with pytest.raises(ImportError, match=rf"^export needs {title}, which is not supported through CanvasKit yet$"):
        require(feature, "export")
    with pytest.raises(ImportError, match=r"yet; do this$"):
        require(feature, "export", instead="do this")


def test_pdf_export_says_what_the_browser_writes_instead(canvaskit: object) -> None:
    import svgwriter as svg

    with pytest.raises(ImportError, match=r"^PDF export needs a PDF writer, .* CanvasKit yet; save SVG, PNG or JPEG"):
        svg.Document(10, 10).export("pdf")


def test_backend_instance_follows_the_backend_in_use(canvaskit: object) -> None:
    import skia

    assert backend_instance(active("drawing").Path(), "Path")
    assert not backend_instance(skia.Path(), "Path")
    assert not backend_instance(skia.Path(), "Picture")


def test_backend_instance_sees_skia_before_any_choice() -> None:
    import skia

    assert backend_instance(skia.Path(), "Path")
    assert not backend_instance("M0 0", "Path")


def test_automatic_selection_picks_skia_and_caches_it() -> None:
    import skia

    assert active("drawing") is skia
    assert active("another action") is skia


def test_canvaskit_is_not_tried_outside_the_browser() -> None:
    assert not BACKENDS.get("canvaskit").usable()


def test_selecting_canvaskit_before_it_loads_explains_why() -> None:
    select("canvaskit")
    with pytest.raises(ImportError, match=r"^raster output needs skia .*CanvasKit stands in once it is loaded$"):
        active("raster output")


def test_selecting_canvaskit_once_loaded_gives_its_namespace(canvaskit: object) -> None:
    namespace = active("drawing")
    assert namespace.__name__ == "canvaskit"
    assert namespace.Path().isEmpty()


def test_an_unknown_backend_names_the_closest(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(UnknownNameError, match="skia"):
        select("skai")


@pytest.fixture
def browser(monkeypatch: pytest.MonkeyPatch) -> Iterator[types.SimpleNamespace]:
    """Pyodide without skia; set ``CanvasKit`` on the yielded ``js`` module to put CanvasKit on the page."""
    from svgwriter._internal._platform._system import system

    page = types.SimpleNamespace(CanvasKit=None)
    monkeypatch.setitem(sys.modules, "skia", None)
    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setitem(sys.modules, "js", page)
    system.cache_clear()
    yield page
    monkeypatch.undo()
    system.cache_clear()


def test_without_skia_in_the_browser_canvaskit_is_tried(browser: types.SimpleNamespace) -> None:
    from svgwriter._internal._backend._canvaskit import install

    from .skia_adapter import SkiaAdapter

    assert BACKENDS.get("canvaskit").usable()
    install(SkiaAdapter())
    try:
        assert active("path geometry").__name__ == "canvaskit"
    finally:
        install(None)
        select(None)


def test_in_the_browser_canvaskit_on_the_page_is_attached(browser: types.SimpleNamespace,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    from svgwriter._internal._backend import _canvaskit

    attached: list[object] = []
    page_canvaskit = browser.CanvasKit = object()
    from .skia_adapter import SkiaAdapter

    monkeypatch.setattr(_canvaskit, "attach",
                        lambda found: (attached.append(found), _canvaskit.install(SkiaAdapter())))
    try:
        assert BACKENDS.get("canvaskit").usable()
        assert active("path geometry").__name__ == "canvaskit"
        assert attached == [page_canvaskit]
    finally:
        _canvaskit.install(None)
        select(None)


@pytest.fixture
def unloaded(pyodide: object, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """Pyodide without skia or CanvasKit, whose loader installs the skia stand-in; yields the loads made."""
    from svgwriter._internal._backend import _canvaskit

    from .skia_adapter import SkiaAdapter

    loads: list[str] = []

    async def load(url: str | None = None) -> None:
        loads.append(url or _canvaskit.CANVASKIT_URL)
        _canvaskit.install(SkiaAdapter())

    monkeypatch.setitem(sys.modules, "skia", None)
    monkeypatch.setattr(_canvaskit, "load", load)
    yield loads
    _canvaskit.install(None)
    select(None)


def test_drawing_in_the_browser_fetches_canvaskit_where_python_can_wait(pyodide, unloaded: list[str]) -> None:
    pyodide.promise_integration = True
    assert active("raster output").__name__ == "canvaskit"
    assert len(unloaded) == 1 and len(pyodide.waited) == 1
    active("raster output")
    assert len(unloaded) == 1


def test_where_python_cannot_wait_the_error_names_the_asynchronous_save(pyodide, unloaded: list[str]) -> None:
    with pytest.raises(ImportError, match=r"^raster output in the browser draws through CanvasKit, and fetching it "
                                          r"waits on the browser.*use await doc\.save_async\(path\)"):
        active("raster output")
    assert unloaded == []


def test_asynchronous_saves_fetch_canvaskit_first(pyodide, unloaded: list[str], tmp_path) -> None:
    import svgwriter as svg

    doc = svg.Document(8, 6)
    doc.rect(0, 0, 8, 6, fill="teal")
    asyncio.run(doc.save_async(tmp_path / "a.svg"))
    assert unloaded == []
    target = asyncio.run(doc.save_async(tmp_path / "a.png"))
    assert target.read_bytes()[:4] == b"\x89PNG" and len(unloaded) == 1 and not pyodide.waited
    asyncio.run(doc.save_async(tmp_path / "b.png"))
    assert len(unloaded) == 1


def test_load_if_needed_does_nothing_outside_the_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    from svgwriter._internal._backend import _canvaskit

    async def load(url: str | None = None) -> None:
        pytest.fail("fetched CanvasKit outside the browser")

    monkeypatch.setattr(_canvaskit, "load", load)
    asyncio.run(_canvaskit.load_if_needed())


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
