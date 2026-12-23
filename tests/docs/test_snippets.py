from __future__ import annotations

import ast
import asyncio
import inspect
import re
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BLOCK = re.compile(r"```python\n(.*?)```", re.S)
OPTIONAL_EXTRA = "pip install pysvgwriter["
"""Error text of a feature whose optional extra is missing; such blocks are skipped, not failed."""
BROWSER_ONLY = frozenset({"micropip", "js", "pyodide"})
"""Modules only a Pyodide page has; blocks importing them are skipped here (tests/integration/test_pyodide_browser.py
runs them in a browser)."""
GENERATED = ("_build", "tutorial")
"""Docs folders that are not guide pages: the build output and the course pages copied from ``tutorial/``."""
PAGES = sorted(
    page for page in [*(ROOT / "docs").rglob("*.md"), ROOT / "README.md"]
    if not set(page.relative_to(ROOT).parts[1:2]) & set(GENERATED) and "_build" not in page.parts
    and BLOCK.search(page.read_text(encoding="utf-8"))
)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_python_blocks_run(page: Path, tmp_path, monkeypatch) -> None:
    blocks = BLOCK.findall(page.read_text(encoding="utf-8"))
    monkeypatch.chdir(tmp_path)
    sample = ROOT / "tests" / "formats" / "export" / "data" / "sample.excalidraw"
    (tmp_path / "sketch.excalidraw").write_bytes(sample.read_bytes())
    if any("footage.mp4" in block for block in blocks):
        _write_footage(tmp_path / "footage.mp4")
    namespace: dict[str, object] = {"__name__": "__docs__"}
    from svgwriter.tools.clipboard._backends import MemoryBackend, using

    # Examples copy and paste through an in-memory clipboard, never the real one.
    with warnings.catch_warnings(), using(MemoryBackend()):
        warnings.simplefilter("ignore")
        skipped: list[str] = []
        for index, block in enumerate(blocks):
            try:
                code = compile(block, f"{page.name}[{index}]", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
                result = eval(code, namespace)
                if inspect.iscoroutine(result):
                    asyncio.run(result)
            except ImportError as exc:
                if exc.name in BROWSER_ONLY:
                    skipped.append(f"block {index}: runs only in the browser ({exc.name})")
                    continue
                if OPTIONAL_EXTRA not in str(exc):
                    raise AssertionError(f"block {index} of {page.name} failed: {exc!r}\n{block}") from exc
                skipped.append(f"block {index}: {exc}")
            except Exception as exc:
                raise AssertionError(f"block {index} of {page.name} failed: {exc!r}\n{block}") from exc
    if skipped:
        pytest.skip("; ".join(skipped))


def _write_footage(path: Path) -> None:
    """Write a one-second clip for pages whose examples read ``footage.mp4``."""
    import svgwriter as svg

    doc = svg.Document(64, 36)
    doc.rect(0, 0, 64, 36, fill="steelblue")
    try:
        doc.save(path, duration=1)
    except Exception as exc:
        pytest.skip(f"cannot write sample footage: {exc}")
