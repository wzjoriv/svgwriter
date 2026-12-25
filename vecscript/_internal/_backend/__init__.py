"""
The drawing backend: the skia-shaped namespace that geometry, text and raster code draws through.

Modules bind it with ``sk = lazy_backend(globals(), "raster output")`` (``import skia as sk`` under
``TYPE_CHECKING``) and write ``sk.Path()``, ``sk.Surface(...)`` as with skia itself. The backend is chosen on the
first attribute read: skia when it imports, else CanvasKit in the browser. Only the names in :data:`NAMES` are used,
so a backend provides those.
"""

from __future__ import annotations

from ._names import NAMES
from ._proxy import lazy_backend
from ._registry import (
    BACKENDS,
    Backend,
    active,
    backend_instance,
    on_switch,
    refuse,
    require,
    select,
    supports,
)

__all__ = [
    "BACKENDS",
    "NAMES",
    "Backend",
    "active",
    "backend_instance",
    "lazy_backend",
    "on_switch",
    "refuse",
    "require",
    "select",
    "supports",
]
