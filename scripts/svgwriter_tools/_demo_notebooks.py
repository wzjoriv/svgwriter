"""Notebooks of the demo projects: each demo's ``main.py`` cells, run with pictures, saved as ``<name>.ipynb``.

The cells come from the shared devkit notebooks tool. The project's own ``__main__`` cell is replaced by cells
that load the project, offer ``project.explore`` on the demo's controls, draw a few stills with
``project.draw`` for other control values (``[tool.demo-notebooks] stills`` in the demo's ``svgwriter.toml``)
and show every output as SVG with ``project.preview``, built from a quick copy of the demo.
"""

from __future__ import annotations

import ast
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Annotated, Any

import tomlkit
import typer
from devkit.config import section
from devkit.notebooks import DEFAULT_KERNEL, DEFAULT_TIMEOUT, dump, execute, notebook_of, output_hook, sources
from devkit.paths import shown

__all__ = ["app", "controlled", "demo_names", "notebook_path", "notebook_text", "stale", "stills"]

ROOT = Path(__file__).resolve().parents[2]
DEMOS = ROOT / "demos"
MANIFEST = "svgwriter.toml"
SCRIPT = "main.py"
ENTRY_GUARD = "if __name__ =="
SKIPPED = ("output", "__pycache__", ".ipynb_checkpoints")
CONTROLS_DECORATOR = "controls"
WIDGET_MIME = "application/vnd.jupyter.widget-view+json"
QUICK_SVG = {"solar-system-lesson": {"fps": 6}}
STILLS_TABLE = ("tool", "demo-notebooks", "stills")
"""Where a demo's ``svgwriter.toml`` lists the control values of its notebook stills."""
SETUP = "project = svg.Project.load()"
SETUP_NOTE = ("`project.draw` and `project.explore` draw on a page of the project's size in its theme, as "
              "`svgwriter build` does.")
IMPORTS = ("import svgwriter as svg",)
IMPORT_STARTS = ("import ", "from ")
IMPORT_GROUPS = 3
INTERACT_NOTE = ("Every control of `{function}` becomes an input: in a running notebook (with the `widget` "
                 "extra) this panel redraws the drawing as you change them. A saved notebook cannot keep "
                 "live widgets, so the stills below show other values.")
INTERACT = "project.explore({function})"
STILLS_NOTE = "The same function for other control values."
STILL = "project.draw({function}{arguments})"
SHOW_NOTE = ("`project.preview` builds the outputs listed in `svgwriter.toml` (here only the SVG, which keeps "
             "animations as SMIL) and shows each one.")
SHOW = 'project.preview(["svg"])'
HELP = {"help_option_names": ["-h", "--help"]}

app = typer.Typer(name="demo-notebooks", help="Jupyter notebooks of the demos, written as demos/<name>/<name>.ipynb.",
                  add_completion=False, no_args_is_help=True, context_settings=HELP)


def demo_names() -> list[str]:
    """Names of the demo projects, sorted."""
    return sorted(path.name for path in DEMOS.iterdir() if (path / MANIFEST).is_file())


def notebook_path(name: str) -> Path:
    """Where the notebook of demo *name* is saved."""
    return DEMOS / name / f"{name}.ipynb"


def stills(name: str) -> list[dict[str, Any]]:
    """The control values of demo *name*'s notebook stills, from ``[tool.demo-notebooks] stills`` in its manifest."""
    table: Any = tomlkit.parse((DEMOS / name / MANIFEST).read_text(encoding="utf-8")).unwrap()
    for key in STILLS_TABLE:
        table = table.get(key, {}) if isinstance(table, dict) else {}
    return [dict(values) for values in table] if isinstance(table, list) else []


def controlled(name: str) -> list[str]:
    """Names of the functions of demo *name*'s ``main.py`` that declare controls with ``@svg.widgets.controls``."""
    tree = ast.parse((DEMOS / name / SCRIPT).read_text(encoding="utf-8"))
    return [node.name for node in tree.body if isinstance(node, ast.FunctionDef)
            and any(isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                    and call.func.attr == CONTROLS_DECORATOR for call in node.decorator_list)]


def _cell(kind: str, source: str) -> dict[str, Any]:
    cell: dict[str, Any] = {"cell_type": kind, "metadata": {}, "source": source}
    if kind == "code":
        cell.update(execution_count=None, outputs=[])
    return cell


def notebook_text(name: str) -> dict[str, Any]:
    """The notebook of demo *name* without outputs: its ``main.py`` cells plus the generated cells."""
    notebook = notebook_of((DEMOS / name / SCRIPT).read_text(encoding="utf-8"), DEFAULT_KERNEL)
    cells = [cell for cell in notebook["cells"]
             if not (cell["cell_type"] == "code" and cell["source"].startswith(ENTRY_GUARD))]
    cells[1:1] = [_cell("markdown", SETUP_NOTE), _cell("code", SETUP)]
    functions = controlled(name)
    if functions:
        function = functions[0]
        cells += [_cell("markdown", INTERACT_NOTE.format(function=function)),
                  _cell("code", INTERACT.format(function=function)),
                  _cell("markdown", STILLS_NOTE)]
        cells += [_cell("code", STILL.format(function=function, arguments="".join(
            f", {key}={value!r}" for key, value in values.items()))) for values in stills(name)]
    cells += [_cell("markdown", SHOW_NOTE), _cell("code", SHOW)]
    cells = _one_import_cell(cells, name)
    for index, cell in enumerate(cells):
        cell["id"] = f"cell-{index}"
    notebook["cells"] = cells
    return notebook


