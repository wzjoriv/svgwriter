from __future__ import annotations

import functools
import importlib
import io
import os
import pkgutil
import sys
import types
import xml.etree.ElementTree as ET
from collections.abc import Callable
from importlib import metadata
from pathlib import Path
from typing import Any

import pytest

os.environ.setdefault("MPLBACKEND", "Agg")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import vecscript as vs  # noqa: E402
from vecscript.model.elements import Element  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"
FONT_EM = 1000

REQUIRED_ARGS: dict[str, Callable[[], Element]] = {
    "hkern": lambda: vs.elements.HKern(-10, u1="A", u2="V"),
    "vkern": lambda: vs.elements.VKern(5, g1="a", g2="b"),
    "color-profile": lambda: vs.elements.ColorProfile("sRGB", href="srgb.icc"),
    "rect": lambda: vs.Rect(0, 0, 1, 1),
    "circle": lambda: vs.Circle(0, 0, 1),
    "ellipse": lambda: vs.Ellipse(0, 0, 1, 1),
}


def make(tag: str) -> Element:
    """Default instance of the element registered for *tag*."""
    factory = REQUIRED_ARGS.get(tag)
    return factory() if factory else vs.Element.lookup(tag)()  # type: ignore[misc]


def wellformed(text: str) -> ET.Element:
    """Parse with ``xml.etree`` (raises on malformed output)."""
    return ET.fromstring(text)


def roundtrip(element: Element, **options: object) -> tuple[str, str]:
    first = element.to_string(**options)
    second = vs.io.parse(first).to_string(**options)
    return first, second


def box_font(family: str) -> bytes:
    """A one-glyph TrueType font: 'A' is a 600 x 700 box."""
    builder = pytest.importorskip("fontTools.fontBuilder")
    pens = pytest.importorskip("fontTools.pens.ttGlyphPen")
    fb = builder.FontBuilder(FONT_EM, isTTF=True)
    fb.setupGlyphOrder([".notdef", "A"])
    fb.setupCharacterMap({ord("A"): "A"})
    pen = pens.TTGlyphPen(None)
    pen.moveTo((0, 0))
    pen.lineTo((0, 700))
    pen.lineTo((600, 700))
    pen.lineTo((600, 0))
    pen.closePath()
    fb.setupGlyf({".notdef": pens.TTGlyphPen(None).glyph(), "A": pen.glyph()})
    fb.setupHorizontalMetrics({".notdef": (500, 0), "A": (700, 0)})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": family, "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()
    buffer = io.BytesIO()
    fb.save(buffer)
    return buffer.getvalue()


@functools.cache
def public_modules() -> tuple[types.ModuleType, ...]:
    """``vecscript`` and every module under it with no private part in its path, found by walking the package.

    Tests that check every public module use this instead of a written list, so moving a module needs no edit.
    """
    names = [info.name for info in pkgutil.walk_packages(vs.__path__, "vecscript.")
             if not any(part.startswith("_") for part in info.name.split(".")[1:])]
    return (vs, *(importlib.import_module(name) for name in names))


ALL_TAGS = sorted(vs.Element.registered())


