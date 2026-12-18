"""Pyright gates: the package sources and the tests, each against a committed baseline, and the generated stubs with no errors.

Pyright prefers a ``.pyi`` next to its ``.py``, and the generated stubs leave out the private names the
package's own modules import, so each check runs on a copy of ``svgwriter`` holding only one of the two:
``sources`` copies the ``.py`` files, ``stubs`` the ``.pyi`` files (what an installed wheel shows users). ``tests`` checks the ``tests`` folder against
the copied sources.
The settings come from ``[tool.pyright]`` in pyproject.toml.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "svgwriter"
BASELINES = {"sources": Path(__file__).with_name("pyright_baseline.json"),
             "tests": Path(__file__).with_name("pyright_baseline_tests.json")}


def _settings() -> dict:
    try:
        import tomllib
    except ModuleNotFoundError:  # Python 3.10
        import tomli as tomllib
    with open(ROOT / "pyproject.toml", "rb") as handle:
        return dict(tomllib.load(handle).get("tool", {}).get("pyright", {}))


def run(kind: str) -> list[dict]:
    """Return pyright's error diagnostics for ``sources`` (``.py``), ``stubs`` (``.pyi``) or ``tests`` (the test files), paths relative to the project."""
    suffix = {"sources": ".py", "stubs": ".pyi", "tests": ".py"}[kind]
    with tempfile.TemporaryDirectory(prefix="svgwriter-pyright-") as tmp:
        work = Path(tmp)
        for path in (ROOT / PACKAGE).rglob("*"):
            if path.suffix == suffix or path.name == "py.typed":
                target = work / path.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        if kind == "tests":  # the test files, checked against the package sources copied beside them
            for path in (ROOT / "tests").rglob("*.py"):
                target = work / path.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        config = {**_settings(), "include": ["tests" if kind == "tests" else PACKAGE]}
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


def describe(diagnostic: dict) -> str:
    line = diagnostic["range"]["start"]["line"] + 1
    message = diagnostic["message"].splitlines()[0]
    return f"{diagnostic['file']}:{line}: {message} ({diagnostic['rule']})"
