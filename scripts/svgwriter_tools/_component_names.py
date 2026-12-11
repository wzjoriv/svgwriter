"""
The typed names of the built-in components in ``svgwriter/library/components.py``, for editors and type checkers.

``svg.components`` resolves names at run time (``__getattr__``); this writes a ``TYPE_CHECKING`` block naming
each built-in component, under its registered name and its class name, with its real type, and one class per
dotted prefix (``charts``). Names packages add at run time still go through ``__getattr__``.
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path

__all__ = ["block", "check", "write"]

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "svgwriter" / "library" / "components.py"
STUB = TARGET.with_suffix(".pyi")
MANUAL = ("# stubpy: manual begin", "# stubpy: manual end")
BEGIN = "# -- built-in component names for type checkers (python scripts/dev.py svgwriter component-names write)"
END = "# -- end of built-in component names"


def _public_path(item: object) -> str | None:
    """A dotted path through public modules that reaches *item*, or None."""
    name = getattr(item, "__name__", None)
    parts = getattr(item, "__module__", "").split(".")
    while parts:
        if not parts[-1].startswith("_"):
            module = importlib.import_module(".".join(parts))
            if getattr(module, name, None) is item:
                return f"{'.'.join(parts)}.{name}"
        parts.pop()
    return None


def _kind(item: object) -> str:
    if not isinstance(item, type):
        return "svgwriter.library.components.FunctionComponent[..., Any]"
    path = _public_path(item)
    if path is None:
        return "Any"
    return f"type[{path}]" if isinstance(item, type) else "Any"


def _key(name: str) -> str:
    return name.replace("_", "").lower()


def block(*, stub: bool = False) -> str:
    """The generated block: built-in names with their types, nested groups for dotted prefixes.

    The source gets it under ``if TYPE_CHECKING:``; the stub (*stub*) at the top level, in a manual block
    stubpy keeps, because stubpy leaves ``TYPE_CHECKING`` declarations out of the stubs it writes.
    """
    from svgwriter._internal._component import COMPONENTS

    COMPONENTS.list()
    groups: dict[str, list[tuple[str, object]]] = {}
    for name in sorted(COMPONENTS.builtins):
        prefix, _, local = name.rpartition(".")
        groups.setdefault(prefix, []).append((local, COMPONENTS.builtins[name]))

    def lines(entries: list[tuple[str, object]], indent: str) -> list[str]:
        out = []
        for local, item in entries:
            kind = _kind(item)
            out.append(f"{indent}{local}: {kind}")
            spelled = getattr(item, "__name__", None)
            if isinstance(spelled, str) and spelled != local and _key(spelled) == _key(local):
                out.append(f"{indent}{spelled}: {kind}")
        return out

    body = ["if TYPE_CHECKING:", "    import svgwriter", ""]
    for prefix in sorted(p for p in groups if p):
        title = "".join(part.title() for part in prefix.split("."))
        body += [f"    class _{title}Components:", f'        """The built-in components under ``{prefix}.``."""', ""]
        body += lines(groups[prefix], "        ")
        body.append("")
        body.append("        def __getattr__(self, name: str) -> Any: ...")
        body.append("")
    body += lines(groups.get("", []), "    ")
    body += [f"    {prefix}: _{''.join(part.title() for part in prefix.split('.'))}Components"
             for prefix in sorted(p for p in groups if p)]
    if stub:
        body = ["import svgwriter", "from typing import Any", ""] + [line[4:] for line in body[3:]]
        return "\n".join([MANUAL[0], BEGIN, *body, END, MANUAL[1]])
    return "\n".join([BEGIN, *body, END])


def _replaced(path: Path, text: str) -> str:
    stub = path.suffix == ".pyi"
    if stub:
        pattern = re.compile(re.escape(MANUAL[0]) + r"\n" + re.escape(BEGIN) + ".*?" + re.escape(END) + r"\n"
                             + re.escape(MANUAL[1]), re.S)
        if not pattern.search(text):
            return text.rstrip() + "\n\n" + block(stub=True) + "\n"
    else:
        pattern = re.compile(re.escape(BEGIN) + ".*?" + re.escape(END), re.S)
        if not pattern.search(text):
            raise RuntimeError(f"{path} has no generated block; add the two marker lines first")
    return pattern.sub(lambda _: block(stub=stub), text)


def write() -> list[Path]:
    """Rewrite the blocks of the module and its stub; return the files that changed."""
    changed = []
    for path in (TARGET, STUB):
        text = path.read_text(encoding="utf-8")
        new = _replaced(path, text)
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed.append(path)
    return changed


def check() -> list[Path]:
    """The files whose block is stale."""
    return [path for path in (TARGET, STUB) if _replaced(path, path.read_text(encoding="utf-8"))
            != path.read_text(encoding="utf-8")]
