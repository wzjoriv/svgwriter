"""
Backends by name, and the one in use: chosen automatically on first use and cached.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from .._registry import Registry

__all__ = ["AUTOMATIC_ORDER", "BACKENDS", "Backend", "active", "select"]

AUTOMATIC_ORDER: Final = ("skia", "canvaskit")
"""The backends tried, in order, when none is selected."""


@dataclass(frozen=True)
class Backend:
    """One drawing backend: how to load its skia-shaped namespace and whether it can run here.

    Parameters
    ----------
    name : str
        The registered name (``"skia"``).
    load : callable
        ``load(action)`` returns the namespace, or raises ImportError naming *action* when it cannot.
    usable : callable
        ``usable()`` says whether automatic selection may try it on this platform.
    features : frozenset of str
        Optional abilities callers check before using them (``"pdf"``, ``"svgdom"``).

    Examples
    --------
    >>> from svgwriter._internal._backend import BACKENDS
    >>> "pdf" in BACKENDS.get("skia").features
    True
    """

    name: str
    load: Callable[[str], Any]
    usable: Callable[[], bool]
    features: frozenset[str]


def _builtin_backends() -> None:
    from ._canvaskit import CANVASKIT
    from ._skia import SKIA

    for backend in (SKIA, CANVASKIT):
        BACKENDS.register(backend)


BACKENDS: Final[Registry[Backend]] = Registry("backend", _builtin_backends, adds="the backend registry")
"""The drawing backends by name: ``"skia"`` and ``"canvaskit"``."""

_state: dict[str, Any] = {"chosen": None, "namespace": None}


def _resolve(action: str) -> Any:
    """The namespace of the selected backend, or of the first automatic one that loads."""
    chosen = _state["chosen"]
    if chosen is not None:
        return BACKENDS.get(chosen).load(action)
    errors: list[ImportError] = []
    for name in AUTOMATIC_ORDER:
        backend = BACKENDS.get(name)
        if not backend.usable():
            continue
        try:
            return backend.load(action)
        except ImportError as error:
            errors.append(error)
    raise errors[-1]


def active(action: str) -> Any:
    """The namespace of the backend in use, resolved once; ImportError names *action* when none loads.

    Examples
    --------
    >>> import skia
    >>> from svgwriter._internal._backend import active
    >>> active("drawing") is skia
    True
    """
    namespace = _state["namespace"]
    if namespace is None:
        namespace = _state["namespace"] = _resolve(action)
    return namespace


def select(name: str | None) -> None:
    """Use backend *name* from now on, or choose automatically again with None; bound modules follow.

    Examples
    --------
    >>> from svgwriter._internal._backend import select
    >>> select(None)
    """
    if name is not None:
        BACKENDS.get(name)
    _state["chosen"] = name
    _state["namespace"] = None
    from ._proxy import rebind

    rebind()
