"""
Deferred imports, so ``import svgwriter`` loads numpy only when a value needs it.

A module writes ``np = lazy_numpy(globals())`` (with ``import numpy as np`` under ``TYPE_CHECKING``) and uses
``np`` as usual. The first attribute read imports numpy and puts the real module in that namespace, so every later
use is a plain global lookup with no overhead.
"""

from __future__ import annotations

import sys
from types import ModuleType
from typing import Any

__all__ = ["lazy_numpy", "loaded_instance"]


class _LazyNumpy:
    """Stands in for ``numpy`` in one module's globals until the first attribute read."""

    __slots__ = ("_namespace",)

    def __init__(self, namespace: dict[str, Any]) -> None:
        self._namespace = namespace

    def __getattr__(self, name: str) -> Any:
        import numpy

        self._namespace["np"] = numpy
        return getattr(numpy, name)

    def __repr__(self) -> str:
        return "<numpy, imported on first use>"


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
    return loaded if loaded is not None else _LazyNumpy(namespace)  # type: ignore[return-value]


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
