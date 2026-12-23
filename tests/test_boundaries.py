from __future__ import annotations

import ast
import importlib
from functools import cache
from pathlib import Path
from types import ModuleType

import pytest

PACKAGE = Path(__file__).resolve().parent.parent / "svgwriter"
SHARED = "svgwriter._internal"
SHARED_PLUMBING = ("svgwriter.ops._render", "svgwriter.ops._text_ops", "svgwriter.motion.video._animation",
                   "svgwriter.motion.video._backends",
                   "svgwriter.motion.video._rendering", "svgwriter.formats.export._exchange",
                   "svgwriter.formats.export._units", "svgwriter.tools.widgets._infer",
                   "svgwriter.tools.widgets._element")
"""Private modules whose rendering, text and video helpers every package may import."""


def _module_name(path: Path) -> str:
    parts = list(path.relative_to(PACKAGE.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


@cache
def _is_package(name: str) -> bool:
    return PACKAGE.parent.joinpath(*name.split("."), "__init__.py").is_file()


MODULES = {_module_name(path): path for path in sorted(PACKAGE.rglob("*.py"))}


def _private(part: str) -> bool:
    return part.startswith("_") and not (part.startswith("__") and part.endswith("__"))


def _violates(importer: str, target: str) -> bool:
    parts = target.split(".")
    if parts[0] != "svgwriter":
        return False
    for index in range(1, len(parts)):
        if not _private(parts[index]):
            continue
        prefix = ".".join(parts[: index + 1])
        if prefix == SHARED or prefix.startswith(SHARED + ".") or prefix in SHARED_PLUMBING:
            continue
        holder = ".".join(parts[:index])
        owner = holder if _is_package(holder) else holder.rpartition(".")[0]
        if importer != owner and not importer.startswith(owner + "."):
            return True
    return False


def _targets(importer: str, tree: ast.Module) -> list[tuple[int, str]]:
    package = importer if _is_package(importer) else importer.rpartition(".")[0]
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[: len(package.split(".")) - node.level + 1]
                source = ".".join(base + ([node.module] if node.module else []))
            else:
                source = node.module or ""
            found.extend((node.lineno, f"{source}.{alias.name}") for alias in node.names if alias.name != "*")
    return found


def _violations() -> list[str]:
    report: list[str] = []
    for importer, path in MODULES.items():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for line, target in _targets(importer, tree):
            if _violates(importer, target):
                report.append(f"{path.relative_to(PACKAGE.parent).as_posix()}:{line} -> {target}")
    return report


def test_private_modules_stay_inside_their_package() -> None:
    violations = _violations()
    assert not violations, "private imports across package boundaries:\n" + "\n".join(violations)


def test_internal_imports_no_public_package_at_load() -> None:
    report = []
    for importer, path in MODULES.items():
        if not importer.startswith(SHARED):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        body = ast.Module(body=[node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))], type_ignores=[])
        for line, target in _targets(importer, body):
            if target.startswith("svgwriter.") and not target.startswith(SHARED + "."):
                report.append(f"{path.relative_to(PACKAGE.parent).as_posix()}:{line} -> {target}")
    assert not report, "svgwriter._internal imports public packages at load time:\n" + "\n".join(report)


def test_rule_examples() -> None:
    assert _violates("svgwriter.formats.export._flatten", "svgwriter.ops._renderable.Renderable")
    assert not _violates("svgwriter.formats.export._flatten", "svgwriter._internal._pictured.Pictured")
    assert not _violates("svgwriter.ops._render", "svgwriter.ops._fonts.load")
    assert not _violates("svgwriter.formats.export._flatten", "svgwriter.ops._render.page_size")
    assert _violates("svgwriter.formats.export._flatten", "svgwriter.ops._raster.paint_tree")
    assert not _violates("svgwriter.ops._text_ops", "svgwriter.ops._render._view")


PUBLIC_MODULES = sorted(name for name in MODULES if not any(_private(part) for part in name.split(".")))


@pytest.mark.parametrize("name", PUBLIC_MODULES)
def test_all_names_exist(name: str) -> None:
    module = importlib.import_module(name)
    for exported in getattr(module, "__all__", ()):
        assert hasattr(module, exported), f"{name}.__all__ lists missing {exported!r}"
        value = getattr(module, exported)
        if isinstance(value, ModuleType):
            owner, _, leaf = value.__name__.rpartition(".")
            assert leaf == exported and (owner == name or owner.startswith(f"{name}.")), f"{name}.{exported} is {value.__name__}"


def _namespaces() -> list[str]:
    """The modules reachable as ``svg.<name>`` (the ones users inspect and complete), plus ``svg.ops``."""
    import svgwriter as svg

    names = {value.__name__ for value in (getattr(svg, name) for name in dir(svg)) if isinstance(value, ModuleType)}
    return sorted(names | {"svgwriter", "svgwriter.ops"})


@pytest.mark.parametrize("name", _namespaces())
def test_public_namespaces_hide_implementation_imports(name: str) -> None:
    from svgwriter._internal._namespace import stray

    module = importlib.import_module(name)
    exported = set(getattr(module, "__all__", ()))
    leaked = [entry for entry in dir(module) if not entry.startswith("_") and entry not in exported
              and (entry == "TYPE_CHECKING" or stray(getattr(module, entry)))]
    assert not leaked, f"dir({name}) shows implementation imports: {leaked}"


def test_internal_never_imports_tools() -> None:
    report = []
    for importer, path in MODULES.items():
        if not importer.startswith(SHARED):
            continue
        for line, target in _targets(importer, ast.parse(path.read_text(encoding="utf-8"))):
            if target.startswith("svgwriter.tools"):
                report.append(f"{path.relative_to(PACKAGE.parent).as_posix()}:{line} -> {target}")
    assert not report, "svgwriter._internal imports svgwriter.tools:\n" + "\n".join(report)


_HELPER_MIN_NODES = 8
"""Helpers smaller than this (a bare ``return x``) may repeat; copying anything larger is flagged."""


def _helper_body(node: ast.FunctionDef) -> ast.Module | None:
    body = node.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    module = ast.Module(body=body, type_ignores=[])
    return module if sum(1 for _ in ast.walk(module)) >= _HELPER_MIN_NODES else None


def test_private_helpers_are_not_copied_between_modules() -> None:
    """A module-level private function with the same parameters and body as one in another module is a copy:
    keep one, in ``svgwriter._internal`` or the owning package, and import it."""
    seen: dict[str, list[str]] = {}
    for name, path in MODULES.items():
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.FunctionDef) and _private(node.name):
                body = _helper_body(node)
                if body is not None:
                    seen.setdefault(ast.dump(node.args) + ast.dump(body) + "".join(map(ast.dump, node.decorator_list)), []).append(f"{name}.{node.name}")
    copies = [places for places in seen.values() if len(places) > 1]
    assert not copies, f"private helpers copied between modules: {copies}"
