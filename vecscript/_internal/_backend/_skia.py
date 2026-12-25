"""
The skia backend: skia-python itself, every object passed through unchanged.
"""

from __future__ import annotations

import importlib
from types import ModuleType
from typing import Final

from ._registry import Backend

__all__ = ["SKIA", "SKIA_FEATURES", "SKIA_MODULE"]

SKIA_MODULE: Final = "skia"
SKIA_FEATURES: Final = frozenset({"freetype", "jpeg", "pdf", "svgcanvas", "svgdom", "webp"})
"""What skia-python can do beyond the shared names."""


def _load(action: str) -> ModuleType:
    """The ``skia`` module, or the "needs skia" error naming *action*."""
    try:
        return importlib.import_module(SKIA_MODULE)
    except ImportError as error:
        from .._platform import missing

        raise missing("skia", action) from error


SKIA: Final = Backend("skia", _load, lambda: True, SKIA_FEATURES, "skia-python")
