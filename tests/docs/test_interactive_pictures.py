from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pytest.importorskip("docutils")
pytest.importorskip("sphinx")
tool = _load(ROOT / "scripts" / "svgwriter_tools" / "_snippets.py", "_svgwriter_snippets_test")
ext = _load(ROOT / "docs" / "_ext" / "snippet_images.py", "_snippet_images_test")


def _draw(code: str) -> str:
    return tool.render_blocks([code], "test")[0].outputs[0].value


HOVER = "import svgwriter as svg\ndoc = svg.Document(100, 100)\nr = doc.rect(10, 10, 50, 50, fill='teal')\nr.interact.hover(fill='red')\ndoc"
STATIC = "import svgwriter as svg\ndoc = svg.Document(100, 100)\ndoc.rect(10, 10, 50, 50, fill='teal')\ndoc"


def test_detects_interactive_pictures() -> None:
    assert tool.is_interactive(_draw(HOVER))
    assert not tool.is_interactive(_draw(STATIC))
    assert tool.is_interactive('<circle id="a"/><animate begin="a.click" dur="1s"/>')
    assert tool.is_interactive('<a href="x"><rect/></a>')
    assert not tool.is_interactive('<animate begin="0s" dur="1s"/>')


def test_inline_markup_keeps_role_and_label() -> None:
    markup = tool.inline_markup(_draw(HOVER), 'a "b"')
    assert markup.startswith('<svg role="img" aria-label="a &quot;b&quot;"')


def test_figure_inlines_only_interactive(tmp_path: Path) -> None:
    (tmp_path / ext.FOLDER).mkdir()
    (tmp_path / ext.FOLDER / "a.svg").write_text(_draw(HOVER), encoding="utf-8")
    (tmp_path / ext.FOLDER / "b.svg").write_text(_draw(STATIC), encoding="utf-8")
    app = type("App", (), {"srcdir": str(tmp_path)})()
    figure = ext._figure(app, ["a.svg", "b.svg"])
    kinds = [type(child).__name__ for child in figure.children]
    assert kinds == ["raw", "image"]
    assert 'role="img"' in figure.children[0].astext()


def test_outputs_keep_their_order(tmp_path: Path) -> None:
    (tmp_path / ext.FOLDER).mkdir()
    (tmp_path / ext.FOLDER / "a.svg").write_text(_draw(STATIC), encoding="utf-8")
    app = type("App", (), {"srcdir": str(tmp_path)})()
    placed = ext._outputs(app, [("text", "before"), ("svg", "a.svg"), ("svg", "a.svg"), ("text", "after")])
    assert [type(node).__name__ for node in placed] == ["literal_block", "figure", "literal_block"]
    assert len(placed[1].children) == 2 and placed[2].astext() == "after"
    assert ext.OUTPUT_CLASS in placed[0]["classes"]
