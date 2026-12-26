"""Pyright gates: the package sources, the tests and the user-facing code, each against a committed baseline,
and the generated stubs with no errors.

Pyright prefers a ``.pyi`` next to its ``.py``, and the generated stubs leave out the private names the
package's own modules import, so each check runs on a copy of ``vecscript`` holding only one of the two:
``sources`` copies the ``.py`` files, ``stubs`` the ``.pyi`` files (what an installed wheel shows users). ``tests`` checks the ``tests`` folder against
the copied sources, and ``user`` the code people read and copy (the demos, the tutorial lessons, the docs
pages' Python blocks, each page as one file with its blocks in order as the docs build runs them, and the
scripts) against the copied stubs, as an editor and an installed wheel show the package to them.
The settings come from ``[tool.pyright]`` in pyproject.toml.
"""

from __future__ import annotations

import importlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "vecscript"
BASELINES = {"sources": Path(__file__).with_name("pyright_baseline.json"),
             "tests": Path(__file__).with_name("pyright_baseline_tests.json"),
             "user": Path(__file__).with_name("pyright_baseline_user.json")}
USER_FOLDERS = ("demos", "tutorial", "scripts", "docs")
"""The folders ``user`` checks; ``docs`` adds its pages' Python blocks as ``docs/<page>.py``."""
PYODIDE_STUB = "async def install(requirements: str) -> None: ...\n"
"""``micropip``, which only Pyodide has."""


def _settings() -> dict:
    tomllib = importlib.import_module("tomllib" if sys.version_info >= (3, 11) else "tomli")
    with open(ROOT / "pyproject.toml", "rb") as handle:
        return dict(tomllib.load(handle).get("tool", {}).get("pyright", {}))


def run(kind: str) -> list[dict]:
    """Return pyright's error diagnostics for ``sources`` (``.py``), ``stubs`` (``.pyi``), ``tests`` (the test
    files) or ``user`` (demos, tutorial, docs blocks, scripts), paths relative to the project."""
    suffix = {"sources": ".py", "stubs": ".pyi", "tests": ".py", "user": ".pyi"}[kind]
    if suffix == ".pyi" and not (ROOT / PACKAGE / "__init__.pyi").exists():
        raise RuntimeError("no stubs to check: run `python scripts/dev.py stub generate` first")
    with tempfile.TemporaryDirectory(prefix="vecscript-pyright-") as tmp:
        work = Path(tmp)
        for path in (ROOT / PACKAGE).rglob("*"):
            if path.suffix == suffix or path.name == "py.typed":
                target = work / path.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        folders = {"tests": ("tests",), "user": USER_FOLDERS}.get(kind, ())
        for folder in folders:  # checked against the package copied beside them
            for path in (ROOT / folder).rglob("*.py"):
                if "_build" in path.parts:
                    continue
                target = work / path.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        if kind == "user":
            _write_doc_pages(work)
            (work / "micropip.pyi").write_text(PYODIDE_STUB, encoding="utf-8")  # the Pyodide install snippet
            shutil.copytree(ROOT / "tests", work / "tests")  # scripts import fixtures from it; not checked
        config = {**_settings(), "include": list(folders) or [PACKAGE]}
        (work / "pyrightconfig.json").write_text(json.dumps(config), encoding="utf-8")
        done = subprocess.run([sys.executable, "-m", "pyright", "--outputjson", "--pythonpath", sys.executable],
                              cwd=work, capture_output=True, text=True, encoding="utf-8")
        try:
            report = json.loads(done.stdout)
        except json.JSONDecodeError:
            raise RuntimeError(f"pyright did not report:\n{done.stdout}\n{done.stderr}") from None
        out = []
        for diagnostic in report["generalDiagnostics"]:
            if diagnostic["severity"] != "error":
                continue
            diagnostic["file"] = Path(diagnostic["file"]).resolve().relative_to(work.resolve()).as_posix()
            diagnostic.setdefault("rule", "error")
            out.append(diagnostic)
        return out


def counts(diagnostics: list[dict]) -> dict[str, dict[str, int]]:
    """Group errors as ``{file: {rule: count}}``, sorted."""
    grouped: dict[str, Counter] = {}
    for diagnostic in diagnostics:
        grouped.setdefault(diagnostic["file"], Counter())[diagnostic["rule"]] += 1
    return {file: dict(sorted(grouped[file].items())) for file in sorted(grouped)}


def compare(current: dict[str, dict[str, int]], baseline: dict[str, dict[str, int]]) -> tuple[list[str], list[str]]:
    """Return ``(worse, better)``: lines for each file and rule above, and below, the baseline."""
    worse, better = [], []
    for file in sorted(set(current) | set(baseline)):
        now, then = current.get(file, {}), baseline.get(file, {})
        for rule in sorted(set(now) | set(then)):
            a, b = now.get(rule, 0), then.get(rule, 0)
            if a > b:
                worse.append(f"{file}: {rule} {b} -> {a}")
            elif a < b:
                better.append(f"{file}: {rule} {b} -> {a}")
    return worse, better


def page_source(text: str) -> str:
    """The Python blocks of a docs page as one module, in order; a block that awaits at the top level, as a
    notebook cell may, becomes the body of an ``async def``.

    Examples
    --------
    >>> print(page_source("Text\\n```python\\nx = 1\\n```\\n```python\\nawait f(x)\\n```\\n"), end="")
    x = 1
    <BLANKLINE>
    async def _cell_2():
        await f(x)
    """
    from ._snippets import blocks_of

    parts = []
    for number, (_, code) in enumerate(blocks_of(text), 1):
        if _awaits(code):
            code = f"async def _cell_{number}():\n" + "".join(f"    {line}" if line.strip() else line
                                                           for line in code.splitlines(keepends=True))
        parts.append(code)
    return "\n".join(parts)


def describe(diagnostic: dict) -> str:
    line = diagnostic["range"]["start"]["line"] + 1
    message = "; ".join(part.strip() for part in diagnostic["message"].splitlines() if part.strip())
    return f"{diagnostic['file']}:{line}: {message} ({diagnostic['rule']})"


def _write_doc_pages(work: Path) -> None:
    """Write each docs page's Python blocks to ``docs/<page>.py`` under *work*."""
    from ._snippets import pages

    for page in pages():
        target = work / page.relative_to(ROOT).with_suffix(".py")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page_source(page.read_text(encoding="utf-8")), encoding="utf-8")


def _awaits(code: str) -> bool:
    """Whether *code* only compiles with top-level ``await`` allowed."""
    from ._snippets import AWAIT

    try:
        compile(code, "<block>", "exec")
        return False
    except SyntaxError:
        pass
    try:
        compile(code, "<block>", "exec", flags=AWAIT)
        return True
    except SyntaxError:
        return False
