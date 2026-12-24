# Contributing

How to work on svgwriter itself: the development install, the developer commands, the house
conventions, the rules every public name follows and how closely svgwriter follows SVG. For how the
package is organized, see {doc}`development/architecture`.

## Developer tools

Every developer command runs through one entry point, `python scripts/dev.py`, a devkit application
configured in the `[tool.devkit*]` tables of `pyproject.toml`. The project's own commands live in
`scripts/svgwriter_tools` and sit under `dev.py svgwriter`. Add `--help` to any command for its options.

```console
$ pip install -e ".[dev,test]"         # a development install from a clone of the repository
$ python scripts/dev.py --help
```

### Checking a change

| Command | What it does |
|---|---|
| `dev.py check` | Lint (ruff), the tests, the docs build with warnings as errors and the project's own checks; exits 1 when a check finds problems, 2 on a usage or config error. `--no-docs` skips the docs. |
| `dev.py test [tier] [-- pytest args]` | Runs a test tier, memory-capped and logged to `build/test-logs`. |
| `dev.py svgwriter signatures check` | Fails when a generated element `__init__` is out of date; `write` regenerates them. |
| `dev.py svgwriter order check` | Lists modules whose private helpers come before their public names; `write` reorders them, keeping what import time needs above. |
| `dev.py svgwriter typing sources` | Pyright (basic) on the `.py` files: no errors beyond `scripts/svgwriter_tools/pyright_baseline.json`. `--update` rewrites the baseline. |
| `dev.py svgwriter typing stubs` | Pyright on the generated `.pyi` files: no errors allowed. |
| `dev.py svgwriter typing tests` | Pyright on the test files: no errors beyond `scripts/svgwriter_tools/pyright_baseline_tests.json`. `--update` rewrites the baseline. |
| `dev.py stub generate` | Writes the `.pyi` stubs (git-ignored; the release workflow builds the shipped ones). `stub check` fails on stale stubs; `stub docstrings` syncs docstrings into hand-written stubs. |
| `dev.py stub check` | Regenerates the stubs in memory and fails on any `.pyi` that differs (stale) or has no `.py` left (orphan). Run it when an editor shows types that do not match the code: old `.pyi` files beside the sources win over them, and `stub generate` rewrites the stale ones and deletes the orphans. |

#### Test tiers

| Tier | Runs |
|---|---|
| `quick` (default) | The whole suite on every core. |
| `fast` | Everything except tests marked `slow` (tutorial steps, notebook kernels, full builds). |
| `cov` | The whole suite with a coverage report. |

Pass more pytest arguments after `--`, for example `dev.py test fast -- tests/model -k transform`.
`--dry-run` prints the commands without running them.

Tests that run an external program for real carry a marker and skip, with the install command, where the
program is missing: `@pytest.mark.ffmpeg` for video encoding and `@pytest.mark.tool("dot")` (any of
`dot`, `d2`, `mmdc`, `plantuml`, `inkscape`, `latex`, `dvisvgm`) for the diagram tools, TeX and Inkscape.
Select them with `-m ffmpeg` or `-m tool`. Tests of the calling contract use stand-in programs instead
and run everywhere.

#### Continuous integration

`.github/workflows/ci.yml` runs these jobs:

| Job | Runs | When |
|---|---|---|
| `quick` | Lint, stubs, type checks, notebook checks and the suite on one Python (pull requests skip `slow`) | Every pull request and push |
| `core` | An install without extras, and the `pure` tests with skia and uharfbuzz blocked, as in Pyodide | Every pull request and push |
| `full` | The suite on every supported Python on Linux, the oldest and newest on Windows and macOS | Pushes to main (unless the merged pull request already passed it), by hand, and the `full-tests` label |
| `coverage` | The suite with a coverage report | Pushes to main and by hand |
| `ffmpeg` | The `ffmpeg` tests, with ffmpeg installed | Weekly, by hand, and the `ffmpeg-tests` label |
| `tools` | The `tool` tests, with Graphviz, D2, the Mermaid CLI, PlantUML, Inkscape (under a virtual display) and TeX installed | Weekly, by hand, and the `tools-tests` label |

The `test` extra includes every optional library, `fonts` (brotli) and `video` (PyAV) among them, so their
tests run in every job. A label runs its job on a pull request without the rest of the matrix; add it when
a change touches what that job covers (the diagram importers, the Inkscape extensions, TeX math).

### Generated content

