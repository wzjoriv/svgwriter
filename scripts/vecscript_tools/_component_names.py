"""
The typed names of the built-in components in ``vecscript/library/components.py``, for editors and type checkers.

``vs.components`` resolves names at run time (``__getattr__``); this writes a ``TYPE_CHECKING`` block naming
each built-in component, under its registered name and its class name, with its real type, and one class per
dotted prefix (``charts``). The same names go into ``AddedComponents`` (``doc.components``) in
``vecscript/model/elements/core/_adding.py``. Names packages add at run time still go through ``__getattr__``.
"""

from __future__ import annotations

import functools
import importlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

__all__ = ["block", "check", "unlisted", "write"]

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "vecscript" / "library" / "components.py"
VIEW = ROOT / "vecscript" / "model" / "elements" / "core" / "_adding.py"
BEGIN = "# -- built-in component names for type checkers (python scripts/dev.py vecscript component-names write)"
END = "# -- end of built-in component names"
_UNLISTED = """
import importlib, json, pkgutil
import vecscript
from vecscript._internal._component import COMPONENTS

listed = set(COMPONENTS.list())
for info in pkgutil.walk_packages(vecscript.__path__, "vecscript."):
    if not info.name.endswith(".__main__"):
        importlib.import_module(info.name)
print(json.dumps({name: COMPONENTS.find(name).__module__ for name in set(COMPONENTS.list()) - listed
                  if COMPONENTS.find(name).__module__.startswith("vecscript.")}))
"""


def _public_path(item: object) -> str | None:
    """A dotted path through public modules that reaches *item*, or None."""
    name = getattr(item, "__name__", None)
    parts = getattr(item, "__module__", "").split(".")
    while name and parts:
        if not parts[-1].startswith("_"):
            module = importlib.import_module(".".join(parts))
            if getattr(module, name, None) is item:
                return f"{'.'.join(parts)}.{name}"
        parts.pop()
    return None


def _kind(item: object) -> str:
    if not isinstance(item, type):
        return "vecscript.library.components.FunctionComponent[..., Any]"
    path = _public_path(item)
    if path is None:
        return "Any"
    return f"type[{path}]" if isinstance(item, type) else "Any"


def _key(name: str) -> str:
    return name.replace("_", "").lower()


@functools.cache
def unlisted() -> dict[str, str]:
    """Built-in components that register only when a module outside ``COMPONENT_MODULES`` is imported.

    A fresh interpreter reads the component registry, then imports every vecscript module; the names that appear
    only after that are built-ins the registry misses.

    Returns
    -------
    dict of str to str
        Each missed component's name and the module it registers from; empty when the list is complete.
    """
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, (str(ROOT), os.environ.get("PYTHONPATH"))))}
    found = subprocess.run([sys.executable, "-c", _UNLISTED], capture_output=True, text=True, check=True, cwd=ROOT,
                           env=env)
    return dict(sorted(json.loads(found.stdout.strip().splitlines()[-1]).items()))


def _groups() -> dict[str, list[tuple[str, object]]]:
    from vecscript._internal._component import COMPONENTS

    missed = unlisted()
    if missed:
        listing = ", ".join(f"{name} ({module})" for name, module in missed.items())
        raise RuntimeError(f"built-in components outside COMPONENT_MODULES in vecscript/_internal/_constants.py: "
                           f"{listing}; add their modules there")
    COMPONENTS.list()
    groups: dict[str, list[tuple[str, object]]] = {}
    for name in sorted(COMPONENTS.builtins):
        prefix, _, local = name.rpartition(".")
        groups.setdefault(prefix, []).append((local, COMPONENTS.builtins[name]))
    return groups


def _lines(entries: list[tuple[str, object]], indent: str) -> list[str]:
    out = []
    for local, item in entries:
        kind = _kind(item)
        out.append(f"{indent}{local}: {kind}")
        spelled = getattr(item, "__name__", None)
        if isinstance(spelled, str) and spelled != local and _key(spelled) == _key(local):
            out.append(f"{indent}{spelled}: {kind}")
    return out


def _group_class(prefix: str) -> str:
    return f"_{''.join(part.title() for part in prefix.split('.'))}Components"


def view_block() -> str:
    """The block inside ``AddedComponents``: the top-level names typed for ``doc.components``."""
    groups = _groups()
    body = ["    if TYPE_CHECKING:"]
    body += _lines(groups.get("", []), "        ")
    body += [f"        {prefix}: vecscript.library.components.{_group_class(prefix)}"
             for prefix in sorted(p for p in groups if p)]
    return "\n".join([f"    {BEGIN}", *body, f"    {END}"])


def block() -> str:
    """The generated block: built-in names with their types under ``if TYPE_CHECKING:``, nested groups for
    dotted prefixes. stubpy carries it into the stub."""
    groups = _groups()
    body = []
    for prefix in sorted(p for p in groups if p):
        body += [f"    class {_group_class(prefix)}:", f'        """The built-in components under ``{prefix}.``."""', ""]
        body += _lines(groups[prefix], "        ")
        body.append("")
        body.append("        def __getattr__(self, name: str) -> Any: ...")
        body.append("")
    body += _lines(groups.get("", []), "    ")
    body += [f"    {prefix}: {_group_class(prefix)}" for prefix in sorted(p for p in groups if p)]
    imports = [f"    import {name}" for name in _modules(body)]
    return "\n".join([BEGIN, "if TYPE_CHECKING:", "    import vecscript", *imports, "", *body, END])


def _modules(lines: list[str]) -> list[str]:
    """The ``vecscript`` submodules the typed names refer to; each needs its own import for type checkers."""
    found = {match.rsplit(".", 1)[0] for line in lines for match in re.findall(r"vecscript(?:\.\w+)+", line)}
    return sorted(found - {"vecscript"})


def _replaced(path: Path, text: str) -> str:
    made = block() if path == TARGET else view_block()
    pattern = re.compile(r"[ \t]*" + re.escape(BEGIN) + ".*?" + re.escape(END), re.S)
    if not pattern.search(text):
        raise RuntimeError(f"{path} has no generated block; add the two marker lines first")
    text = pattern.sub(lambda _: made, text)
    return text if path == TARGET else _with_imports(text, _modules(made.splitlines()))


def _with_imports(text: str, modules: list[str]) -> str:
    """*text* with an ``import`` under its first ``if TYPE_CHECKING:`` for each module the view block names."""
    anchor = "if TYPE_CHECKING:\n    import vecscript\n"
    if anchor not in text:
        raise RuntimeError(f"{VIEW} needs '{anchor.strip()}' at module level for the names it types")
    head, _, rest = text.partition(anchor)
    listed = re.match(r"(?:    import vecscript\.[\w.]+\n)*", rest)
    present = re.findall(r"import (\S+)", listed.group()) if listed else []
    lines = "".join(f"    import {name}\n" for name in sorted(set(present) | set(modules)))
    return head + anchor + lines + rest[listed.end() if listed else 0:]


def write() -> list[Path]:
    """Rewrite the blocks; return the files that changed."""
    changed = []
    for path in (TARGET, VIEW):
        text = path.read_text(encoding="utf-8")
        new = _replaced(path, text)
        if new != text:
            path.write_bytes(new.encode("utf-8"))
            changed.append(path)
    return changed


def check() -> list[Path]:
    """The files whose block is stale."""
    stale = []
    for path in (TARGET, VIEW):
        text = path.read_text(encoding="utf-8")
        if _replaced(path, text) != text:
            stale.append(path)
    return stale
