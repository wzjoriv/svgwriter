import warnings

import pytest

import svgwriter as svg
from svgwriter.errors import ExportLossWarning
from svgwriter.formats.export._diagram._mermaid import parse_flowchart


def _flow() -> svg.Document:
    doc = svg.Document(400, 200)
    team = doc.group(id="team")
    team.label = "Team"
    ask = team.rect(0, 10, 80, 40, id="ask", fill="#a5d8ff", rx=6)
    team.text("Ask", x=40, y=35, text_anchor="middle")
    check = team.polygon([(140, 0), (180, 30), (140, 60), (100, 30)], id="check")
    done = doc.circle(330, 30, 25, id="done", stroke="#c92a2a")
    doc.line(ask, check, marker_end="arrow", label="go")
    doc.line(check, done, marker_end="arrow", stroke_dasharray="4 2", label='say "ok"')
    doc.line(done, ask, marker_start="arrow")
    return doc


def _quiet(document: svg.Document, name: str) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        source = document.export(name)
    assert isinstance(source, str)
    return source


class TestGraph:
    def test_nodes_take_labels_shapes_and_colors(self):
        from svgwriter.formats.export._diagram._graph import graph_of

        graph = graph_of(_flow(), "dot")
        assert [(n.id, n.label, n.shape) for n in graph.nodes.values()] == [
            ("ask", "Ask", "rounded"), ("check", "check", "diamond"), ("done", "done", "circle")]
        assert graph.nodes["ask"].fill == "#a5d8ff"
        assert graph.nodes["done"].stroke == "#c92a2a"
        assert graph.direction == "LR"

    def test_edges_take_labels_heads_and_dashes(self):
        from svgwriter.formats.export._diagram._graph import graph_of

        edges = graph_of(_flow(), "dot").edges
        assert [(e.source, e.target, e.label, e.head, e.tail, e.dashed) for e in edges] == [
            ("ask", "check", "go", True, False, False),
            ("check", "done", 'say "ok"', True, False, True),
            ("done", "ask", "", False, True, False)]

    def test_a_group_of_nodes_is_a_cluster(self):
        from svgwriter.formats.export._diagram._graph import graph_of

        graph = graph_of(_flow(), "dot")
        assert graph.clusters == {"team": ("Team", None)}
        assert [n.group for n in graph.nodes.values()] == ["team", "team", None]

    def test_other_drawing_is_reported(self):
        doc = _flow()
        doc.rect(0, 150, 400, 10)
        with pytest.warns(ExportLossWarning, match="1 shape that is not part of the graph dropped"):
            doc.export("mermaid")

    def test_awkward_ids_become_safe_names(self):
        doc = svg.Document(200, 60)
        first = doc.rect(0, 0, 40, 40, id="my.box")
        doc.line(first, doc.rect(100, 0, 40, 40), marker_end="arrow")
        assert "my_box -> rect1" in _quiet(doc, "dot")


class TestDot:
    def test_writes_nodes_clusters_and_edges(self):
        source = _quiet(_flow(), "dot")
        assert source.startswith("digraph {\n  rankdir=LR;\n  subgraph team {\n    label=\"Team\";\n")
        assert 'ask [label="Ask", shape=box, style="rounded,filled", fillcolor="#a5d8ff"' in source
        assert "check [label=\"check\", shape=diamond" in source
        assert 'done [label="done", shape=circle, color="#c92a2a"' in source
        assert 'check -> done [label="say \\"ok\\"", style=dashed];' in source
        assert "done -> ask [dir=back];" in source

    def test_nodes_keep_their_places_in_points(self):
        source = _quiet(_flow(), "dot")
        assert 'pos="30,22.5!"' in source


class TestMermaid:
    def test_round_trips_through_the_flowchart_reader(self):
        chart = parse_flowchart(_quiet(_flow(), "mermaid"))
        assert chart.direction == "LR"
        assert [(n.id, n.label, n.shape) for n in chart.nodes.values()] == [
            ("ask", "Ask", "round"), ("check", "check", "diamond"), ("done", "done", "circle")]
        assert [(e.source, e.target, e.label, e.style, e.head) for e in chart.edges] == [
            ("ask", "check", "go", "solid", True), ("check", "done", 'say "ok"', "dotted", True),
            ("ask", "done", "", "solid", True)]
        assert chart.subgraphs == [("Team", ["ask", "check"])]

    def test_styles_carry_the_colors(self):
        source = _quiet(_flow(), "mermaid")
        assert "  style ask fill:#a5d8ff\n" in source
        assert "  style done stroke:#c92a2a\n" in source

    def test_reads_back_as_a_drawing(self):
        back = svg.Document.from_string(_quiet(_flow(), "mermaid").encode(), "mermaid")
        words = [t.text_content for t in back.root.iter() if t.tag == "text"]
        assert {"Ask", "check", "done", "go"} <= set(words)


class TestD2:
    def test_writes_containers_shapes_and_styles(self):
        source = _quiet(_flow(), "d2")
        assert source.startswith('direction: right\nteam: "Team" {\n  ask: "Ask" {\n    shape: rectangle\n')
        assert "    style.border-radius: 8\n" in source
        assert '  check: "check" {\n    shape: diamond\n' in source
        assert 'team.check -> done: "say \\"ok\\"" { style.stroke-dash: 4 }' in source

    def test_an_arrow_at_the_start_points_back(self):
        source = _quiet(_flow(), "d2")
        assert "done <- team.ask\n" in source
        assert "team.ask -> team.check: \"go\"\n" in source


@pytest.mark.tool("d2")
def test_d2_draws_what_it_wrote():
    back = svg.Document.from_string(_quiet(_flow(), "d2").encode(), "d2")
    words = [t.text_content for t in back.root.iter() if t.tag == "text"]
    assert {"Ask", "check", "done", "go", "Team"} <= set(words)


@pytest.mark.tool("mmdc")
def test_mermaid_draws_what_it_wrote():
    back = svg.Document.from_string(_quiet(_flow(), "mermaid").encode(), "mermaid")
    box = back.root.bbox
    assert box is not None and box.width > 0
