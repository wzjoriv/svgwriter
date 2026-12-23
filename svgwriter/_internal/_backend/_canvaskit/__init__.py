"""
The CanvasKit backend in the browser: skia-python's geometry, paint, pixel and text names over CanvasKit, loaded
once with :func:`load`, which the first drawing in the browser calls itself where it can wait (JavaScript Promise
Integration) and the asynchronous saves await (:func:`load_if_needed`).

Paths, paints and pixels are kept in Python and handed to CanvasKit to compute (booleans, bounds, measuring,
stroking), draw, encode and decode through an :class:`Adapter`, so a stand-in adapter runs the same code without a
browser. Text reads fonts registered with ``svg.registry.font``, as the browser has none installed. Image filter
graphs run on float pixels in numpy. The other skia names (PDF, SVG and their streams) raise an ImportError saying
they are not supported through CanvasKit yet.
"""

from __future__ import annotations

import importlib
import importlib.util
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
    "load_if_needed",
]

BROWSER_PLATFORM: Final = "emscripten"
CANVASKIT_VERSION: Final = "0.42.0"
"""The ``canvaskit-wasm`` release this svgwriter is tested with."""
CANVASKIT_URL: Final = f"https://cdn.jsdelivr.net/npm/canvaskit-wasm@{CANVASKIT_VERSION}/bin/full/"
"""Where :func:`load` fetches CanvasKit from: the ``full`` build, which also encodes JPEG and WebP."""
CANVASKIT_SCRIPT: Final = "canvaskit.js"
SCRIPT_RESULT: Final = "\nreturn CanvasKitInit;"
LOAD_INSTEAD: Final = ("await doc.save_async(path) (or another asynchronous save), which fetches it first; drawing "
                       "works synchronously from then on")
"""What to do where synchronous drawing cannot fetch CanvasKit itself."""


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
    """The namespace over the attached CanvasKit, fetching it in the browser where synchronous code can wait.

    Raises ImportError naming *action* when CanvasKit is not there: outside the browser the "needs skia" error, in
    a browser where Python cannot wait the asynchronous call that fetches it.
    """
    if not installed() and (found := _browser_canvaskit()) is not None:
        attach(found)
    if not installed() and sys.platform == BROWSER_PLATFORM:
        from ..._platform import wait

        wait(load, f"{action} in the browser draws through {CANVASKIT_TITLE}, and fetching it", LOAD_INSTEAD,
             ImportError)
    if not installed():
        from ..._platform import missing

        raise ImportError(f"{missing('skia', action)}; in the browser {CANVASKIT_TITLE} stands in once it is loaded")
    from ._namespace import CanvasKitNamespace

    return CanvasKitNamespace(action)


def _usable() -> bool:
    """Whether automatic selection may try CanvasKit: in the browser, where it is fetched on first use."""
    return sys.platform == BROWSER_PLATFORM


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


async def load_if_needed() -> None:
    """In the browser, :func:`load` CanvasKit unless it is attached or on the page; elsewhere nothing.

    The asynchronous saves await this before drawing, so they work in a browser where synchronous Python cannot
    wait for the fetch.

    Examples
    --------
    >>> import asyncio
    >>> from svgwriter._internal._backend._canvaskit import load_if_needed
    >>> asyncio.run(load_if_needed())
    """
    if canvaskit_loaded():
        return
    if sys.platform == BROWSER_PLATFORM and importlib.util.find_spec("skia") is None:
        await load()


CANVASKIT_FEATURES: Final = frozenset({"jpeg", "webp"})
"""What the full CanvasKit build can do beyond the shared names: encode JPEG and WebP."""
CANVASKIT: Final = Backend("canvaskit", _load, _usable, CANVASKIT_FEATURES, CANVASKIT_TITLE)
