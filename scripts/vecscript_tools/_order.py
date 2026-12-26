"""
Public names first, private ``_helpers`` last: check and rewrite the order of a module's top-level statements.

The header (docstring, imports, ``__all__``, constants: everything before the first ``def`` or ``class``)
and barriers (imports, ``TYPE_CHECKING`` blocks, ``__all__`` edits and the ``__main__`` guard) keep their
places. Between them, public units come first, then the ``__getattr__``/``__dir__`` hooks, then private
units, each group in its original order. A unit stays after anything it needs while the module loads
(decorators, defaults, class bases and bodies, module-level values and calls), and units with side effects
keep their relative order. Only the order and the blank lines between units change.
"""

from __future__ import annotations

import ast
import io
import re
import sys
import tokenize
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

__all__ = ["DEFAULT_ROOT", "Finding", "OrderError", "check", "pulled", "reorder", "write"]

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "vecscript"
PUBLIC, HOOKS, PRIVATE = 0, 1, 2
HOOK_NAMES = frozenset({"__getattr__", "__dir__"})
PURE_DECORATORS = frozenset({
    "abstractmethod", "asynccontextmanager", "cache", "cached_property", "classmethod", "contextmanager",
    "dataclass", "deprecated", "final", "lru_cache", "no_type_check", "overload", "override", "property",
    "runtime_checkable", "singledispatch", "staticmethod", "total_ordering", "wraps",
})
CONSTANT_NAME = re.compile(r"_*[A-Z][A-Z0-9_]*")
LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+\Z")
FILE_COMMENT = re.compile(r"#!|[ \t\f]*#.*?coding[:=]")
FILE_COMMENT_LINES = 2
DEFINITION_BLANKS = 2
STATEMENT_BLANKS = 1
BLOCKS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
LAZY_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


class OrderError(ValueError):
    """A module the tool will not reorder (statements sharing a line, a syntax error, a failed round trip)."""


@dataclass(frozen=True)
class Finding:
    """One module that ``check`` reports.

    Parameters
    ----------
    path : Path
        The module.
    problem : str
        ``"order"`` when public names do not come first, ``"refused"`` when the tool cannot reorder it.
    detail : str
        The reason a module was refused, or the private helpers that stay above public names.
    """

    path: Path
    problem: str
    detail: str = ""

    def __str__(self) -> str:
        return f"{self.problem}: {self.path}" + (f": {self.detail}" if self.detail else "")


def reorder(source: str) -> str:
    """The module source with public top-level units before private ones, as far as import time allows.

    Parameters
    ----------
    source : str
        Python source, any line endings.

    Returns
    -------
    str
        The reordered source; *source* itself when it is already in order.

    Raises
    ------
    OrderError
        If the source does not parse, two top-level statements share a line, or the reordered module
        would not hold the same statements and comments.

    Examples
    --------
    >>> reorder("def _helper():\\n    pass\\n\\n\\ndef api():\\n    pass\\n")
    'def api():\\n    pass\\n\\n\\ndef _helper():\\n    pass\\n'
    """
    module = _Module(source)
    result = module.render()
    if result != source:
        _verify(source, result)
    return result


def pulled(source: str) -> list[str]:
    """The private units that must stay above a public name because it needs them while the module loads.

    Parameters
    ----------
    source : str
        Python source.

    Returns
    -------
    list of str
        Names of the private units placed before public ones after reordering.

    Examples
    --------
    >>> pulled("def _make():\\n    pass\\n\\n\\nTHING = _make()\\n")
    ['_make']
    """
    return _Module(source).pulled()


def check(paths: list[Path] | None = None) -> list[Finding]:
    """Every module under *paths* whose public names do not come first, or that the tool refuses.

    Parameters
    ----------
    paths : list of Path, optional
        Files or folders; the ``vecscript`` package when omitted.

    Returns
    -------
    list of Finding
        One per module out of order or refused, sorted by path.

    Examples
    --------
    >>> check([DEFAULT_ROOT / "__main__.py"])
    []
    """
    found = []
    for path in _modules(paths):
        source = _read(path)[0]
        try:
            if reorder(source) != source:
                kept = pulled(source)
                found.append(Finding(path, "order", f"kept above public names: {', '.join(kept)}" if kept else ""))
        except OrderError as error:
            found.append(Finding(path, "refused", str(error)))
    return found


def write(paths: list[Path] | None = None) -> list[Path]:
    """Reorder every module under *paths* in place, keeping its encoding and line endings.

    Parameters
    ----------
    paths : list of Path, optional
        Files or folders; the ``vecscript`` package when omitted.

    Returns
    -------
    list of Path
        The modules rewritten.

    Raises
    ------
    OrderError
        If a module cannot be reordered; modules before it are already written.

    Examples
    --------
    >>> write([DEFAULT_ROOT / "__main__.py"])
    []
    """
    written = []
    for path in _modules(paths):
        source, encoding = _read(path)
        try:
            result = reorder(source)
        except OrderError as error:
            raise OrderError(f"{path}: {error}") from error
        if result != source:
            path.write_bytes(result.encode(encoding))
            written.append(path)
    return written