| Command | What it does |
|---|---|
| `dev.py notebooks build` / `check` | Builds the tutorial notebooks from the `# %%` cell scripts in `tutorial/`, run so outputs are saved; `check` fails when a notebook's cells differ from its script. |
| `dev.py svgwriter demo-notebooks build` / `check` | The same for the demos: `demos/<name>/<name>.ipynb`. |
| `dev.py svgwriter demo-outputs` | The demos' committed outputs (SVG, PDF, PNG, PPTX). |
| `dev.py svgwriter gallery` | Renders each tutorial step's picture and each demo's tile as a PNG (animations as GIF). |
| `dev.py svgwriter snippets` | What the docs' code snippets show: their pictures and printed text. |
| `dev.py svgwriter inkscape-install` | Copies `plugins/inkscape` into Inkscape's user extensions folder (`%APPDATA%/inkscape/extensions/svgwriter` on Windows, `~/.config/inkscape/extensions/svgwriter` on Linux); `--dry-run` lists the files, `--target DIR` picks another folder. |
| `dev.py logo` | Renders the logo assets from the source function configured in `[tool.devkit.logo]`. |

### Documentation

| Command | What it does |
|---|---|
| `dev.py docs` | Builds these docs (Sphinx) into `docs/_build/html`. `--clean` rebuilds every page; `--open` shows the result. |

### Measuring

| Command | What it does |
|---|---|
| `dev.py svgwriter bench` | Times building, writing, parsing, geometry, rendering and exporting. |
| `dev.py svgwriter formats` | Exports the feature drawing to every format, renders each export and round trip, and scores them (`build/formats`). |
| `dev.py svgwriter fetch-suite` | Downloads the W3C SVG 1.1 test suite. |
| `dev.py svgwriter conformance` | Scores round-trip fidelity and rendering against that suite. |

### Project upkeep

| Command | What it does |
|---|---|
| `dev.py version` | Shows, bumps or sets the version in `svgwriter/__init__.py`. |
| `dev.py deps` | Lists what the enabled tools need and prints a ready-to-paste dev extra. |

## Conventions

- Code lives in the `svgwriter` package; modules whose names start with `_` are private and imported only
  inside their own package. Public names are re-exported with an explicit `__all__`.
- NumPy-style docstrings with type hints, and runnable examples for public functions.
- A guide's Python blocks run in order as cells of one notebook, and the docs show under each block what
  the notebook would: printed text, the pictures `show()` draws, and the value of the last bare expression.
  A block that draws ends with what it shows (`doc`, `doc.show()`, `svg.show(a, b)`); a fragment that draws
  nothing worth showing adds `no-picture` after `python` on its opening fence. `tests/docs/test_snippets.py`
  checks both.
- Named constants live in `_constants.py` modules.
- Each module puts its public names first and its private `_helpers` after them. A helper that a
  public name needs while the module loads (a decorator, a default value, a base class, a table of
  handlers) stays above it; when many public names need one, move it to a private module instead.
  `dev.py svgwriter order check` lists modules out of order and `order write` reorders them.
- The live page of `explore()`, `show()` and `svgwriter preview` is plain files, not Python strings: edit
  `svgwriter/tools/_live/assets/page.html`, `page.css` and `page.js`. Python only fills the `{name}`
  places of `page.html` (title, state, controls). The notebook gallery and drawing styles are
  `tools/project/assets/gallery.css` and `tools/widgets/assets/drawing.css`. `asset()` in
  `svgwriter/tools/_assets.py` reads them; `pyproject.toml` ships `tools/**/assets/*`.
- Each change has tests next to the code it touches. `tests/` mirrors the package tree: the tests of
  `svgwriter/<sub>/<subsub>/_mod.py` live in `tests/<sub>/<subsub>/test_mod.py` (for example
  `tests/model/elements/text/`, `tests/formats/export/_office/`, `tests/_internal/_color/`), and a file
  that checks several modules sits in the folder where most of it belongs. Folders that test no single
  package are `tests/integration/` (features working together), `tests/demos/`, `tests/docs/`, and the
  `tests/test_*.py` files for the top-level modules. Shared helpers go in the nearest `conftest.py`.
- Element classes get a generated `__init__` that lists every attribute they take, between
  `# region generated` and `# endregion` markers. Change an attribute group's `__init__` (or
  `PresentationKeywords`), then run `svgwriter signatures write`; a class's own construction code goes
  after the `# endregion` line inside its `__init__`.
