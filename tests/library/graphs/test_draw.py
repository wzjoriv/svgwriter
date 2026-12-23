import pytest

import svgwriter as svg

nx = pytest.importorskip("networkx")


def test_directed_graph_has_nodes_edges_arrows_and_labels():
    graph = nx.DiGraph([("a", "b"), ("b", "c"), ("c", "a"), ("a", "c")])
    graph.nodes["a"]["fill"] = "gold"
    picture = svg.graphs.draw(graph)
    edges, nodes = picture
    assert len([e for e in nodes if e.tag == "circle"]) == 3 and picture.root.get_element_by_id("node-a").get("fill") == "gold"
    assert len([e for e in edges if e.tag == "polygon"]) == 4 and len([e for e in edges if e.tag == "path"]) == 2
    assert [t.text_content for t in nodes if t.tag == "text"] == ["a", "b", "c"]


def test_layouts_positions_and_errors():
    graph = nx.path_graph(3)
    fixed = svg.graphs.draw(graph, layout={0: (0, 0), 1: (1, 0), 2: (2, 0)}, labels=False)
    xs = [c.get("cx") for c in fixed[1]]
    assert xs == sorted(xs) and len({c.get("cy") for c in fixed[1]}) == 1
    assert svg.graphs.draw(graph, layout="circular") is not None
    with pytest.raises(ValueError, match="layout"):
        svg.graphs.draw(graph, layout="nope")


def test_documents_accept_graphs_and_drawings_are_reproducible():
    doc = svg.Document()
    doc.add(nx.karate_club_graph())
    assert len(list(doc.root.iter("circle"))) == 34
    assert str(svg.graphs.draw(nx.karate_club_graph())) == str(svg.graphs.draw(nx.karate_club_graph()))


def test_edge_labels_show_weights_and_unknown_objects_are_refused():
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=2.5)
    picture = svg.graphs.draw(graph, edge_labels=True)
    assert [t.text_content for t in picture[0] if t.tag == "text"] == ["2.5"]
    with pytest.raises(TypeError, match="networkx, igraph, rustworkx graph, not dict"):
        svg.graphs.draw({"a": ["b"]})
    with pytest.raises(ValueError, match="no position for node"):
        svg.graphs.draw(graph, layout={"a": (0, 0)})


@pytest.mark.parametrize("family", svg.themes.list())
@pytest.mark.parametrize("side", ["light", "dark"])
def test_graphs_take_their_colors_and_label_font_from_the_theme_roles(family, side):
    theme = svg.themes.get(family).side(side)
    with theme:
        edges, nodes = svg.graphs.draw(nx.DiGraph([("a", "b")]), edge_labels=True)
    assert "role-graph-edge" in edges.classes and "role-graph-node" in nodes.classes
    assert [e.classes for e in edges if e.tag == "polygon"] == [["role-graph-arrow"]]
    label = next(t for t in nodes if t.tag == "text")
    circle = next(c for c in nodes if c.tag == "circle")
    assert label.classes == ["role-graph-label"]
    size = float(str(theme.style("graph.label")["font-size"]).removesuffix("px"))
    assert float(str(label.get("y"))) - float(str(circle.get("cy"))) == pytest.approx(0.35 * size)
    for role in ("graph.node", "graph.edge", "graph.arrow", "graph.label", "graph.edge.label"):
        assert role in theme.roles


def test_given_graph_colors_win_over_the_theme():
    graph = nx.DiGraph([("a", "b"), ("b", "c")])
    graph.edges["b", "c"]["stroke"] = "red"
    edges, nodes = svg.graphs.draw(graph, node_fill="gold", edge_stroke="navy", edge_width=3)
    assert [str(nodes.style["fill"]), str(edges.style["stroke"]), float(edges.style["stroke-width"])] == ["gold", "navy", 3]
    arrows = [e for e in edges if e.tag == "polygon"]
    assert [str(arrow.style["fill"]) for arrow in arrows] == ["navy", "red"]
    assert all(circle.get("fill") is None for circle in nodes if circle.tag == "circle")
