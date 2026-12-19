from __future__ import annotations

import builtins
import sys
import time

import pytest

import svgwriter as svg
from svgwriter.tools.widgets import Interactive, Recorder, Slider


def badge(radius=10, color="#0ea5e9", label="Hi"):
    return svg.circle(radius, radius, radius, fill=color)


class TestInteract:
    def test_panel_and_state(self) -> None:
        panel = Recorder()
        view = svg.explore(badge, radius=(2, 40), color=["#0ea5e9", "#f43f5e"], backend=panel, delay=0)
        assert list(panel.controls) == ["radius", "color", "label"] and panel.controls["radius"].max == 40
        assert panel.inputs == {"radius": 10, "color": "#0ea5e9", "label": "Hi"}
        assert panel.shown == 1 and len(panel.drawings) == 1 and panel.message is None
        panel.set("radius", 30)
        panel.set("color", 1)
        assert view.values == {"radius": 30, "color": "#f43f5e", "label": "Hi"}
        assert 'r="30"' in panel.drawings[-1] and "#f43f5e" in panel.drawings[-1]
        assert view.document.root[0].get("r") == 30
        assert view.code() == "badge(radius=30, color='#f43f5e', label='Hi')"
        assert repr(view) == "<Interactive badge(radius=30, color='#f43f5e', label='Hi')>"

    def test_inferred_controls_and_document_functions(self) -> None:
        @svg.widgets.controls(size=(4, 40))
        def tile(doc, size=8):
            doc.rect(0, 0, size, size)

        view = svg.explore(tile, backend=Recorder())
        assert view.values == {"size": 8} and view.document.root[0].tag == "rect"
        assert svg.explore(badge, backend=Recorder()).values == {"radius": 10, "color": "#0ea5e9", "label": "Hi"}

    def test_errors_keep_the_last_drawing(self) -> None:
        def fragile(n=1):
            if n > 5:
                raise RuntimeError("too many")
            return svg.text(str(n))

        panel = Recorder()
        view = svg.explore(fragile, n=(0, 10), backend=panel, delay=0)
        panel.set("n", 8)
        assert "too many" in panel.message and "too many" in view.error and len(panel.drawings) == 1
        assert view.document.root[0].children == ["1"]
        panel.set("n", 99)
        assert "outside" in panel.message and view.values["n"] == 8
        panel.set("n", 2)
        assert panel.message is None and view.error is None and len(panel.drawings) == 2

    def test_first_drawing_fails(self) -> None:
        view = svg.explore(lambda n=1: 1 / 0, backend=Recorder())
        with pytest.raises(RuntimeError, match="ZeroDivisionError"):
            _ = view.document
        with pytest.raises(RuntimeError, match="returned int"):
            Interactive(lambda: 3, {}, Recorder()).document  # noqa: B018

    def test_cache_and_update(self) -> None:
        calls = []

        def counted(n=1):
            calls.append(n)
            return svg.text(str(n))

        panel = Recorder()
        view = svg.explore(counted, n=(0, 9), backend=panel, delay=0)
        view.update(n=4).update(n=1).update(n=4)
        assert calls == [1, 4] and len(panel.drawings) == 4
        view.update(n=4)
        assert len(panel.drawings) == 4
        with pytest.raises(KeyError, match="no control"):
            view.update(m=1)
        with pytest.raises(ValueError):
            view.update(n=50)

    def test_debounce(self) -> None:
        calls = []

        def counted(n=1):
            calls.append(n)
            return svg.text(str(n))

        panel = Recorder()
        view = svg.explore(counted, n=(0, 9), backend=panel, delay=0.05)
        for value in range(2, 8):
            panel.set("n", value)
        deadline = time.monotonic() + 5
        while calls[-1] != 7 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert calls == [1, 7] and view.values == {"n": 7}

    def test_save(self, tmp_path) -> None:
        view = svg.explore(badge, backend=Recorder()).update(radius=12)
        target = view.save(tmp_path / "badge.svg")
        assert 'r="12"' in target.read_text(encoding="utf-8")
        view.save(tmp_path / "badge.png")
        assert (tmp_path / "badge.png").read_bytes()[:4] == b"\x89PNG"

    def test_show_again(self) -> None:
        panel = Recorder()
        view = svg.explore(badge, backend=panel)
        view._ipython_display_()
        view.show()
        assert panel.shown == 3

    def test_unknown_backend_value(self) -> None:
        with pytest.raises(TypeError, match="no parameter"):
            svg.explore(badge, size=(0, 1), backend=Recorder())
        with pytest.raises(RuntimeError, match="no panel"):
            Recorder().set("x", 1)


