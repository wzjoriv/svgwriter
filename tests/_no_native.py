"""
A pytest plugin that runs the ``pure`` tests as Pyodide would: skia and uharfbuzz cannot be imported.

Load it with ``pytest -p tests._no_native -m pure``. It blocks the imports before svgwriter loads and collects
only the test files that mark themselves ``pure``, so files that need skia at import time are never opened.
"""

from __future__ import annotations

import importlib.abc
import sys
from pathlib import Path
from typing import Any, Final

import pytest

BLOCKED: Final = frozenset({"skia", "uharfbuzz"})
"""The native modules: skia has no Pyodide wheel, and uharfbuzz is blocked so the code paths without it stay tested."""
PURE_MARK: Final = "pytest.mark.pure"


class NativeBlocker(importlib.abc.MetaPathFinder):
    """Makes every import of a :data:`BLOCKED` module fail as if it were not installed."""

    def find_spec(self, name: str, path: Any = None, target: Any = None) -> None:
        if name.partition(".")[0] in BLOCKED:
            raise ModuleNotFoundError(f"No module named {name!r} (blocked by tests._no_native)", name=name)


def block() -> NativeBlocker:
    """Install a :class:`NativeBlocker` first on ``sys.meta_path`` and forget any loaded blocked module."""
    blocker = NativeBlocker()
    sys.meta_path.insert(0, blocker)
    for name in [name for name in sys.modules if name.partition(".")[0] in BLOCKED]:
        del sys.modules[name]
    return blocker


block()


def _pure(path: Path) -> bool:
    return PURE_MARK in path.read_text(encoding="utf-8")


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """Skip test files that do not mark themselves ``pure`` and folders holding none (their conftest may need
    skia)."""
    if collection_path.is_dir():
        return not any(_pure(path) for path in collection_path.rglob("test_*.py"))
    if collection_path.suffix == ".py" and collection_path.name.startswith("test_"):
        return not _pure(collection_path)
    return None
