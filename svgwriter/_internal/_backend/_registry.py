"""
Backends by name, and the one in use: chosen automatically on first use and cached.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final, NoReturn

from .._registry import Registry

__all__ = [
    "AUTOMATIC_ORDER", "BACKENDS", "FEATURE_TITLES", "Backend", "active", "backend_instance", "refuse", "require", "select", "supports",
]

SKIA_NAME: Final = "skia"
AUTOMATIC_ORDER: Final = (SKIA_NAME, "canvaskit")
"""The backends tried, in order, when none is selected."""
FEATURE_TITLES: Final = {"pdf": "a PDF writer", "svgdom": "an SVG renderer", "svgcanvas": "an SVG canvas",
                         "jpeg": "a JPEG encoder", "webp": "a WebP encoder"}
"""How errors name each optional feature."""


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
        Optional abilities callers check with :func:`require` before using them (``"pdf"``, ``"svgdom"``).
    title : str
        The name errors use (``"CanvasKit"``).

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
    title: str


def _builtin_backends() -> None:
    from ._canvaskit import CANVASKIT
    from ._skia import SKIA

    for backend in (SKIA, CANVASKIT):
        BACKENDS.register(backend)


BACKENDS: Final[Registry[Backend]] = Registry("backend", _builtin_backends, adds="the backend registry")
"""The drawing backends by name: ``"skia"`` and ``"canvaskit"``."""

_state: dict[str, Any] = {"chosen": None, "namespace": None, "backend": None}
_on_switch: list[Callable[[], object]] = []


def _resolve(action: str) -> tuple[Backend, Any]:
    """The selected backend and its namespace, or the first automatic one that loads."""
    chosen = _state["chosen"]
    if chosen is not None:
        backend = BACKENDS.get(chosen)
        return backend, backend.load(action)
    errors: list[ImportError] = []
    for name in AUTOMATIC_ORDER:
        backend = BACKENDS.get(name)
        if not backend.usable():
            continue
        try:
            return backend, backend.load(action)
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
        _state["backend"], namespace = _resolve(action)
        _state["namespace"] = namespace
    return namespace


def require(feature: str, action: str, *, instead: str | None = None) -> None:
    """Raise ImportError naming *action* unless the backend in use has *feature* (see ``Backend.features``).

    *instead*, when given, ends the error with what to do instead.

    Examples
    --------
    >>> from svgwriter._internal._backend import require
    >>> require("pdf", "PDF export")
    """
    if not supports(feature, action):
        refuse(feature, action, instead=instead)


def supports(feature: str, action: str) -> bool:
    """Whether the backend in use has *feature*; ImportError naming *action* when no backend loads.

    Examples
    --------
    >>> from svgwriter._internal._backend import supports
    >>> supports("svgdom", "drawing")
    True
    """
    active(action)
    return feature in _state["backend"].features


def refuse(what: str, action: str, *, instead: str | None = None) -> NoReturn:
    """Raise ImportError saying *action* needs *what* (a feature or a description), which the backend in use does
    not support yet; *instead*, when given, says what to do instead.

    Examples
    --------
    >>> from svgwriter._internal._backend import refuse
    >>> refuse("filters", "raster output")
    Traceback (most recent call last):
    ...
    ImportError: raster output needs filters, which is not supported through skia-python yet
    >>> refuse("pdf", "PDF export", instead="save SVG or PNG")
    Traceback (most recent call last):
    ...
    ImportError: PDF export needs a PDF writer, which is not supported through skia-python yet; save SVG or PNG
    """
    active(action)
    message = f"{action} needs {FEATURE_TITLES.get(what, what)}, which is not supported through {_state['backend'].title} yet"
    raise ImportError(f"{message}; {instead}" if instead else message)


def backend_instance(value: object, name: str) -> bool:
    """Whether *value* is an instance of the backend's class *name*, without choosing a backend: none can exist
    before one is in use.

    Examples
    --------
    >>> from svgwriter._internal._backend import backend_instance
    >>> backend_instance([1, 2], "Path")
    False
    """
    namespace = _state["namespace"]
    if namespace is None and _state["chosen"] in (None, SKIA_NAME):
        namespace = sys.modules.get(SKIA_NAME)
    if namespace is None:
        return False
    try:
        kind = getattr(namespace, name)
    except ImportError:
        return False
    return isinstance(value, kind)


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
    _state["namespace"] = _state["backend"] = None
    from ._proxy import rebind

    rebind()
    for forget in _on_switch:
        forget()


def on_switch(forget: Callable[[], object]) -> Callable[[], object]:
    """Call *forget* whenever :func:`select` changes the backend, so caches holding its objects drop them.

    Parameters
    ----------
    forget : callable
        Called with no arguments, typically a cache's ``cache_clear``.

    Returns
    -------
    callable
        *forget*, so the function can be used as a decorator.

    Examples
    --------
    >>> from functools import lru_cache
    >>> from svgwriter._internal._backend import on_switch, select
    >>> @lru_cache
    ... def made() -> list[int]:
    ...     return []
    >>> _ = on_switch(made.cache_clear)
    >>> made().append(1)
    >>> select(None)
    >>> made()
    []
    """
    _on_switch.append(forget)
    return forget
