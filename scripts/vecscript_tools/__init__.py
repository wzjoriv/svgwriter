"""vecscript's own developer commands: the W3C SVG 1.1 test suite, conformance scores and generated code.

python scripts/dev.py vecscript fetch-suite
python scripts/dev.py vecscript conformance [--filter shapes] [--report build/conformance.md]
python scripts/dev.py vecscript bench [--count 100000]
python scripts/dev.py vecscript bench-color [--count 1000000]
python scripts/dev.py vecscript gallery
python scripts/dev.py vecscript formats [--format pdf --format tikz] [--out build/formats]
python scripts/dev.py vecscript signatures write|check
python scripts/dev.py vecscript component-names write|check
python scripts/dev.py vecscript order check|write [PATHS...]
python scripts/dev.py vecscript demo-notebooks build|check
python scripts/dev.py vecscript typing sources|tests|user [--update] | stubs
python scripts/dev.py vecscript inkscape-install [--dry-run] [--target DIR]
python scripts/dev.py vecscript inkscape-menus write|check
python scripts/dev.py vecscript theme-keys write|check
python scripts/dev.py vecscript bundled-font [--source DIR]
python scripts/dev.py vecscript map-seeds
"""

from __future__ import annotations

from pathlib import Path

import typer

from ._conformance import run_suite, write_report
from ._demo_notebooks import app as demo_notebooks
from ._demo_outputs import app as demo_outputs
from ._snippets_cli import app as snippets
from ._suite import SUITE_DIR, SUITE_URL, fetch

app = typer.Typer(name="vecscript", help=__doc__, add_completion=False, no_args_is_help=True)
app.add_typer(demo_notebooks, name="demo-notebooks")
app.add_typer(demo_outputs, name="demo-outputs")
app.add_typer(snippets, name="snippets")


@app.command()
def gallery() -> None:
    """Render the README gallery: each example's picture and each demo's tile as a PNG (animations as GIF).

    Example pictures go to docs/_static/tutorial, demo tiles to docs/_static/demos.
    """
    from ._gallery import build_demos, build_gallery

    for path in [*build_gallery(), *build_demos()]:
        typer.echo(f"wrote {path.relative_to(Path.cwd()) if path.is_relative_to(Path.cwd()) else path}")


@app.command("map-seeds")
def map_seeds() -> None:
    """Fetch the map data shipped with vecscript (downtown Lawrence, Massachusetts) from OpenStreetMap again.

    The files in vecscript/library/geo/data seed the map providers' caches, so the docs and tests map offline.
    """
    from ._map_seeds import build

    for path in build():
        typer.echo(f"wrote {path} ({path.stat().st_size // 1024} KB)")


@app.command("fetch-suite")
def fetch_suite(url: str = typer.Option(SUITE_URL, help="Archive URL."),
                target: Path = typer.Option(SUITE_DIR, help="Where to unpack (git-ignored).")) -> None:
    """Download and unpack the W3C SVG 1.1 Second Edition test suite (about 15 MB)."""
    fetch(url, target)
    typer.echo(f"suite ready in {target}")


@app.command()
def conformance(
    suite: Path = typer.Option(SUITE_DIR, help="Suite folder with svg/ and png/."),
    filter: str = typer.Option("", help="Glob or substring of test names."),
    report: Path | None = typer.Option(None, help="Write a Markdown report here."),
    failures: bool = typer.Option(False, help="Print failing tests."),
) -> None:
    """Score round-trip fidelity and rendering against the W3C SVG 1.1 suite."""
    if not (suite / "svg").is_dir():
        typer.echo("suite missing; run: python scripts/dev.py vecscript fetch-suite", err=True)
        raise typer.Exit(2)
    outcomes = run_suite(suite, filter, echo=typer.echo if failures else None)
    for kind in ("roundtrip", "render"):
        scored = [o for o in outcomes if o.status(kind) != "skipped"]
        passed = sum(o.status(kind) == "pass" for o in scored)
        typer.echo(f"{kind:9}: {passed}/{len(scored)} passed ({100.0 * passed / max(len(scored), 1):.1f}%)")
    if report is not None:
        write_report(outcomes, report)
        typer.echo(f"wrote {report}")


