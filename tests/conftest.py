from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

import pytest

os.environ.setdefault("MPLBACKEND", "Agg")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import svgwriter as svg  # noqa: E402
from svgwriter.model.elements import Element  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"

REQUIRED_ARGS: dict[str, Callable[[], Element]] = {
    "hkern": lambda: svg.elements.HKern(-10, u1="A", u2="V"),
    "vkern": lambda: svg.elements.VKern(5, g1="a", g2="b"),
    "color-profile": lambda: svg.elements.ColorProfile("sRGB", href="srgb.icc"),
    "rect": lambda: svg.Rect(0, 0, 1, 1),
    "circle": lambda: svg.Circle(0, 0, 1),
    "ellipse": lambda: svg.Ellipse(0, 0, 1, 1),
}


def make(tag: str) -> Element:
    """Default instance of the element registered for *tag*."""
    factory = REQUIRED_ARGS.get(tag)
    return factory() if factory else svg.Element.lookup(tag)()  # type: ignore[misc]


def wellformed(text: str) -> ET.Element:
    """Parse with ``xml.etree`` (raises on malformed output)."""
    return ET.fromstring(text)


def roundtrip(element: Element, **options: object) -> tuple[str, str]:
    first = element.to_string(**options)
    second = svg.io.parse(first).to_string(**options)
    return first, second


ALL_TAGS = sorted(svg.Element.registered())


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
        name = "svgwriter-test-press"

        def to_xyz(self, cmyk: np.ndarray) -> np.ndarray:
            ink = np.asarray(cmyk, dtype=np.float64) / 100.0
            rgb = np.stack([(1.0 - ink[..., i]) * (1.0 - ink[..., 3]) for i in range(3)], axis=-1)
            grey = rgb.mean(axis=-1, keepdims=True)
            return spaces.srgb.to_xyz(grey + saturation * (rgb - grey))

        def from_xyz(self, xyz: np.ndarray) -> np.ndarray:
            rgb = spaces.srgb.from_xyz(xyz)
            grey = rgb.mean(axis=-1, keepdims=True)
            return super().from_xyz(spaces.srgb.to_xyz(np.clip(grey + (rgb - grey) / saturation, 0.0, 1.0)))

    return Profile.from_space(Press()).to_bytes()


@pytest.fixture(autouse=True, scope="session")
def _private_video_cache(tmp_path_factory: pytest.TempPathFactory) -> object:
    """Keep the videos tests render out of the user's video cache."""
    os.environ["SVGWRITER_VIDEO_CACHE"] = str(tmp_path_factory.mktemp("video-cache"))
    yield
    os.environ.pop("SVGWRITER_VIDEO_CACHE", None)


@pytest.fixture(autouse=True)
def _restore_registries() -> object:
    """Undo registrations a test or a docs example makes, so names never leak into later tests."""
    from svgwriter._internal._registry import REGISTRIES

    saved = [(registry, registry.state()) for registry in list(REGISTRIES)]
    yield
    for registry, state in saved:
        registry.restore(state)


@pytest.fixture(autouse=True)
def _no_browser(monkeypatch: pytest.MonkeyPatch) -> object:
    """Keep ``show()`` and ``explore`` from opening a real browser or window: the live tab is a quiet one."""
    import webbrowser

    from svgwriter.tools.show import _show, _tab

    opened: list[str] = []
    monkeypatch.setenv("SVGWRITER_HEADLESS", "1")
    quiet = _tab.LiveTab(port=0, opener=lambda url: opened.append(url) or True, announce=lambda text: None,
                         reconnect=0, at_exit=False)
    monkeypatch.setattr(_tab, "_TAB", quiet)
    monkeypatch.setattr(webbrowser, "open", lambda *args, **kwargs: pytest.fail("a test opened a browser"))
    monkeypatch.setattr(_show, "_window", lambda document: opened.append("window"))
    yield opened
    quiet.close()


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip ``ffmpeg`` tests without the program; keep each file on one worker under ``--dist loadgroup``.

    Module-scoped fixtures (demo builds, preset catalogs) are expensive, so tests without an explicit
    ``xdist_group`` join a group named after their module, which makes ``loadgroup`` as safe as ``loadfile``.
    """
    import shutil

    missing = shutil.which("ffmpeg") is None
    for item in items:
        if missing and item.get_closest_marker("ffmpeg"):
            item.add_marker(pytest.mark.skip(reason="ffmpeg is not on PATH"))
        if item.get_closest_marker("xdist_group") is None:
            item.add_marker(pytest.mark.xdist_group(item.nodeid.split("::", 1)[0]))
