"""
The CanvasKit backend in the browser. Its entry is in place so selection finds it; drawing through it comes later.
"""

from __future__ import annotations

import sys
from typing import Final, NoReturn

from ._registry import Backend

__all__ = ["CANVASKIT", "CANVASKIT_PENDING", "canvaskit_loaded"]

BROWSER_PLATFORM: Final = "emscripten"
CANVASKIT_PENDING: Final = "drawing through CanvasKit is not supported yet in this version of svgwriter"


def canvaskit_loaded() -> bool:
    """Whether this is Pyodide with ``CanvasKit`` loaded on the JavaScript side."""
    browser = sys.modules.get("js") if sys.platform == BROWSER_PLATFORM else None
    return getattr(browser, "CanvasKit", None) is not None


def _load(action: str) -> NoReturn:
    """Raise the "needs skia" error naming *action*, saying CanvasKit cannot stand in yet."""
    from .._platform import missing

    raise ImportError(f"{missing('skia', action)}; {CANVASKIT_PENDING}")


CANVASKIT: Final = Backend("canvaskit", _load, canvaskit_loaded, frozenset())
