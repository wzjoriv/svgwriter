# Developer tools

Every developer command runs through one entry point, `python scripts/dev.py`, a devkit application
configured in the `[tool.devkit*]` tables of `pyproject.toml`. The project's own commands live in
`scripts/svgwriter_tools` and sit under `dev.py svgwriter`. Add `--help` to any command for its options.

```console
$ pip install -e ".[dev,test]"
$ python scripts/dev.py --help
```

## Checking a change

| Command | What it does |
|---|---|
| `dev.py check` | Lint (ruff), the tests, the docs build with warnings as errors and the project's own checks; non-zero when one fails. `--no-docs` skips the docs. |
| `dev.py test [tier] [-- pytest args]` | Runs a test tier, memory-capped and logged to `build/test-logs`. |
| `dev.py svgwriter signatures check` | Fails when a generated element `__init__` is out of date; `write` regenerates them. |
| `dev.py svgwriter typing sources` | Pyright (basic) on the `.py` files: no errors beyond `scripts/svgwriter_tools/pyright_baseline.json`. `--update` rewrites the baseline. |
| `dev.py svgwriter typing stubs` | Pyright on the generated `.pyi` files: no errors allowed. |
| `dev.py stub generate` | Writes the `.pyi` stubs (git-ignored; the release workflow builds the shipped ones). `stub check` fails on stale stubs; `stub docstrings` syncs docstrings into hand-written stubs. |

### Test tiers

| Tier | Runs |
|---|---|
| `quick` (default) | The whole suite on every core. |
| `fast` | Everything except tests marked `slow` (tutorial steps, notebook kernels, full builds). |
| `cov` | The whole suite with a coverage report. |

Pass more pytest arguments after `--`, for example `dev.py test fast -- tests/model -k transform`.
`--dry-run` prints the commands without running them.

## Generated content

| Command | What it does |
|---|---|
| `dev.py notebooks build` / `check` | Builds the tutorial notebooks from the `# %%` cell scripts in `tutorial/`, run so outputs are saved; `check` fails when a notebook's cells differ from its script. |
| `dev.py svgwriter demo-notebooks build` / `check` | The same for the demos: `demos/<name>/<name>.ipynb`. |
| `dev.py svgwriter demo-outputs` | The demos' committed outputs (SVG, PDF, PNG, PPTX). |
| `dev.py svgwriter demo-notebooks build` | The demos' Jupyter notebooks, one beside each `main.py`. |
| `dev.py svgwriter gallery` | Renders each tutorial step's picture and each demo's tile as a PNG (animations as GIF). |
| `dev.py svgwriter snippets` | Pictures of what the docs' code snippets draw. |
| `dev.py svgwriter inkscape-install` | Copies `plugins/inkscape` into Inkscape's user extensions folder (`%APPDATA%/inkscape/extensions/svgwriter` on Windows, `~/.config/inkscape/extensions/svgwriter` on Linux); `--dry-run` lists the files, `--target DIR` picks another folder. |
| `dev.py logo` | Renders the logo assets from the source function configured in `[tool.devkit.logo]`. |

## Documentation

| Command | What it does |
|---|---|
| `dev.py docs` | Builds these docs (Sphinx) into `docs/_build/html`. `--clean` rebuilds every page; `--open` shows the result. |

## Measuring

| Command | What it does |
|---|---|
| `dev.py svgwriter bench` | Times building, writing, parsing, geometry, rendering and exporting. |
| `dev.py svgwriter formats` | Exports the feature drawing to every format, renders each export and round trip, and scores them (`build/formats`). |
| `dev.py svgwriter fetch-suite` | Downloads the W3C SVG 1.1 test suite. |
| `dev.py svgwriter conformance` | Scores round-trip fidelity and rendering against that suite. |

## Project upkeep

| Command | What it does |
|---|---|
| `dev.py version` | Shows, bumps or sets the version in `svgwriter/__init__.py`. |
| `dev.py deps` | Lists what the enabled tools need and prints a ready-to-paste dev extra. |