@pytest.fixture
def entry_point(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Callable[..., None]:
    """Offer one plugin to *registry* as an entry point, the way an installed package would.

    ``entry_point(registry, name, entry)`` serves the object *entry*; ``entry_point(registry, name,
    source="...", attr="plugin")`` writes *source* as a module in ``tmp_path`` and serves its *attr*.
    The registry loads its plugins again on its next lookup.
    """

    def install(registry: Any, name: str, entry: object = None, *, source: str | None = None, attr: str = "entry") -> None:
        module_name = "vecscript_zz_" + "".join(char if char.isalnum() else "_" for char in name)
        if source is None:
            module = types.ModuleType(module_name)
            setattr(module, attr, entry)
            monkeypatch.setitem(sys.modules, module_name, module)
        else:
            (tmp_path / f"{module_name}.py").write_text(source, encoding="utf-8")
            monkeypatch.syspath_prepend(str(tmp_path))
        point = metadata.EntryPoint(name, f"{module_name}:{attr}", registry.group)
        monkeypatch.setattr(metadata, "entry_points", lambda group: [point] if group == registry.group else [])
        monkeypatch.setattr(registry, "_plugins_loaded", False)

    return install


@pytest.fixture(params=ALL_TAGS)
def any_tag(request: pytest.FixtureRequest) -> str:
    return request.param


@pytest.fixture(scope="session")
def cmyk_press() -> bytes:
    """A CMYK printing profile with a narrower gamut than sRGB, generated offline.

    Its inks print each color at 60% of the sRGB saturation, so vivid sRGB colors are out of
    gamut while grays, black and white are not.
    """
    import numpy as np
    from lcms2 import Profile, spaces
    from lcms2.spaces._cmyk import CMYKSpace

    saturation = 0.6

    class Press(CMYKSpace):
        name = "vecscript-test-press"

        def to_xyz(self, cmyk: np.ndarray) -> np.ndarray:
            ink = np.asarray(cmyk, dtype=np.float64) / 100.0
            rgb = np.stack([(1.0 - ink[..., i]) * (1.0 - ink[..., 3]) for i in range(3)], axis=-1)
            gray = rgb.mean(axis=-1, keepdims=True)
            return spaces.srgb.to_xyz(gray + saturation * (rgb - gray))

        def from_xyz(self, xyz: np.ndarray) -> np.ndarray:
            rgb = spaces.srgb.from_xyz(xyz)
            gray = rgb.mean(axis=-1, keepdims=True)
            return super().from_xyz(spaces.srgb.to_xyz(np.clip(gray + (rgb - gray) / saturation, 0.0, 1.0)))

    return Profile.from_space(Press()).to_bytes()


@pytest.fixture(autouse=True, scope="session")
def _private_video_cache(tmp_path_factory: pytest.TempPathFactory) -> object:
    """Keep the videos tests render out of the user's video cache."""
    os.environ["VECSCRIPT_VIDEO_CACHE"] = str(tmp_path_factory.mktemp("video-cache"))
    yield
    os.environ.pop("VECSCRIPT_VIDEO_CACHE", None)


@pytest.fixture(autouse=True)
def _restore_registries() -> object:
    """Undo registrations a test or a docs example makes, so names never leak into later tests."""
    from vecscript._internal._registry import REGISTRIES

    saved = [(registry, registry.state()) for registry in list(REGISTRIES)]
    yield
    for registry, state in saved:
        registry.restore(state)


@pytest.fixture
def pyodide(monkeypatch: pytest.MonkeyPatch) -> object:
    """Pyodide as vecscript sees it, on CPython: fake ``js`` and ``pyodide.ffi`` (``tests/_internal/_platform/browser.py``)."""
    from vecscript._internal._platform import _system

    from ._internal._platform.browser import enter

    yield enter(monkeypatch)
    _system.system.cache_clear()


@pytest.fixture(autouse=True)
def _no_browser(monkeypatch: pytest.MonkeyPatch) -> object:
    """Keep ``show()`` and ``explore`` from opening a real browser or window: the live tab is a quiet one."""
    import webbrowser

    from vecscript.tools.show import _show, _tab

    opened: list[str] = []
    monkeypatch.setenv("VECSCRIPT_HEADLESS", "1")
    quiet = _tab.LiveTab(port=0, opener=lambda url: opened.append(url) or True, announce=lambda text: None,
                         reconnect=0, at_exit=False)
    monkeypatch.setattr(_tab, "_TAB", quiet)
    monkeypatch.setattr(webbrowser, "open", lambda *args, **kwargs: pytest.fail("a test opened a browser"))
    monkeypatch.setattr(_show, "_window", lambda document: opened.append("window"))
    yield opened
    quiet.close()


def missing_tools(names: tuple[str, ...]) -> str | None:
    """Why a test needing the programs *names* cannot run here, or None when vecscript finds them all."""
    from vecscript._internal._platform import capability_of, find_executable, install_hint

    absent = [name for name in names if not find_executable(name)]
    if not absent:
        return None
    hints = dict.fromkeys(install_hint(capability_of(name)) for name in absent)
    return f"needs {', '.join(absent)} (on PATH or VECSCRIPT_<NAME>): {'; '.join(hints)}"


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip ``ffmpeg`` and ``tool`` tests without their programs; keep each file on one worker under ``--dist loadgroup``.

    ``@pytest.mark.tool("dot")`` names the programs a test runs for real; the skip reason says how to
    install the missing ones. Module-scoped fixtures (demo builds, preset catalogs) are expensive, so tests
    without an explicit ``xdist_group`` join a group named after their module, which makes ``loadgroup``
    as safe as ``loadfile``.
    """
    import shutil

    missing = shutil.which("ffmpeg") is None
    for item in items:
        if missing and item.get_closest_marker("ffmpeg"):
            item.add_marker(pytest.mark.skip(reason="ffmpeg is not on PATH"))
        for marker in item.iter_markers("tool"):
            reason = missing_tools(marker.args)
            if reason is not None:
                item.add_marker(pytest.mark.skip(reason=reason))
                break
        if item.get_closest_marker("xdist_group") is None:
            item.add_marker(pytest.mark.xdist_group(item.nodeid.split("::", 1)[0]))
