"""
Deferred imports, so ``import svgwriter`` loads numpy only when a value needs it and skia only when a drawing,
measurement or path operation does.

A module writes ``np = lazy_numpy(globals())`` or ``skia = lazy_skia(globals(), "raster output")`` (with the real
import under ``TYPE_CHECKING``) and uses the name as usual. The first attribute read imports the module and puts it in that
namespace, so every later use is a plain global lookup with no overhead. Without skia installed (in Pyodide, say)
the first read raises the usual "needs skia" error with the install hint, and everything that never draws keeps
working.
"""

from __future__ import annotations

import importlib
import sys
from types import ModuleType
from typing import Any

__all__ = ["lazy_numpy", "lazy_skia", "loaded_instance"]


class _Deferred:
    """Stands in for a module in one module's globals, under *binding*, until the first attribute read."""

    __slots__ = ("_action", "_binding", "_module", "_namespace")

    def __init__(self, namespace: dict[str, Any], module: str, binding: str, action: str | None) -> None:
        self._namespace = namespace
        self._module = module
        self._binding = binding
        self._action = action

    def __getattr__(self, name: str) -> Any:
        try:
            loaded = importlib.import_module(self._module)
        except ImportError as error:
            if self._action is None:
                raise
            from ._platform import missing

            raise missing(self._module, self._action) from error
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
    return loaded if loaded is not None else _Deferred(namespace, "numpy", "np", None)  # type: ignore[return-value]


def lazy_skia(namespace: dict[str, Any], action: str) -> ModuleType:
    """``skia`` itself if it is loaded, else a stand-in that imports it on first use.

    Without skia the first attribute read raises ImportError saying *action* needs skia and how to install it, so
    a document that only builds and serializes never needs skia.

    Parameters
    ----------
    namespace : dict
        The ``globals()`` of the module that binds the result to ``skia``.
    action : str
        What the module uses skia for, as the error names it (``"raster output"``).

    Returns
    -------
    module
        skia, or the stand-in typed as a module.

    Examples
    --------
    >>> from svgwriter._internal._lazy import lazy_skia
    >>> space = {}
    >>> space["skia"] = lazy_skia(space, "drawing")
    >>> space["skia"].Path().isEmpty()
    True
    >>> space["skia"].__name__
    'skia'
    """
    loaded = sys.modules.get("skia")
    return loaded if loaded is not None else _Deferred(namespace, "skia", "skia", action)  # type: ignore[return-value]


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
