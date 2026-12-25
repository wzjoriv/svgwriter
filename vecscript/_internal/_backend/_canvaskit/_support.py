"""
The adapter in use, and the error for skia names and methods CanvasKit does not stand in for yet.
"""

from __future__ import annotations

from typing import Any, Final, NoReturn

from ._adapter import Adapter

__all__ = ["CANVASKIT_TITLE", "FFI_MODULE", "JS_MODULE", "Partial", "PartialType", "absent", "adapter", "install", "installed", "unsupported"]

CANVASKIT_TITLE: Final = "CanvasKit"
JS_MODULE: Final = "js"
"""Pyodide's module for JavaScript's global scope."""
FFI_MODULE: Final = "pyodide.ffi"

_state: dict[str, Adapter | None] = {"adapter": None}


def absent(value: Any) -> bool:
    """Whether a CanvasKit result is JavaScript ``null`` or ``undefined``."""
    import importlib

    return value is None or value is importlib.import_module(FFI_MODULE).jsnull


def install(chosen: Adapter | None) -> None:
    """Draw through *chosen* from now on, or through nothing with None."""
    _state["adapter"] = chosen


def installed() -> bool:
    """Whether an adapter is in place."""
    return _state["adapter"] is not None


def adapter() -> Adapter:
    """The adapter in use; ImportError when CanvasKit has not been loaded."""
    found = _state["adapter"]
    if found is None:
        raise ImportError("CanvasKit is not loaded yet; await its loader before drawing in the browser")
    return found


def unsupported(what: str, action: str | None = None) -> ImportError:
    """The error saying *what* (a skia name or method) is not supported through CanvasKit yet, naming *action*."""
    needs = f"{action} needs {what}, which" if action else what
    return ImportError(f"{needs} is not supported through {CANVASKIT_TITLE} yet")


def _refuse(owner: str, name: str) -> NoReturn:
    if name.startswith("__") and name.endswith("__"):
        raise AttributeError(name)
    raise unsupported(f"{owner}.{name}")


class PartialType(type):
    """Makes reading an unknown class attribute say it is not supported yet."""

    def __getattr__(cls, name: str) -> Any:
        _refuse(cls.__name__, name)


class Partial(metaclass=PartialType):
    """A skia class only partly provided: unknown methods say they are not supported yet."""

    __slots__ = ()

    def __getattr__(self, name: str) -> Any:
        _refuse(type(self).__name__, name)
