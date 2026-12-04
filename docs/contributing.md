# Contributing

Set up a development install from a clone of the repository:

```console
$ pip install -e ".[dev,test]"
```

All developer commands go through one entry point:

```console
$ python scripts/dev.py test                     # test tiers
$ python scripts/dev.py check                    # ruff, tests and the docs build
$ python scripts/dev.py docs                     # build these docs
$ python scripts/dev.py stub generate            # .pyi stubs (git-ignored; the release workflow builds the shipped ones)
$ python scripts/dev.py svgwriter conformance    # W3C SVG 1.1 suite (after: svgwriter fetch-suite)
$ python scripts/dev.py svgwriter bench          # timing of the hot paths
$ python scripts/dev.py svgwriter formats        # every export and round trip side by side, scored (build/formats)
$ python scripts/dev.py svgwriter signatures write  # regenerate the element constructors (CI runs: signatures check)
$ python scripts/dev.py notebooks build          # tutorial notebooks from their cell scripts
```

## Conventions

- Code lives in the `svgwriter` package; modules whose names start with `_` are private and imported only
  inside their own package. Public names are re-exported with an explicit `__all__`.
- NumPy-style docstrings with type hints, and runnable examples for public functions.
- Named constants live in `_constants.py` modules.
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
