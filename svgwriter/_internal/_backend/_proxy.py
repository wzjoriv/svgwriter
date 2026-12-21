"""
The module-level ``sk`` binding: a stand-in until the first attribute read, then the backend's namespace itself.
"""

from __future__ import annotations

import sys
from typing import Any, Final

from ._registry import _state, active
from ._skia import SKIA_MODULE

__all__ = ["BINDING", "lazy_backend", "rebind"]

BINDING: Final = "sk"
"""The global name modules bind the backend to."""

_BOUND: list[tuple[dict[str, Any], str]] = []


class _Pending:
    """Stands in for the backend in one module's globals until the first attribute read."""

    __slots__ = ("_action", "_namespace")

    def __init__(self, namespace: dict[str, Any], action: str) -> None:
        self._namespace = namespace
        self._action = action

    def __getattr__(self, name: str) -> Any:
        loaded = active(self._action)
        self._namespace[BINDING] = loaded
        return getattr(loaded, name)

    def __repr__(self) -> str:
        return "<drawing backend, chosen on first use>"


def lazy_backend(namespace: dict[str, Any], action: str) -> Any:
    """The backend's namespace if one is in use, else a stand-in that chooses it on first use.

    After the first read the module's ``sk`` is the namespace itself (skia, with the skia backend), so later uses
    are plain global lookups. When no backend loads, the first read raises ImportError saying *action* needs skia
    and how to install it.

    Parameters
    ----------
    namespace : dict
        The ``globals()`` of the module that binds the result to ``sk``.
    action : str
        What the module draws or measures, as the error names it (``"raster output"``).

    Returns
    -------
    object
        The backend's skia-shaped namespace, or the stand-in.

    Examples
    --------
    >>> from svgwriter._internal._backend import lazy_backend
    >>> space = {}
    >>> space["sk"] = lazy_backend(space, "drawing")
    >>> space["sk"].Path().isEmpty()
    True
    >>> space["sk"].__name__
    'skia'
    """
    _BOUND.append((namespace, action))
    loaded = _state["namespace"]
    if loaded is None and _state["chosen"] is None and SKIA_MODULE in sys.modules:
        loaded = active(action)
    return loaded if loaded is not None else _Pending(namespace, action)


def rebind() -> None:
    """Point every bound module back at a stand-in, so the next read picks the newly selected backend."""
    for namespace, action in _BOUND:
        namespace[BINDING] = _Pending(namespace, action)
