from __future__ import annotations

import ast
import re
from collections import Counter
from functools import cache

from ._layer_allowlist import ALLOWED_UPWARD
from .test_boundaries import MODULES, PACKAGE, _targets

LAYERS = {
    "_internal": 0,
    "errors": 0,
    "model": 1,
    "types": 2,
    "_aliases": 2,
    "ops": 3,
    "library": 4,
    "motion": 5,
    "formats": 6,
    "document": 7,
    "_document": 7,
    "tools": 8,
    "__main__": 8,
}
"""Layer of each top-level name under ``vecscript``; a module may import its own layer and lower ones.
The package root is exempt. See ``DESIGN/structure.md`` for the model."""

CEILING = 435
"""Total count of upward imports that may exist. Lower it with every migration step; at zero, delete the allowlist."""


_NAME = r"\w+(?:\.\w+)*(?:\s+as\s+\w+)?"
_NAMES = rf"{_NAME}(?:\s*,\s*{_NAME})*"
_IMPORT = re.compile(
    rf"\s*(?:import\s+{_NAMES}|from\s+\.*\w*(?:\.\w+)*\s+import\s+(?:\(\s*(?:{_NAMES}\s*,?\s*)?|\*|{_NAMES}))\s*(?:#.*)?$"
)
_TYPE_CHECKING = re.compile(r"(\s*)if\s+(?:typing\.)?TYPE_CHECKING\s*:")
_LITERAL = re.compile(r"\b(?:import_module|provider)\(\s*[\"'](vecscript\.[\w.]+)[\"']")


def _runtime_imports(source: str) -> ast.Module:
    """Parse only the import statements outside ``if TYPE_CHECKING:``, keeping their line numbers.

    Scanning lines and parsing the few import statements is several times faster than parsing every module.
    """
    lines = source.splitlines()
    kept = [""] * len(lines)
    skip: int | None = None
    index = 0
    while index < len(lines):
        line = lines[index]
        text = line.lstrip()
        indent = len(line) - len(text)
        if skip is not None:
            if not line.strip() or indent > skip:
                index += 1
                continue
            skip = None
        guard = _TYPE_CHECKING.match(line) if text.startswith("if ") else None
        if guard:
            skip = len(guard.group(1))
        elif text.startswith(("from ", "import ")) and _IMPORT.match(line):
            kept[index] = text
            depth = line.count("(") - line.count(")")
            while depth > 0 and index + 1 < len(lines):
                index += 1
                kept[index] = lines[index]
                depth += lines[index].count("(") - lines[index].count(")")
        index += 1
    return ast.parse("\n".join(kept))


def _literal_imports(source: str) -> list[tuple[int, str]]:
    if "import_module(" not in source and "provider(" not in source:
        return []
    return [(source.count("\n", 0, match.start()) + 1, match.group(1)) for match in _LITERAL.finditer(source)]


def _resolve(target: str) -> str:
    parts = target.split(".")
    while len(parts) > 1 and ".".join(parts) not in MODULES:
        parts.pop()
    return ".".join(parts)


def _layer(name: str) -> int | None:
    parts = name.split(".")
    return LAYERS.get(parts[1]) if len(parts) > 1 else None


@cache
def upward_imports() -> tuple[tuple[str, int, str, str], ...]:
    """Every runtime import that points to a higher layer, as ``(file, line, importer, target)``."""
    found = []
    for importer, path in MODULES.items():
        source = _layer(importer)
        if source is None:
            continue
        text = path.read_text(encoding="utf-8")
        for line, target in _targets(importer, _runtime_imports(text)) + _literal_imports(text):
            if not target.startswith("vecscript."):
                continue
            module = _resolve(target)
            above = _layer(module)
            if above is not None and above > source:
                found.append((path.relative_to(PACKAGE.parent).as_posix(), line, importer, module))
    return tuple(found)


@cache
def _counts() -> Counter[tuple[str, str]]:
    return Counter((importer, module) for _, _, importer, module in upward_imports())


def _rule(importer: str, module: str) -> str:
    return (
        f"{importer} (layer {_layer(importer)}) imports {module} (layer {_layer(module)}); "
        "a module may import only its own layer or lower, see DESIGN/structure.md"
    )


def test_every_module_has_a_layer() -> None:
    unknown = sorted(name for name in MODULES if name.count(".") and _layer(name) is None)
    assert not unknown, f"add the top-level name to LAYERS in tests/test_layers.py: {unknown}"


def test_no_new_upward_imports() -> None:
    new = [
        f"{file}:{line}: {_rule(importer, module)}"
        for file, line, importer, module in upward_imports()
        if _counts()[(importer, module)] > ALLOWED_UPWARD.get((importer, module), 0)
    ]
    assert not new, (
        "new upward imports (move the code down, pass the object in, or route it through a provider; "
        "do not add them to the allowlist):\n" + "\n".join(new)
    )


def test_fixed_upward_imports_leave_the_allowlist() -> None:
    counts = _counts()
    stale = [
        f"{importer} -> {module}: allowed {allowed}, found {counts.get((importer, module), 0)}"
        for (importer, module), allowed in ALLOWED_UPWARD.items()
        if counts.get((importer, module), 0) < allowed
    ]
    assert not stale, (
        "lower or delete these tests/_layer_allowlist.py entries (an import was fixed):\n" + "\n".join(stale)
    )


def test_allowlist_is_within_the_ceiling() -> None:
    total = sum(ALLOWED_UPWARD.values())
    assert total <= CEILING, f"allowlist holds {total} upward imports, above CEILING = {CEILING}"


def test_every_ops_provider_names_an_ops_module() -> None:
    from vecscript._internal._constants import OPS_PROVIDERS
    from vecscript._internal._providers import provider

    for name, module in OPS_PROVIDERS.items():
        assert module in MODULES and _layer(module) == LAYERS["ops"], f"{name}: {module} is not an ops module"
        assert provider(name).__name__ == module
