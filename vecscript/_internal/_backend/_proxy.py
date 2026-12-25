"""
The module-level ``sk`` binding: a stand-in until the first attribute read, then the backend's namespace itself.
"""

from __future__ import annotations

import sys
from typing import Any, Final

from ._registry import BACKENDS, _state, active
from ._skia import SKIA_MODULE

__all__ = ["BINDING", "lazy_backend", "rebind"]

BINDING: Final = "sk"
"""The global name modules bind the backend to."""
FOR_ACTION: Final = "for_action"
"""The namespace method giving a view whose errors name the module's action."""

_BOUND: list[tuple[dict[str, Any], str]] = []


def _for_action(namespace: Any, action: str) -> Any:
    """*namespace* as one module binds it: a backend with per-module errors gives a view naming *action*."""
    view = getattr(namespace, FOR_ACTION, None)
    return namespace if view is None else view(action)


class _Pending:
    """Stands in for the backend in one module's globals until the first attribute read."""

    __slots__ = ("_action", "_namespace")

    def __init__(self, namespace: dict[str, Any], action: str) -> None:
        self._namespace = namespace
        self._action = action

    def __getattr__(self, name: str) -> Any:
        loaded = _for_action(active(self._action), self._action)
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
    >>> from vecscript._internal._backend import lazy_backend
    >>> space = {}
    >>> space["sk"] = lazy_backend(space, "drawing")
    >>> space["sk"].Path().isEmpty()
    True
    >>> space["sk"].__name__
    'skia'
    """
    _BOUND.append((namespace, action))
    loaded = _state["namespace"]
    if loaded is None and BACKENDS.choice() is None and sys.modules.get(SKIA_MODULE) is not None:
        loaded = active(action)
    return _for_action(loaded, action) if loaded is not None else _Pending(namespace, action)


def rebind() -> None:
    """Point every bound module back at a stand-in, so the next read picks the newly selected backend."""
    for namespace, action in _BOUND:
        namespace[BINDING] = _Pending(namespace, action)
