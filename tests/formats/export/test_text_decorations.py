from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter import formats


@pytest.mark.parametrize("fmt", ["pptx", "docx"])
@pytest.mark.parametrize("line", ["underline", "line-through"])
def test_text_decorations_round_trip(fmt: str, line: str) -> None:
    pytest.importorskip("pptx" if fmt == "pptx" else "docx")
    doc = svg.Document(120, 40)
    text = doc.text("Plain ", x=10, y=25, font_size=14)
    text.span("marked", text_decoration=line)
    data = doc.export(fmt)
    assert isinstance(data, bytes)
    back = formats.reader(fmt).read(data)
    assert isinstance(back, svg.Document)
    marked = [e for e in back.root.iter() if e.get("text-decoration") is not None]
    assert [e.text_content for e in marked] == ["marked"]
    assert marked[0].get("text-decoration") == line


def test_decorations_of_a_link_text_reach_its_runs() -> None:
    from svgwriter._internal._flat._text_runs import text_runs

    doc = svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg" width="80" height="30">'
                                   '<a href="https://example.com"><text x="5" y="20" text-decoration="underline">'
                                   'go</text></a></svg>')
    (run,) = text_runs(doc)
    assert run.decorations == frozenset({"underline"})