@app.command()
def bench(count: int = typer.Option(100_000, help="Elements in the large-tree benchmarks."),
          figures: int = typer.Option(100, help="Documents in the batch benchmarks.")) -> None:
    """Time building, writing, parsing, geometry, rendering and exporting."""
    from ._bench import run

    for timing in run(count, figures):
        typer.echo(f"{timing.name:34} {timing.seconds * 1000:9.1f} ms {timing.per_item_us:10.2f} us/item")


@app.command("bench-color")
def bench_color(count: int = typer.Option(1_000_000, help="Colors in the array benchmarks.")) -> None:
    """Time single colors, color arrays and profile conversions."""
    from ._color_bench import run

    for name, value, unit in run(count):
        typer.echo(f"{name:34}: {value:10.2f} {unit}")


@app.command()
def formats(format: list[str] = typer.Option([], help="Format names; every format that writes when omitted."),
            out: Path = typer.Option(Path("build/formats"), help="Where to write the sheets and scores.")) -> None:
    """Export the feature drawing to every format, render each export and round trip, and score them."""
    from ._formats import audit, feature_drawing, write_report

    reference, results = audit(feature_drawing(), format or None)
    for path in write_report(reference, results, out):
        typer.echo(f"wrote {path}")
    typer.echo((out / "scores.md").read_text(encoding="utf-8"))


@app.command()
def signatures(action: str = typer.Argument(..., help="write: regenerate; check: fail when stale.")) -> None:
    """Generate every element class's typed __init__ from its attribute groups, or check the generated code is current."""
    from ._signatures import check, write

    if action == "write":
        for path in write():
            typer.echo(f"wrote {path.relative_to(Path.cwd()) if path.is_relative_to(Path.cwd()) else path}")
    elif action == "check":
        stale = check()
        for path in stale:
            typer.echo(f"stale: {path}", err=True)
        if stale:
            typer.echo("run: python scripts/dev.py vecscript signatures write", err=True)
            raise typer.Exit(1)
        typer.echo("element signatures are current")
    else:
        raise typer.BadParameter("use write or check", param_hint="ACTION")


@app.command("typing")
def typing_gate(kind: str = typer.Argument(..., help="sources: the package against the baseline; stubs: the generated stubs; tests: the test files against their own baseline; user: the demos, tutorial, docs blocks and scripts against the generated stubs and their own baseline."),
           update: bool = typer.Option(False, help="sources, tests, user: rewrite the baseline with the current counts."),
           show: bool = typer.Option(False, help="List every error, not only the counts that changed.")) -> None:
    """Run pyright (basic): the sources, the tests and the user-facing code may not add errors over their baselines; the generated stubs may have none."""
    import json

    from ._typing import BASELINES, compare, counts, describe, run

    if kind not in ("sources", "stubs", "tests", "user"):
        raise typer.BadParameter("use sources, stubs, tests or user", param_hint="KIND")
    found = run(kind)
    if show or kind == "stubs":
        for diagnostic in found:
            typer.echo(describe(diagnostic))
    if kind == "stubs":
        if not any(Path("vecscript").rglob("*.pyi")):
            typer.echo("no stubs; run: python scripts/dev.py stub generate", err=True)
            raise typer.Exit(2)
        typer.echo(f"stubs: {len(found)} pyright errors")
        raise typer.Exit(1 if found else 0)
    baseline_file = BASELINES[kind]
    current = counts(found)
    if update:
        baseline_file.write_text(json.dumps(current, indent=1) + "\n", encoding="utf-8", newline="\n")
        typer.echo(f"wrote {baseline_file.name}: {len(found)} errors")
        return
    baseline = json.loads(baseline_file.read_text(encoding="utf-8"))
    worse, better = compare(current, baseline)
    total = sum(sum(rules.values()) for rules in baseline.values())
    typer.echo(f"{kind}: {len(found)} pyright errors (baseline {total})")
    for line in better:
        typer.echo(f"fewer: {line}")
    if better and not worse:
        typer.echo(f"lower the baseline: python scripts/dev.py vecscript typing {kind} --update")
    if worse:
        for diagnostic in found:
            if any(line.startswith(f"{diagnostic['file']}: {diagnostic['rule']} ") for line in worse):
                typer.echo(describe(diagnostic), err=True)
        for line in worse:
            typer.echo(f"more: {line}", err=True)
        raise typer.Exit(1)