- One branch per change; pull requests describe the user-visible change and how it was checked.

## API policy

The rules every public name follows. They describe the precedent the code already has, so new names comply
on arrival.

### Naming

- **Words.** Full English words; abbreviations only where they are the established spelling (`bbox`, `rgb`,
  `id`, `svg`, `pptx`, `dpi`, `url`, `iri`). `snake_case` for functions, methods, properties and modules,
  `PascalCase` for classes, `UPPER_CASE` for constants. Common spellings stay short (`svg.mm`, `el.t`).
- **Property or method.** A property for a side-effect-free value with no arguments (`length`, `bbox`,
  `position`); a method for anything that takes arguments or may fail (`rasterize()`, `stroked()`). A
  property may do real work when it is cached and invalidated on change (`exact_bbox`).
- **Coordinates.** Properties and probes work in parent coordinates (`bbox`, `position`, `at`); the `local_`
  prefix means the element's own coordinates. Geometry attributes (`cx`, `width`) are always local.
- **Boxes.** Every box is named `[space_][kind_]bbox`. Space: none is the parent's coordinates, `local_` the
  element's own coordinates before its transform. Kind: none is the geometry, `visual_` what is painted
  (stroke, markers, filter effects), `exact_` the tight outline from the curves. All four (`bbox`,
  `local_bbox`, `visual_bbox`, `exact_bbox`) are properties, kept per element until anything changes;
  `svg.ops.exact_bbox(item)` is the function form. Text also keeps a box of its visible characters only (hidden ones left out), cached the same way.
- **Collections.** Plural module names for catalogs (`svg.paths`, `svg.gradients`, `svg.themes`); inside
  them, don't repeat the module name (`svg.graphs.draw`, not `draw_graph`).
- **Preset names** name the look, so adjectives are fine (`"dashed"`, `"rounded"`).

### Mutating or returning a new object

Most methods return a new element and leave the original untouched, like `numpy.round` or `str.strip`.
A closed, documented set mutates in place and returns `self` for chaining:

- transforms: `translate`, `rotate`, `scale`, `skew`, `flip_x`, `flip_y`, `apply`, `reset`;
- placement: `place`, `align`, the `anchor` and `position` setters;
- drawing order: `to_front`, `to_back`, `bring_forward`, `send_backward`, `swap`, `group.sort`;
- attribute and style setters: `set`, `update`, `add_class`, `as_role`, `effect`, `clip`, `unclip`;
- path drawing on `Path` and `PathBuilder`: `move_to`, `line_to`, `curve_to`, `quad_to`, `arc_to`, `close`;
- in-place operators (`+=`, `|=`, ...).

Adding a method to this set is a policy decision, not a naming choice.

Methods that return a new element are named as follows:

- **The plain verb**: `roughen`, `taper`, `round_corners`, `simplify`, `dash`, `stamp`, `union`, `clone`.
- **The past participle only where the plain verb is already an attribute name**: `stroked` (`stroke` is the
  paint attribute), `transformed` (`transform` is the attribute). A value type's method may mirror such an
  element or ops name when it means the same thing (`PathData.transformed`).
- **`with_<field>()`** is the copy-with-change spelling for immutable values.
- **Adjectives are not verb results.** Names such as `faded`, `frosted`, `embossed`, `computed`, `specified`
  and `registered` describe a state, so the verb rule does not apply to them.
- **`to_<type>()`** converts to another type (`to_path`, `to_image`, `to_matrix`).
- **`as_<type>(value)`** is a module-level coercion that returns the value unchanged when it already has the
  type (`as_color`, `as_transform`), like `np.asarray`. `el.as_role` is the one method with the prefix.
- **`from_<x>()`** classmethods are alternative constructors (`Rect.from_corners`, `Matrix.from_array`).

An element method and its `svg.ops` function share one name and meaning (`el.stroked()` and
`svg.ops.stroked(item)`); ops take the item first and return path data or arrays.

### Positions along a path

`*_at(t)` takes a 0 to 1 fraction and `*_at_length(d)` a distance in user units; every probe has both
forms. The point probe has an empty prefix: `at(t)` and `at_length(d)`, next to `tangent_at` and `normal_at`.

### Inputs and keywords

- Flexible inputs are typed with the aliases in `svg.types` (`PointLike`, `ColorLike`, `LengthLike`, ...);
  where the result type depends on the input form, `typing.overload` sets say so.