@dataclass
class _Unit:
    index: int
    blanks: int
    lines: list[str]
    statements: list[ast.stmt]
    defines: set[str] = field(default_factory=set)
    uses: set[str] = field(default_factory=set)
    group: int = PUBLIC
    effect: bool = False
    block: bool = False
    name: str = ""

    @property
    def touches(self) -> set[str]:
        return self.defines | self.uses


@dataclass
class _Fixed:
    blanks: int
    lines: list[str]
    block: bool


class _Module:
    def __init__(self, source: str) -> None:
        try:
            tree = ast.parse(source)
        except SyntaxError as error:
            raise OrderError(f"does not parse: {error.msg} (line {error.lineno})") from error
        self.source = source
        self.lines = LINE.findall(source)
        self.newline = _newline(self.lines)
        self.final_newline = not self.lines or self.lines[-1].endswith(("\n", "\r"))
        if not self.final_newline:
            self.lines[-1] += self.newline
        self.lazy = any(isinstance(node, ast.ImportFrom) and node.module == "__future__"
                        and any(alias.name == "annotations" for alias in node.names) for node in tree.body)
        self.exported = _exported(tree)
        self.pieces: list[_Fixed | list[_Unit]] = []
        self.prefix: list[str] = []
        self.tail: list[str] = []
        self.code_before = False
        self._split(tree.body)

    def render(self) -> str:
        orders = [_order(piece) if isinstance(piece, list) else piece for piece in self.pieces]
        if orders == self.pieces:
            return self.source
        out = list(self.prefix)
        previous_block = False
        started = self.code_before
        for ordered in orders:
            if isinstance(ordered, _Fixed):
                out += self._blank_lines(_gap(ordered.blanks, started and (previous_block or ordered.block)))
                out += ordered.lines
                previous_block, started = ordered.block, True
                continue
            leading = min(ordered, key=lambda unit: unit.index).blanks
            for position, unit in enumerate(ordered):
                before = ordered[position - 1] if position else None
                if before is not None and before.index + 1 == unit.index:
                    blanks = _gap(unit.blanks, before.block or unit.block)
                elif before is None:
                    blanks = _gap(leading, started and (previous_block or unit.block))
                else:
                    blanks = DEFINITION_BLANKS if before.block or unit.block else STATEMENT_BLANKS
                out += self._blank_lines(blanks) + unit.lines
            previous_block, started = ordered[-1].block, True
        out += self.tail
        text = "".join(out)
        return text if self.final_newline else text.removesuffix(self.newline)

    def pulled(self) -> list[str]:
        names = []
        for piece in self.pieces:
            if isinstance(piece, list):
                ordered = _order(piece)
                last_public = max((at for at, unit in enumerate(ordered) if unit.group == PUBLIC), default=0)
                names += [unit.name for unit in ordered[:last_public] if unit.group == PRIVATE]
        return names

    def _blank_lines(self, count: int) -> list[str]:
        return [self.newline] * count

    def _split(self, body: list[ast.stmt]) -> None:
        first = next((at for at, node in enumerate(body) if isinstance(node, BLOCKS)), None)
        if first is None:
            self.prefix = list(self.lines)
            return
        ends = [node.end_lineno or node.lineno for node in body]
        starts = [_start(node) for node in body]
        for at in range(1, len(body)):
            if starts[at] <= ends[at - 1]:
                raise OrderError(f"statements share line {starts[at]}")
        self.code_before = first > 0
        cursor = self._attach_trailing(ends[first - 1]) if first else _file_comments(self.lines[:starts[0] - 1])
        self.prefix = self.lines[:cursor]
        units: list[_Unit] = []
        for at in range(first, len(body)):
            node = body[at]
            blanks, lead = self._lead(cursor, starts[at] - 1)
            end = self._attach_trailing(ends[at])
            lines = lead + self.lines[starts[at] - 1:end]
            cursor = end
            if self._barrier(node):
                if units:
                    self.pieces.append(units)
                    units = []
                self.pieces.append(_Fixed(blanks, lines, isinstance(node, BLOCKS)))
            elif units and not _defines(node):
                units[-1].lines += self._blank_lines(blanks) + lines
                units[-1].statements.append(node)
            elif units and _overloads(units[-1].statements[-1], node):
                units[-1].lines += self._blank_lines(blanks) + lines
                units[-1].statements.append(node)
            else:
                units.append(_Unit(len(units), blanks, lines, [node]))
        if units:
            self.pieces.append(units)
        self.tail = self.lines[cursor:]
        for piece in self.pieces:
            if isinstance(piece, list):
                for unit in piece:
                    self._describe(unit)
                _sink_private_tables(piece, self.exported)

    def _describe(self, unit: _Unit) -> None:
        primary = unit.statements[0]
        for node in unit.statements:
            unit.defines |= _defines(node)
            unit.uses |= _uses(node, self.lazy)
            unit.effect = unit.effect or _has_effect(node, primary)
        unit.block = isinstance(primary, BLOCKS)
        names = sorted(_defines(primary))
        unit.name = primary.name if isinstance(primary, BLOCKS) else ", ".join(names)
        if unit.name in HOOK_NAMES:
            unit.group = HOOKS
        elif unit.block:
            unit.group = PUBLIC if _public(unit.name, self.exported) else PRIVATE
        elif names and not any(_public(name, self.exported) or CONSTANT_NAME.fullmatch(name) for name in names):
            unit.group = PRIVATE

    def _barrier(self, node: ast.stmt) -> bool:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return True
        if isinstance(node, BLOCKS):
            return False
        if isinstance(node, ast.If) and (_type_checking(node.test) or _main_guard(node.test)):
            return True
        if "__all__" in _defines(node) or "__all__" in _uses(node, lazy=False):
            return True
        return any(isinstance(inner, (ast.Import, ast.ImportFrom)) for inner in _eager_nodes(node))

    def _lead(self, start: int, stop: int) -> tuple[int, list[str]]:
        gap = self.lines[start:stop]
        for line in gap:
            if line.strip() and not line.lstrip().startswith("#"):
                raise OrderError(f"unexpected text between statements: {line.strip()!r}")
        blanks = 0
        while blanks < len(gap) and not gap[blanks].strip():
            blanks += 1
        return blanks, gap[blanks:]

    def _attach_trailing(self, end: int) -> int:
        while end < len(self.lines) and self.lines[end][:1] in (" ", "\t") and self.lines[end].lstrip().startswith("#"):
            end += 1
        return end


