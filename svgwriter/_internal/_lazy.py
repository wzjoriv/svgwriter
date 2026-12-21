"""
Deferred imports, so ``import svgwriter`` loads numpy only when a value needs it.

A module writes ``np = lazy_numpy(globals())`` (with the real import under ``TYPE_CHECKING``) and uses the name as
usual. The first attribute read imports the module and puts it in that namespace, so every later use is a plain
global lookup with no overhead. Skia is bound the same way through ``_internal._backend.lazy_backend``.
"""

from __future__ import annotations

import importlib
import sys
from types import ModuleType
from typing import Any

__all__ = ["lazy_numpy", "loaded_instance"]


class _Deferred:
    """Stands in for a module in one module's globals, under *binding*, until the first attribute read."""

    __slots__ = ("_binding", "_module", "_namespace")

    def __init__(self, namespace: dict[str, Any], module: str, binding: str) -> None:
        self._namespace = namespace
        self._module = module
        self._binding = binding

    def __getattr__(self, name: str) -> Any:
        loaded = importlib.import_module(self._module)
        self._namespace[self._binding] = loaded
        return getattr(loaded, name)

    def __repr__(self) -> str:
        return f"<{self._module}, imported on first use>"


def lazy_numpy(namespace: dict[str, Any]) -> ModuleType:
    """``numpy`` itself if it is loaded, else a stand-in that imports it on first use.

    Parameters
    ----------
    namespace : dict
        The ``globals()`` of the module that binds the result to ``np``.

    Returns
    -------
    module
        numpy, or the stand-in typed as a module.

    Examples
    --------
    >>> from svgwriter._internal._lazy import lazy_numpy
    >>> space = {}
    >>> space["np"] = lazy_numpy(space)
    >>> float(space["np"].float64(1.5))
    1.5
    >>> space["np"].__name__
    'numpy'
    """
    loaded = sys.modules.get("numpy")
    return loaded if loaded is not None else _Deferred(namespace, "numpy", "np")  # type: ignore[return-value]


def loaded_instance(value: object, module: str, name: str) -> bool:
    """Whether `value` is an instance of class `name` from `module`, without importing it: no instance can exist
    before its module is loaded.

    Examples
    --------
    >>> from svgwriter._internal._lazy import loaded_instance
    >>> loaded_instance([1, 2], "numpy", "ndarray")
    False
    """
    found = sys.modules.get(module)
    return found is not None and isinstance(value, getattr(found, name))