def test_missing_ipywidgets(monkeypatch) -> None:
    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name == "ipywidgets":
            raise ImportError("blocked")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "ipywidgets", raising=False)
    monkeypatch.setattr(builtins, "__import__", blocked)
    monkeypatch.setattr(svg._internal._platform, "in_notebook", lambda: True)
    with pytest.raises(ImportError, match=r"pysvgwriter\[widget\]"):
        svg.explore(badge)


def test_notebook_backend_widgets() -> None:
    pytest.importorskip("ipywidgets")
    from svgwriter.tools.widgets import _ipywidgets

    panel = _ipywidgets.NotebookBackend()
    controls = {
        "r": Slider(1, 10, units="mm").titled("r"), "n": svg.widgets.Slider(0, 5, integer=True).titled("n"),
        "band": svg.widgets.RangeSlider(0, 10).titled("band"), "on": svg.widgets.Toggle().titled("on"),
        "tick": svg.widgets.Toggle().titled("tick"), "pick": svg.widgets.Dropdown(list("abcde")).titled("pick"),
        "seg": svg.widgets.Segmented(list("ab")).titled("seg"), "many": svg.widgets.MultiSelect(["x", "y"]).titled("many"),
        "chip": svg.widgets.SwatchPicker(["red", "blue"]).titled("chip"), "count": svg.widgets.NumberInput(3).titled("count"),
        "text": svg.widgets.TextInput("hi").titled("text"), "color": svg.widgets.ColorPicker("#ff000080").titled("color"),
    }
    view = Interactive(lambda **kw: svg.circle(5, 5, 5), controls, panel, delay=0)
    stage, side = panel._box.children
    assert stage.children[0] is panel._image and side.layout.flex.endswith("340px")
    rows = side.children[0].children
    rows[0].children[1].children[0].value = 7.0
    assert rows[0].children[1].children[1].value == "7mm"
    rows[5].children[1].value = 4
    rows[7].children[1].value = (0, 1)
    rows[8].children[1].children[1].click()
    rows[3].children[1].value = True
    assert view.values["r"] == 7.0 and view.values["pick"] == "e" and view.values["many"] == ("x", "y")
    assert view.values["chip"] == "blue" and view.values["on"] is True
    assert "<svg" in panel._image.value and panel._error.value == ""
    panel.fail("bad <thing>")
    assert "bad &lt;thing&gt;" in panel._error.value
    panel.show()
    assert type(rows[6].children[1]).__name__ == "ToggleButtons"
    assert type(rows[5].children[1]).__name__ == "Dropdown"
    with pytest.raises(TypeError, match="no notebook input"):
        _ipywidgets._input(_ipywidgets._widgets(), svg.widgets.Control(), None, print)


@pytest.mark.parametrize(("count", "kind"), [(6, "ToggleButtons"), (7, "Dropdown")])
def test_segmented_layout_by_option_count(count: int, kind: str) -> None:
    pytest.importorskip("ipywidgets")
    from svgwriter.tools.widgets import _ipywidgets

    control = svg.widgets.Segmented([str(n) for n in range(count)])
    shown = _ipywidgets._input(_ipywidgets._widgets(), control, control.initial, print)[0]
    assert type(shown).__name__ == kind