def _sink_private_tables(units: list[_Unit], exported: set[str]) -> None:
    changed = True
    while changed:
        private = set().union(*(unit.defines for unit in units if unit.group == PRIVATE))
        changed = False
        for unit in units:
            held = unit.group == PUBLIC and not unit.block and unit.defines
            if held and not any(_public(name, exported) for name in unit.defines) and unit.uses & private:
                unit.group = PRIVATE
                changed = True


def _file_comments(gap: list[str]) -> int:
    end = next((at + 1 for at in range(len(gap) - 1, -1, -1) if not gap[at].strip()), 0)
    while end < min(len(gap), FILE_COMMENT_LINES) and FILE_COMMENT.match(gap[end]):
        end += 1
    return end


def _modules(paths: list[Path] | None) -> list[Path]:
    found: set[Path] = set()
    for path in paths or [DEFAULT_ROOT]:
        found |= set(path.rglob("*.py")) if path.is_dir() else {path}
    return sorted(found)


def _read(path: Path) -> tuple[str, str]:
    data = path.read_bytes()
    encoding = tokenize.detect_encoding(io.BytesIO(data).readline)[0]
    return data.decode(encoding), encoding


def _newline(lines: list[str]) -> str:
    endings = Counter(line[len(line.rstrip("\r\n")):] for line in lines if line.endswith(("\n", "\r")))
    return endings.most_common(1)[0][0] if endings else "\n"


def _gap(blanks: int, definition: bool) -> int:
    return max(blanks, DEFINITION_BLANKS) if definition else blanks


def _start(node: ast.stmt) -> int:
    decorators = getattr(node, "decorator_list", [])
    return min([node.lineno, *(decorator.lineno for decorator in decorators)])


def _order(units: list[_Unit]) -> list[_Unit]:
    needs: list[list[int]] = [[] for _ in units]
    for later in units:
        for earlier in units[:later.index]:
            if _conflict(earlier, later):
                needs[later.index].append(earlier.index)
    done: set[int] = set()
    ordered: list[_Unit] = []
    for unit in sorted(units, key=lambda unit: (unit.group, unit.index)):
        stack = [(unit.index, False)]
        while stack:
            index, expanded = stack.pop()
            if index in done:
                continue
            if expanded:
                done.add(index)
                ordered.append(units[index])
                continue
            stack.append((index, True))
            stack += [(need, False) for need in reversed(needs[index]) if need not in done]
    return ordered


def _conflict(earlier: _Unit, later: _Unit) -> bool:
    if earlier.defines & (later.uses | later.defines) or earlier.uses & later.defines:
        return True
    if earlier.effect and later.effect:
        return True
    return (earlier.effect or later.effect) and bool(earlier.touches & later.touches)