def _import_rank(line: str, local: set[str]) -> int:
    """0 for the standard library, 1 for installed packages, 2 for the demo's own packages."""
    top = line.split()[1].split(".")[0]
    return 0 if top in sys.stdlib_module_names else 2 if top in local else 1


def _split_imports(source: str) -> tuple[list[str], str]:
    """The top-level import statements of *source* (a parenthesized one stays whole) and the code without them."""
    lines = source.splitlines()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        found = [line for line in lines if line.startswith(IMPORT_STARTS)]
        return found, "\n".join(line for line in lines if not line.startswith(IMPORT_STARTS)).strip("\n")
    spans = [(node.lineno, node.end_lineno or node.lineno) for node in tree.body
             if isinstance(node, ast.Import | ast.ImportFrom)]
    taken = {number for first, last in spans for number in range(first, last + 1)}
    found = ["\n".join(lines[first - 1:last]) for first, last in spans]
    return found, "\n".join(line for number, line in enumerate(lines, 1) if number not in taken).strip("\n")


def _one_import_cell(cells: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    """Move every import of every code cell into one code cell after the title, each import once."""
    imports: list[str] = list(IMPORTS)
    kept: list[dict[str, Any]] = []
    for cell in cells:
        if cell["cell_type"] != "code":
            kept.append(cell)
            continue
        found, body = _split_imports(cell["source"])
        imports += [line for line in found if line not in imports]
        if body:
            kept.append({**cell, "source": body})
    local = {path.name for path in (DEMOS / name).iterdir() if path.is_dir()}
    ranks = [_import_rank(line, local) for line in imports]
    blocks = ["\n".join(sorted(line for line, kind in zip(imports, ranks, strict=True) if kind == rank))
              for rank in range(IMPORT_GROUPS)]
    kept.insert(1, _cell("code", "\n\n".join(block for block in blocks if block)))
    return kept


def _without_widgets(notebook: dict[str, Any]) -> None:
    """Drop outputs that are live widgets, which a saved notebook cannot keep."""
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            cell["outputs"] = [output for output in cell["outputs"] if WIDGET_MIME not in output.get("data", {})]


def _quick_copy(name: str, folder: Path) -> Path:
    """Copy demo *name* into *folder* with small SVG animation settings where it animates, and return the copy."""
    root = folder / name
    shutil.copytree(DEMOS / name, root, ignore=shutil.ignore_patterns(*SKIPPED))
    manifest = root / MANIFEST
    document = tomlkit.parse(manifest.read_text(encoding="utf-8"))
    if name in QUICK_SVG:
        document["outputs"]["svg"] = QUICK_SVG[name]
        manifest.write_text(tomlkit.dumps(document), encoding="utf-8")
    return root


def stale() -> list[Path]:
    """Notebooks that are missing or whose cells differ from their demo's ``main.py``."""
    found = []
    for name in demo_names():
        target = notebook_path(name)
        have = sources(json.loads(target.read_text(encoding="utf-8"))) if target.is_file() else None
        if have != sources(notebook_text(name)):
            found.append(target)
    return found


@app.command()
def build(names: Annotated[list[str] | None, typer.Argument(help="Only these demos.")] = None,
          no_run: Annotated[bool, typer.Option("--no-run", help="Write the cells without running them.")] = False) -> None:
    """Write demos/<name>/<name>.ipynb for each demo, run in a quick copy of the demo so the outputs are saved."""
    chosen = [name for name in demo_names() if not names or name in names]
    config = section("notebooks") or {}
    drop, hook = config.get("drop", []), output_hook(config.get("outputs"))
    for number, name in enumerate(chosen, 1):
        started = time.perf_counter()
        typer.echo(f"[{number}/{len(chosen)}] {name}: {'writing cells' if no_run else 'running in a quick copy'} ...")
        notebook = notebook_text(name)
        if not no_run:
            with tempfile.TemporaryDirectory(prefix="demo-nb-") as work:
                notebook = execute(notebook, _quick_copy(name, Path(work)), DEFAULT_TIMEOUT, DEFAULT_KERNEL,
                                    drop, hook)
            _without_widgets(notebook)
        target = notebook_path(name)
        target.write_text(dump(notebook), encoding="utf-8", newline="\n")
        typer.echo(f"[{number}/{len(chosen)}] {name}: wrote {shown(target)} in {time.perf_counter() - started:.1f}s")
    typer.echo(f"{len(chosen)} notebook(s) built")


@app.command()
def check() -> None:
    """Exit 1 when a demo's notebook is missing or its cells differ from main.py (outputs are not compared)."""
    found = stale()
    for path in found:
        typer.echo(f"stale: {shown(path)}", err=True)
    if found:
        typer.echo(f"{len(found)} notebook(s) out of date: run `svgwriter demo-notebooks build`", err=True)
        raise typer.Exit(1)
    typer.echo("demo notebooks up to date")