class TestNotebookSelection:
    """The notebook panel shows exactly one chosen option, however it was chosen."""

    @pytest.fixture
    def nb(self):
        pytest.importorskip("ipywidgets")
        from svgwriter.tools.widgets import _ipywidgets

        return _ipywidgets

    @staticmethod
    def checks(box) -> list[int]:
        from svgwriter.tools.widgets._constants import SWATCH_BLANK, SWATCH_CHECK

        marks = [button.description for button in box.children]
        # An empty description would leave the old check showing in the browser.
        assert all(mark in (SWATCH_CHECK, SWATCH_BLANK) for mark in marks)
        return [position for position, mark in enumerate(marks) if mark == SWATCH_CHECK]

    @pytest.mark.parametrize("count", [1, 2, 50, 200])
    def test_one_check_after_clicks(self, nb, count: int) -> None:
        colors = [f"#{position:06x}" for position in range(count)]
        control = svg.widgets.SwatchPicker(colors)
        sent = []
        box, show = nb._input(nb._widgets(), control, control.initial, sent.append)
        assert self.checks(box) == [0]
        for position in (count - 1, count // 2, 0, count - 1):
            box.children[position].click()
            assert self.checks(box) == [position]
        show(colors[count // 2])
        assert self.checks(box) == [count // 2] and sent == [count - 1, count // 2, 0, count - 1]

    def test_check_colour_follows_chip_lightness(self, nb) -> None:
        control = svg.widgets.SwatchPicker(["yellow", "white", "navy", "black"])
        box, _ = nb._input(nb._widgets(), control, control.initial, print)
        assert [button.style.text_color for button in box.children] == ["#000000", "#000000", "#ffffff", "#ffffff"]

    def test_update_from_code_shows_on_every_input(self, nb) -> None:
        panel = nb.NotebookBackend()
        controls = {
            "chip": svg.widgets.SwatchPicker(["red", "lime", "blue"]).titled("chip"),
            "seg": svg.widgets.Segmented(list("abc")).titled("seg"),
            "pick": svg.widgets.Dropdown([str(n) for n in range(150)]).titled("pick"),
            "many": svg.widgets.MultiSelect([str(n) for n in range(120)]).titled("many"),
            "color": svg.widgets.ColorPicker().titled("color"),
            "on": svg.widgets.Toggle().titled("on"),
        }
        view = Interactive(lambda **kw: svg.circle(5, 5, 5), controls, panel, delay=0)
        rows = panel._box.children[1].children[0].children
        inputs = [row.children[1] for row in rows]
        inputs[0].children[1].click()
        drawn = panel._image.value
        view.update(chip="blue", seg="c", pick="149", many=["3", "100"], color="#ff000080", on=True)
        assert self.checks(inputs[0]) == [2]
        assert (inputs[1].value, inputs[2].value, inputs[3].value) == (2, 149, (3, 100))
        assert inputs[3].rows == 8 and inputs[4].value == "#ff0000" and inputs[5].value is True
        assert view.values["chip"] == "blue" and view.values["color"] == "#ff000080"
        assert panel._image.value == drawn  # the same circle; the setters did not report back with other values
        inputs[0].children[0].click()
        assert self.checks(inputs[0]) == [0] and view.values["chip"] == "red"

    def test_many_controls(self, nb) -> None:
        panel = nb.NotebookBackend()
        controls = {f"c{n}": svg.widgets.SwatchPicker(["red", "blue"]).titled(f"c{n}") for n in range(40)}
        Interactive(lambda **kw: svg.circle(5, 5, 5), controls, panel, delay=0)
        assert len(panel._box.children[1].children[0].children) == 40


def test_recorder_sees_updates() -> None:
    panel = Recorder()
    view = svg.explore(badge, color=["#0ea5e9", "#f43f5e"], backend=panel, delay=0)
    view.update(color="#f43f5e")
    assert panel.inputs["color"] == "#f43f5e"