def _public(name: str, exported: set[str]) -> bool:
    return not name.startswith("_") or name in exported or (name.startswith("__") and name.endswith("__"))


def _exported(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None)]
        value = getattr(node, "value", None)
        if (any(isinstance(target, ast.Name) and target.id == "__all__" for target in targets)
                and isinstance(value, (ast.List, ast.Tuple))):
            names |= {item.value for item in value.elts if isinstance(item, ast.Constant) and isinstance(item.value, str)}
    return names


def _overloads(stub: ast.stmt, node: ast.stmt) -> bool:
    functions = (ast.FunctionDef, ast.AsyncFunctionDef)
    return (isinstance(stub, functions) and isinstance(node, functions) and stub.name == node.name
            and any(_decorator_name(decorator) == "overload" for decorator in stub.decorator_list))


def _decorator_name(decorator: ast.expr) -> str:
    target = decorator.func if isinstance(decorator, ast.Call) else decorator
    if isinstance(target, ast.Attribute):
        return target.attr
    return target.id if isinstance(target, ast.Name) else ""


def _has_effect(node: ast.stmt, primary: ast.stmt) -> bool:
    if node is not primary:
        return not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        impure = any(_decorator_name(decorator) not in PURE_DECORATORS for decorator in node.decorator_list)
        return impure or bool(getattr(node, "keywords", None))
    return not isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, *_type_alias_nodes()))


def _type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING")


def _main_guard(test: ast.expr) -> bool:
    return (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == "__name__"
            and any(isinstance(item, ast.Constant) and item.value == "__main__" for item in test.comparators))


def _eager_nodes(node: ast.AST) -> list[ast.AST]:
    found = []
    pending = list(ast.iter_child_nodes(node))
    while pending:
        child = pending.pop()
        found.append(child)
        if not isinstance(child, (*LAZY_SCOPES, *COMPREHENSIONS)):
            pending += ast.iter_child_nodes(child)
    return found


def _type_alias_nodes() -> tuple[type[ast.stmt], ...]:
    """The ``type X = ...`` statement's node class, which Python has from 3.12."""
    if sys.version_info >= (3, 12):
        return (ast.TypeAlias,)
    return ()


def _defines(node: ast.stmt) -> set[str]:
    if isinstance(node, BLOCKS):
        return {node.name}
    names: set[str] = set()
    for child in [node, *_eager_nodes(node)]:
        if isinstance(child, BLOCKS):
            names.add(child.name)
        elif isinstance(child, ast.Name) and isinstance(child.ctx, (ast.Store, ast.Del)):
            names.add(child.id)
        elif isinstance(child, (ast.Import, ast.ImportFrom)):
            names |= {(alias.asname or alias.name).partition(".")[0] for alias in child.names}
        elif (sys.version_info >= (3, 12) and isinstance(child, ast.TypeAlias)
              and isinstance(child.name, ast.Name)):
            names.add(child.name.id)
    return names - {"*"}


def _uses(node: ast.AST, lazy: bool) -> set[str]:
    names: set[str] = set()
    pending: list[ast.AST] = [node]
    while pending:
        child = pending.pop()
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
            names.add(child.id)
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            pending += _signature_parts(child, lazy)
        elif isinstance(child, ast.ClassDef):
            pending += [*child.decorator_list, *child.bases, *child.keywords, *child.body]
        elif isinstance(child, ast.AnnAssign):
            pending += [child.target, *([child.value] if child.value else []), *([] if lazy else [child.annotation])]
        elif isinstance(child, ast.arg):
            continue
        else:
            pending += ast.iter_child_nodes(child)
    return names


def _signature_parts(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda, lazy: bool) -> list[ast.AST]:
    arguments = node.args
    parts: list[ast.AST] = [*arguments.defaults, *(value for value in arguments.kw_defaults if value is not None)]
    if isinstance(node, ast.Lambda):
        return parts
    parts += node.decorator_list
    if not lazy:
        every = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs,
                 *(item for item in (arguments.vararg, arguments.kwarg) if item is not None)]
        parts += [item.annotation for item in every if item.annotation is not None]
        parts += [node.returns] if node.returns is not None else []
    return parts


def _verify(source: str, result: str) -> None:
    before, after = ast.parse(source), ast.parse(result)
    if Counter(ast.dump(node) for node in before.body) != Counter(ast.dump(node) for node in after.body):
        raise OrderError("reordering changed the statements")
    if ast.get_docstring(before) != ast.get_docstring(after):
        raise OrderError("reordering moved the module docstring")
    if _comments(source) != _comments(result):
        raise OrderError("reordering changed the comments")


def _comments(source: str) -> Counter[str]:
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    return Counter(token.string for token in tokens if token.type == tokenize.COMMENT)
