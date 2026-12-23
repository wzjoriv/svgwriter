import importlib.util
import sys
from pathlib import Path

import pytest

import svgwriter as svg

pytest.importorskip("docutils")

ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("_registry_sources_test", ROOT / "docs" / "_ext" / "registry_sources.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_every_registry_has_a_row_naming_real_files_where_its_built_ins_are_written() -> None:
    rows = _load().rows()
    assert sorted(kind for _, kind, _, _ in rows) == svg.registry.list()
    for _, kind, count, files in rows:
        assert count == sum(shown for _, shown in files), kind
        for path, _ in files:
            assert (ROOT / path).is_file(), (kind, path)
            assert not path.startswith("svgwriter/_internal/_registry"), (kind, path)
