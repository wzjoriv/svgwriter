"""
A stand-in for Pyodide on CPython, behind the ``pyodide`` fixture: ``sys.platform`` reads ``emscripten``, PyAV is
hidden as Pyodide has no build of it, and ``js`` and ``pyodide.ffi`` are fakes a test fills in (``js.navigator``,
``js.VideoEncoder``, ...). Promises are Python awaitables; ``run_sync`` runs them when the test says JavaScript
Promise Integration is on.
"""

from __future__ import annotations

import asyncio
import sys
import types
from dataclasses import dataclass, field
from typing import Any

import pytest

from svgwriter._internal._platform import System, _capabilities, _hints, _system

NO_PYODIDE_BUILD = ("av",)
"""Native packages installed here that Pyodide has no build of, hidden so the backends choose as in the browser."""


class JsNull:
    def __bool__(self) -> bool:
        return False


@dataclass
class Browser:
    js: types.SimpleNamespace
    ffi: types.ModuleType
    promise_integration: bool = False
    waited: list[Any] = field(default_factory=list)


def _to_js(value: Any, dict_converter: Any = None, **_: Any) -> Any:
    if isinstance(value, dict):
        return {key: _to_js(item) for key, item in value.items()}
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value)
    return value


def enter(monkeypatch: pytest.MonkeyPatch) -> Browser:
    """Pyodide as far as svgwriter can tell, with JavaScript Promise Integration off until the test turns it on.

    PyAV, which has no Pyodide build, cannot be imported.

    The ``pyodide`` fixture calls this and forgets the detected system afterward.
    """
    js = types.SimpleNamespace(navigator=types.SimpleNamespace(), Object=types.SimpleNamespace(fromEntries=dict))
    ffi: Any = types.ModuleType("pyodide.ffi")
    package: Any = types.ModuleType("pyodide")
    state = Browser(js, ffi)

    def run_sync(awaitable: Any) -> Any:
        state.waited.append(awaitable)

        async def run() -> Any:
            return await awaitable

        return asyncio.run(run())

    ffi.jsnull = JsNull()
    ffi.can_run_sync = lambda: state.promise_integration
    ffi.run_sync = run_sync
    ffi.to_js = _to_js
    ffi.create_proxy = lambda function: types.SimpleNamespace(call=function, destroy=lambda: None)
    package.ffi = ffi
    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setitem(sys.modules, "js", js)
    monkeypatch.setitem(sys.modules, "pyodide", package)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi)
    for native in NO_PYODIDE_BUILD:
        monkeypatch.setitem(sys.modules, native, None)
    pyodide = System("pyodide", None, "Pyodide", None, None)
    for module in (_capabilities, _hints):
        monkeypatch.setattr(module, "system", lambda: pyodide)
    _system.system.cache_clear()
    return state