@app.command("component-names")
def component_names(action: str = typer.Argument(..., help="write: regenerate; check: fail when stale.")) -> None:
    """Write the typed names of the built-in components into vecscript/library/components.py, or check them."""
    from ._component_names import check, write

    if action == "write":
        for path in write():
            typer.echo(f"wrote {path}")
    elif action == "check":
        stale = check()
        if stale:
            typer.echo("stale component names; run: python scripts/dev.py vecscript component-names write", err=True)
            raise typer.Exit(1)
    else:
        raise typer.BadParameter("write or check")


@app.command()
def order(action: str = typer.Argument(..., help="check: list modules out of order; write: reorder them."),
          paths: list[Path] | None = typer.Argument(None, help="Files or folders; the vecscript package when omitted.")) -> None:
    """Put each module's public names first and its private helpers last, keeping what import time needs above."""
    from ._order import OrderError, check, write

    if action == "write":
        try:
            for path in write(paths):
                typer.echo(f"wrote {path}")
        except OrderError as error:
            typer.echo(f"refused: {error}", err=True)
            raise typer.Exit(1) from error
    elif action == "check":
        found = check(paths)
        for finding in found:
            typer.echo(str(finding))
        if found:
            typer.echo("run: python scripts/dev.py vecscript order write", err=True)
            raise typer.Exit(1)
        typer.echo("modules are in order")
    else:
        raise typer.BadParameter("use write or check", param_hint="ACTION")


@app.command("inkscape-menus")
def inkscape_menus(action: str = typer.Argument(..., help="write: regenerate; check: fail when stale.")) -> None:
    """Regenerate the icon and theme menus of the Inkscape extensions from vs.icons and vs.themes."""
    from ._inkscape_menus import check, write

    if action == "write":
        for path in write():
            typer.echo(f"wrote {path}")
    elif action == "check":
        if check():
            typer.echo("stale Inkscape menus; run: python scripts/dev.py vecscript inkscape-menus write", err=True)
            raise typer.Exit(1)
    else:
        raise typer.BadParameter("write or check")


@app.command("theme-keys")
def theme_keys(action: str = typer.Argument(..., help="write: regenerate; check: fail when stale.")) -> None:
    """Regenerate docs/reference/theme-keys.md from the keys the built-in theme files declare."""
    from ._theme_keys import check, write

    if action == "write":
        for path in write():
            typer.echo(f"wrote {path}")
    elif action == "check":
        if check():
            typer.echo("stale theme key reference; run: python scripts/dev.py vecscript theme-keys write", err=True)
            raise typer.Exit(1)
    else:
        raise typer.BadParameter("write or check")


@app.command("inkscape-install")
def inkscape_install(dry_run: bool = typer.Option(False, help="List what would be copied without copying."),
                     target: Path | None = typer.Option(None, help="Extensions folder; Inkscape's user folder when omitted.")) -> None:
    """Copy plugins/inkscape into Inkscape's user extensions folder (restart Inkscape afterwards)."""
    import sys

    from ._inkscape import install, target_folder

    folder = target or target_folder()
    for path in install(folder, dry_run=dry_run):
        typer.echo(f"{'would write' if dry_run else 'wrote'} {path}")
    typer.echo(f"if Inkscape's Python lacks vecscript, set VECSCRIPT_PYTHON={sys.executable}")


@app.command("bundled-font")
def bundled_font(source: Path | None = typer.Option(None, help="Folder holding DejaVuSans.ttf, DejaVuSans-Bold.ttf and LICENSE_DEJAVU; matplotlib's when omitted.")) -> None:
    """Remake the bundled DejaVu Sans subset in vecscript/_internal/_typography/fonts."""
    from ._bundled_font import build, source_folder

    for path in build(source or source_folder()):
        typer.echo(f"wrote {path} ({path.stat().st_size // 1024} KB)")
