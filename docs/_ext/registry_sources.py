"""
``{registry-sources}``: a table of where each registry's built-in entries are defined, made at build time.
"""

from __future__ import annotations

import importlib
import inspect
from collections import Counter
from pathlib import Path
from typing import Any

from docutils import nodes
from docutils.parsers.rst import Directive

ROOT = Path(__file__).resolve().parents[2]
BLOB = "https://github.com/wzjoriv/svgwriter/blob/main/"


def _file(module: str) -> str | None:
    """The repository path of *module*, or None outside svgwriter."""
    if not module.startswith("svgwriter"):
        return None
    found = getattr(importlib.import_module(module), "__file__", None)
    return Path(found).resolve().relative_to(ROOT).as_posix() if found else None


def _where(registry: Any, name: str, kinds: int) -> str:
    """The module that defines the built-in *name*: its function or class, its own class when the registry holds
    instances of several classes, else the module that registered it."""
    item = registry.get(name)
    item = inspect.unwrap(item) if hasattr(item, "__wrapped__") else item
    if inspect.isfunction(item) or isinstance(item, type):
        return item.__module__
    origin = registry.origins.get(name, "")
    if kinds > 1 or not origin.startswith("svgwriter"):
        return type(item).__module__
    return origin


TAGS = ("components", "presets", "effects", "platform")
"""The registry tags, in the order the table shows them."""


def rows() -> list[tuple[str, str, int, list[tuple[str, int]]]]:
    """One row per registry, grouped by tag: its tag, kind, built-in count and the files defining them with
    their counts."""
    import svgwriter as svg

    out = []
    for tag in TAGS:
        for kind in svg.registry.list(tag):
            registry = getattr(svg.registry, kind)
            names = [name for name in registry.list() if name not in registry.user]
            kinds = len({type(registry.get(name)) for name in names})
            files = Counter(_file(_where(registry, name, kinds)) or "(outside svgwriter)" for name in names)
            out.append((tag, kind, len(names), sorted(files.items())))
    return out


def _cell(*children: nodes.Node) -> nodes.entry:
    entry = nodes.entry()
    entry += nodes.paragraph("", "", *children)
    return entry


class RegistrySources(Directive):
    """``{registry-sources}``: the table, one row per registry."""

    def run(self) -> list[nodes.Node]:
        group = nodes.tgroup(cols=4)
        for width in (12, 18, 8, 62):
            group += nodes.colspec(colwidth=width)
        head = nodes.thead()
        row = nodes.row()
        for title in ("Tag", "Registry", "Built in", "Defined in"):
            row += _cell(nodes.Text(title))
        head += row
        group += head
        body = nodes.tbody()
        for tag, kind, count, files in rows():
            row = nodes.row()
            row += _cell(nodes.Text(tag))
            row += _cell(nodes.literal("", f"svg.registry.{kind}"))
            row += _cell(nodes.Text(str(count)))
            links: list[nodes.Node] = []
            for path, shown in files:
                if links:
                    links.append(nodes.Text(", "))
                label = nodes.literal("", path)
                links.append(nodes.reference("", "", label, refuri=BLOB + path) if path.startswith("svgwriter") else label)
                if len(files) > 1:
                    links.append(nodes.Text(f" ({shown})"))
            row += _cell(*links)
            body += row
        group += body
        table = nodes.table()
        table += group
        return [table]


def setup(app: Any) -> dict[str, Any]:
    app.add_directive("registry-sources", RegistrySources)
    return {"parallel_read_safe": True, "env_version": 1}
