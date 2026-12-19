from __future__ import annotations

import svgwriter as svg


def test_layer_is_a_group_with_the_inkscape_attributes() -> None:
    layer = svg.Layer(svg.Rect(0, 0, 5, 5), label="Back", fill="red")
    assert isinstance(layer, svg.Group) and layer.tag == "g" and len(layer) == 1
    assert layer.attributes["inkscape:groupmode"] == "layer"
    assert layer.attributes["inkscape:label"] == "Back" and layer.fill.name == "red"
    assert layer.visible and not layer.locked and "style" not in layer.attributes


def test_properties_write_the_attributes_inkscape_reads() -> None:
    layer = svg.Layer(label="A", visible=False, locked=True)
    assert str(layer.attributes["style"]) == "display:none"
    assert layer.attributes["sodipodi:insensitive"] == "true"
    layer.visible, layer.locked, layer.label = True, False, "B"
    assert "style" not in layer.attributes and "sodipodi:insensitive" not in layer.attributes
    assert layer.label == "B"


def test_document_layer_returns_layers() -> None:
    doc = svg.Document(20, 20)
    with doc.layer("Back") as back:
        doc.rect(0, 0, 20, 20)
    assert isinstance(back, svg.Layer) and doc.layer("Back") is back
    assert all(isinstance(layer, svg.Layer) for layer in doc.layers.values())


def test_svg_round_trip_reads_layers() -> None:
    doc = svg.Document(20, 20)
    doc.layer("Back")
    doc.layer("Hidden").visible = False
    doc.layers["Back"].locked = True
    again = svg.Document.from_string(doc.to_string())
    assert {name: type(layer) for name, layer in again.layers.items()} == {"Back": svg.Layer, "Hidden": svg.Layer}
    assert (again.layers["Back"].locked, again.layers["Hidden"].visible) == (True, False)
    plain = svg.Document(5, 5)
    plain.group()
    assert type(svg.Document.from_string(plain.to_string()).root.children[0]) is svg.Group


def test_hidden_layer_is_not_rendered() -> None:
    doc = svg.Document(10, 10)
    with doc.layer("Ink"):
        doc.rect(0, 0, 10, 10, fill="black")
    assert doc.rasterize()[..., 3].max() > 0.9
    doc.layers["Ink"].visible = False
    assert doc.rasterize()[..., 3].max() == 0
