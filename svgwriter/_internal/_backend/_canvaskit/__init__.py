"""
The CanvasKit backend in the browser: skia-python's geometry, paint, pixel and text names over CanvasKit, loaded
once with :func:`load`.

Paths, paints and pixels are kept in Python and handed to CanvasKit to compute (booleans, bounds, measuring,
stroking), draw, encode and decode through an :class:`Adapter`, so a stand-in adapter runs the same code without a
browser. Text reads fonts registered with ``svg.registry.font``, as the browser has none installed. Image filter
graphs run on float pixels in numpy. The other skia names (PDF, SVG and their streams) raise an ImportError saying
they are not supported through CanvasKit yet.
"""

from __future__ import annotations

import importlib
import sys
from typing import Any, Final

from .._registry import Backend
from ._adapter import Adapter
from ._support import CANVASKIT_TITLE, FFI_MODULE, JS_MODULE, install, installed

__all__ = [
    "CANVASKIT",
    "CANVASKIT_FEATURES",
    "CANVASKIT_URL",
    "CANVASKIT_VERSION",
    "Adapter",
    "attach",
    "canvaskit_loaded",
    "install",
    "load",
]

BROWSER_PLATFORM: Final = "emscripten"
CANVASKIT_VERSION: Final = "0.42.0"
"""The ``canvaskit-wasm`` release this svgwriter is tested with."""
CANVASKIT_URL: Final = f"https://cdn.jsdelivr.net/npm/canvaskit-wasm@{CANVASKIT_VERSION}/bin/full/"
"""Where :func:`load` fetches CanvasKit from: the ``full`` build, which also encodes JPEG and WebP."""
CANVASKIT_SCRIPT: Final = "canvaskit.js"
SCRIPT_RESULT: Final = "\nreturn CanvasKitInit;"


def attach(canvaskit: Any) -> None:
    """Draw through *canvaskit*, the object ``CanvasKitInit()`` resolved to.

    Parameters
    ----------
    canvaskit : JsProxy
        The loaded CanvasKit module.

    Examples
    --------
    >>> from svgwriter._internal._backend._canvaskit import attach
    >>> callable(attach)
    True
    """
    from ._js import JsAdapter

    install(JsAdapter(canvaskit))


def _browser_canvaskit() -> Any:
    """``globalThis.CanvasKit`` in Pyodide, or None."""
    browser = sys.modules.get(JS_MODULE) if sys.platform == BROWSER_PLATFORM else None
    return getattr(browser, "CanvasKit", None)


def canvaskit_loaded() -> bool:
    """Whether this is Pyodide with CanvasKit attached or set as ``globalThis.CanvasKit``.

    Examples
    --------
    >>> from svgwriter._internal._backend._canvaskit import canvaskit_loaded
    >>> canvaskit_loaded()
    False
    """
    return sys.platform == BROWSER_PLATFORM and (installed() or _browser_canvaskit() is not None)


def _load(action: str) -> Any:
    """The namespace over the attached CanvasKit, or the "needs skia" error naming *action*."""
    if not installed() and (found := _browser_canvaskit()) is not None:
        attach(found)
    if not installed():
        from ..._platform import missing

        raise ImportError(f"{missing('skia', action)}; in the browser {CANVASKIT_TITLE} stands in once it is loaded")
    from ._namespace import CanvasKitNamespace

    return CanvasKitNamespace(action)


async def load(url: str | None = None) -> None:
    """Fetch CanvasKit and draw through it; only this step is asynchronous, drawing afterward is not.

    Parameters
    ----------
    url : str, optional
        The folder holding ``canvaskit.js`` and ``canvaskit.wasm``, ending in ``/``. Defaults to None, the pinned
        ``full`` build on jsDelivr (:data:`CANVASKIT_URL`); pass your own to self-host it.

    Raises
    ------
    OSError
        If ``canvaskit.js`` cannot be fetched.

    Examples
    --------
    >>> from svgwriter._internal._backend._canvaskit import load
    >>> callable(load)
    True
    """
    js, ffi = importlib.import_module(JS_MODULE), importlib.import_module(FFI_MODULE)
    folder = url or CANVASKIT_URL
    response = await js.fetch(folder + CANVASKIT_SCRIPT)
    if not response.ok:
        raise OSError(f"could not fetch {folder + CANVASKIT_SCRIPT}: HTTP {response.status}")
    initialize = js.Function.new((await response.text()) + SCRIPT_RESULT)()
    locate = ffi.create_proxy(lambda name, *_: folder + name)
    try:
        attach(await initialize(ffi.to_js({"locateFile": locate}, dict_converter=js.Object.fromEntries)))
    finally:
        locate.destroy()


CANVASKIT_FEATURES: Final = frozenset({"jpeg", "webp"})
"""What the full CanvasKit build can do beyond the shared names: encode JPEG and WebP."""
CANVASKIT: Final = Backend("canvaskit", _load, canvaskit_loaded, CANVASKIT_FEATURES, CANVASKIT_TITLE)
