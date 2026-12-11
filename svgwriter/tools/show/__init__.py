"""Look at drawings now: inline in notebooks, in one live browser tab from scripts, or in a window.

:func:`show` is ``svg.show``, and ``doc.show()`` / ``element.show()`` call it. Scripts share one
:class:`LiveTab` per process, which ``svg.explore`` also uses for its controls outside notebooks.

Example
-------
>>> import svgwriter as svg
>>> shown = []
>>> svg.show(svg.circle(10, 10, 8), viewer=shown.append)
>>> shown[0].root[0].tag
'circle'
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ._show import show

if TYPE_CHECKING:
    from ._tab import BrowserBackend, LiveTab, tab

__all__ = ["BrowserBackend", "LiveTab", "show", "tab"]


def __getattr__(name: str) -> Any:
    if name in ("BrowserBackend", "LiveTab", "tab"):
        from . import _tab

        return getattr(_tab, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