- Never `*args` for coordinates; `*args` is for repeated values such as dash intervals. Lengths accept
  numbers (user units) or unit values (`3 * svg.mm`); angles are in degrees.
- Options are keyword-only. Keyword names are SVG/CSS attribute names in snake_case (`stroke_width`), and
  dashed spellings are accepted where precedent exists. Choice strings are `Literal` types and accept `-`
  or `_`. A Python-keyword clash takes a trailing underscore (`class_`, `in_`).

### Extending

Every extension point is a `Registry` reached as `svg.registry.<kind>`, with the entry-point group
`svgwriter.<kind>`. Register with `@svg.registry.<kind>` or `svg.registry.<kind>(item, name=...)`; formats
register by subclassing `Format`, and components (`svg.registry.component`) with `@svg.component` on an
element class or a function (any element subclass still saves and reopens as itself, unlisted). There are no ad-hoc `register_x` functions. The plural catalogs
(`svg.filters`, `svg.effects`, `svg.themes`, ...) are for browsing, registries for extending. See
{doc}`development/architecture`.

### Aliases and renames

Aliases exist only for spellings users will genuinely expect (`svg.circle` for `svg.Circle`, `copy` for
`clone`), never to keep an old name alive.

Before 3.0 a breaking rename is allowed only when a name breaks this policy, it happens outright with no
alias, and it is listed in the release notes. From 3.0:

- The default is additive change: new functions, new keyword-only parameters with defaults, new preset kinds
  and entries, new formats.
- A rename keeps the old name for one minor release with a `DeprecationWarning` naming the new one, then
  removes it. Input-spelling aliases (`-` and `_`, unit spellings) are always allowed.
- A breaking change in a minor release needs a clear reason (a policy violation found late, a real UX
  problem, a bug in the API shape) and is listed in the release notes. Bigger reshapes wait for 4.0.
- Names starting with `_` are private and may change at any time.

## Conformance

svgwriter is measured against the W3C SVG 1.1 Second Edition test suite (526 files):

```console
$ python scripts/dev.py svgwriter fetch-suite
$ python scripts/dev.py svgwriter conformance --report build/conformance/report.md
```

**Round-trip fidelity: 388 / 389.** Each file is parsed, written back, and both versions are rendered
by skia; the pictures must match. The one difference is a namespace test where skia ignores XML
namespaces and svgwriter's output is the correct one. Files skia cannot read and out-of-scope files are excluded.

**Rendering: 360 / 381 (94 %)** against the reference PNGs. A test passes when at most 1 % of its
pixels differ. The suite's `$Revision$` label and `DRAFT` watermark are bookkeeping, often newer than
the reference PNG, so they are not compared; animated tests are drawn once their animations have
settled, the state the references show. Tests whose reference shows the state after a user action
are driven with `Document.snapshot(seconds, events=[...])` (clicks, pointer moves), link follows and zooms.

| Chapter | Passed | Total |
| --- | ---: | ---: |
| animate | 67 | 68 |
| color | 6 | 6 |
| conform | 2 | 2 |
| coords | 28 | 28 |
| filters | 39 | 40 |
| imp | 1 | 1 |
| interact | 3 | 4 |
| linking | 12 | 12 |
| masking | 15 | 16 |
| metadata | 1 | 1 |
| painting | 31 | 31 |
| paths | 19 | 19 |
| pservers | 31 | 32 |
| render | 3 | 3 |
| shapes | 22 | 22 |
| struct | 45 | 45 |
| styling | 9 | 11 |
| text | 25 | 39 |
| types | 1 | 1 |

ICC color profiles (`<color-profile>`, `icc-color(...)`, profiled images) go through LittleCMS;
`color-prof-01-f` passes.

Many of the remaining misses differ by 1-5 % in text: the suite sets its labels in its own SVG font,
which svgwriter draws with the nearest installed sans-serif face.

### Out of scope

These parts of SVG 1.1 are not supported, so their tests are skipped or expected to fail:

- **Scripting and the SVG DOM**: `<script>`, event attributes (`onclick`, ...) and the `svgdom` tests.
- **`foreignObject`** and the `extend` chapter.
- **SVG fonts** (`<font>`, `<glyph>`, `<font-face>` with an SVG source, `altGlyph`): text uses installed
  and registered OpenType fonts. Tests needing a web font missing from the suite archive are skipped too.
- **Wrong references**: a few tests whose reference PNG contradicts the test's own pass criteria are
  skipped with the reason in the report.
