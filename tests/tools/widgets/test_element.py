from __future__ import annotations

import svgwriter as svg
from svgwriter.tools.widgets import ColorPicker, Recorder, Slider, TextInput
from svgwriter.tools.widgets._element import element_controls


class TestInferred:
    def test_attributes_give_controls(self) -> None:
        found = element_controls(svg.rect(0, 0, 40, 20, fill="red", stroke="#123456", opacity=0.5, stroke_width=2))
        assert isinstance(found["fill"], ColorPicker) and found["fill"].initial == "#ff0000"
        assert isinstance(found["stroke"], ColorPicker) and found["stroke_width"].initial == 2
        assert isinstance(found["opacity"], Slider) and (found["opacity"].min, found["opacity"].max) == (0, 1)
        x, width = found["x"], found["width"]
        assert isinstance(x, Slider) and isinstance(width, Slider)
        assert x.integer and x.max == 100 and width.max == 100

    def test_unpaintable_values_are_skipped(self) -> None:
        found = element_controls(svg.rect(0, 0, 4, 4, fill="none", stroke="url(#g)", id="box"))
        assert "fill" not in found and "stroke" not in found and "id" not in found

    def test_text_gets_a_text_box(self) -> None:
        found = element_controls(svg.text("Hello", x=4))
        assert isinstance(found["text"], TextInput) and found["text"].initial == "Hello"

    def test_component_parameters(self) -> None:
        @svg.component("test.square_badge")
        class Badge(svg.Group):
            size: float = 20
            label: str = "A"
            glow: bool = False

            def draw(self):
                return svg.rect(0, 0, self.size, self.size)

        badge = Badge(size=30)
        assert {name: c.initial for name, c in element_controls(badge).items()} == \
            {"size": 30, "label": "A", "glow": False}
        view = badge.explore(backend=Recorder(), size=(10, 100))
        view.update(size=64)
        assert badge.size == 64 and badge[0].get("width") == 64
        assert view.code() == "Badge(size=64, label='A', glow=False)"


class TestEdits:
    def test_edits_apply_to_the_element_in_its_document(self) -> None:
        doc = svg.Document(100, 100)
        box = doc.rect(0, 0, 10, 10, fill="red")
        panel = Recorder()
        view = box.explore(backend=panel)
        panel.set("width", 15)
        view.redraw()
        assert box.get("width") == 15 and box.parent is doc.root
        panel.set("fill", "#00ff00")
        view.redraw()
        assert box.get("fill") == svg.Color("#00ff00")
        view.update(width=10)
        view.update(width=15)
        view.update(width=10)
        assert box.get("width") == 10

    def test_text_edit(self) -> None:
        label = svg.text("Hi", x=0, y=10)
        label.explore(backend=Recorder()).update(text="Bye")
        assert label.text_content == "Bye"

    def test_explicit_controls_win_and_start_at_current_values(self) -> None:
        dot = svg.circle(5, 5, 4, stroke_width=3)
        view = dot.explore(backend=Recorder(), r=(1, 50), stroke_width=(0, 10))
        assert view.controls["r"].max == 50 and view.values["r"] == 4 and view.values["stroke_width"] == 3

    def test_top_level_controls_are_the_widgets_ones(self) -> None:
        assert svg.controls is svg.widgets.controls and svg.control is svg.widgets.control

    def test_explore_a_class_gives_every_required_number(self) -> None:
        view = svg.explore(svg.rect, backend=Recorder())
        assert view.values == {"x": 0, "y": 0, "width": 50, "height": 50}
        assert view.document.root[0].get("width") == 50


def test_property_controls_edit_through_the_property() -> None:
    class Square(svg.Rect):
        def __init__(self, x=0, y=0, size=10, **attributes):
            super().__init__(x, y, size, size, **attributes)

        @property
        def size(self):
            return self.width

        @size.setter
        def size(self, value):
            self.width = self.height = value

    tile = Square(0, 0, 40)
    panel = Recorder()
    view = tile.explore(backend=panel, size=(10, 200))
    assert view.values["size"] == 40
    view.update(size=75)
    assert tile.width == tile.height == 75
    assert view.values["width"] == view.values["height"] == 75 and panel.inputs["width"] == 75
    assert "width=75" in view.code()
    view.update(width=70)
    assert tile.width == 70 and tile.height == 75 and view.values["size"] == 70 and panel.inputs["size"] == 70


def _square_class():
    class Square(svg.Rect):
        def __init__(self, x=0, y=0, size=10, **attributes):
            super().__init__(x, y, size, size, **attributes)

        @property
        def size(self):
            return self.width

        @size.setter
        def size(self, value):
            self.width = self.height = value

    return Square


def test_other_inputs_follow_an_edit_in_the_notebook_panel() -> None:
    import pytest

    pytest.importorskip("ipywidgets")
    from svgwriter.tools.widgets._ipywidgets import NotebookBackend

    panel = NotebookBackend()
    tile = _square_class()(0, 0, 40)
    tile.explore(backend=panel, size=(10, 200))
    rows = {row.children[0].value: row.children[1] for row in panel._box.children[1].children[0].children}
    rows["size"].children[0].value = 75
    view_width = rows["width"].children[0]
    view_height = rows["height"].children[0]
    import time

    deadline = time.monotonic() + 5
    while (view_width.value, view_height.value) != (75, 75) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert (view_width.value, view_height.value) == (75, 75)


def test_other_inputs_follow_an_edit_in_the_browser_tab() -> None:
    import json
    import urllib.request

    from svgwriter.tools.show import LiveTab

    live = LiveTab(port=0, opener=lambda url: True, reconnect=0, at_exit=False)
    tile = _square_class()(0, 0, 40)
    tile.explore(backend=live.backend(), size=(10, 200))
    url = live.server.url
    request = urllib.request.Request(url + "values", json.dumps({"size": 75}).encode(),
                                     {"Content-Type": "application/json"})
    urllib.request.urlopen(request, timeout=5).read()
    (shown,) = json.loads(urllib.request.urlopen(url + "state", timeout=5).read())["views"]
    assert shown["readouts"]["width"] == "75" and 'value="75"' in shown["form"].split('data-name="width"')[1]
    live.close()
