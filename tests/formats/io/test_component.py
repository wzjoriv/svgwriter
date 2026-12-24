"""Components: element subclasses saved with their parameters and opened as the class again."""

from __future__ import annotations

import json
import random
import re
import subprocess
import sys
import textwrap
import warnings
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal import _component as registry
from svgwriter._internal._component import COMPONENTS
from svgwriter._internal._constants import COMPONENT_NS
from svgwriter.formats.io import _component
from svgwriter.model.theme.sheet import reshaped_classes

ROOT = Path(__file__).resolve().parents[3]


class Badge(svg.Group):
    """A labeled square: the test's own component."""

    def __init__(self, label: str, *, size: float = 10, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.add(svg.rect(0, 0, size, size))
        self.add(svg.Text(label, x=0, y=size + 8))


class NotedBadge(Badge):
    """A badge with a note that does not change the drawing."""

    def __init__(self, label: str, note: str = "", **kwargs: Any) -> None:
        super().__init__(label, **kwargs)
        self.note = note


class Meter(svg.Group):
    """A bar filled with a gradient it makes itself: the rebuilt copy brings a fresh definition."""

    def __init__(self, value: float) -> None:
        super().__init__()
        self.add(svg.rect(0, 0, 100 * value, 8, fill=svg.LinearGradient.horizontal("#38bdf8", "#0284c7")))


class Holder(svg.Group):
    """Takes values of every data type the parameters carry."""

    def __init__(self, values: Any, colour: svg.Color, length: svg.Length, points: np.ndarray,
                 pair: tuple[int, int], extra: svg.Element) -> None:
        super().__init__()
        self.values, self.colour, self.size, self.points, self.pair = values, colour, length, points, pair
        self.add(svg.Polyline(points.tolist(), fill=colour, stroke_width=length))
        self.add(extra)


class Callback(svg.Group):
    def __init__(self, action: Any) -> None:
        super().__init__()
        self.add(svg.rect(0, 0, 1, 1))


class Custom(svg.Group):
    """Saves through to_params/from_params instead of its constructor."""

    def __init__(self, count: int) -> None:
        super().__init__()
        self.count = count
        for index in range(count):
            self.add(svg.circle(index * 4, 0, 1))

    def to_params(self) -> dict[str, Any]:
        return {"n": self.count}

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> Custom:
        return cls(int(params["n"]))


def save(*items: svg.Element, **options: Any) -> str:
    doc = svg.Document(200, 200)
    for item in items:
        doc.add(item)
    return doc.to_string(**options)


def reopen(text: str, **options: Any) -> tuple[svg.Document, list[str]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        doc = svg.Document.from_string(text, **options)
    return doc, [str(w.message) for w in caught if w.category is svg.errors.ComponentWarning]


def component_attributes(text: str) -> list[dict[str, str]]:
    found = []
    for match in re.finditer(r"<\w+([^>]*svgwriter:component=[^>]*)>", text):
        found.append(dict(re.findall(r'svgwriter:(\w+)="([^"]*)"', match.group(1))))
    return found


def shapes() -> list[svg.Element]:
    paths = svg.paths
    return [paths.Star(50, 50, 40, 20, 6, rounded=0.1, fill="gold"), paths.Arc(10, 10, 5, 3, start=10, end=200),
            paths.RegularPolygon(0, 0, 10, 6, corner_radius=2), paths.Gear(0, 0, 10, teeth=8, fill="red"),
            paths.Arrow(0, 0, 40, 10, stroke="black"), paths.Heart(5, 5, 10),
            paths.Spiral(0, 0, turns=2.5, start_radius=1, end_radius=10),
            paths.Wave(0, 0, 100, amplitude=5, wavelength=20, kind="square"),
            paths.Cross(0, 0, 9, thickness=2)]


def layouts() -> list[svg.Element]:
    badge = svg.circle(0, 0, 3)
    column = svg.VStack(svg.rect(0, 0, 20, 10), svg.rect(0, 0, 10, 10), badge, gap=4, padding=2, fill="#eef")
    column.pin(badge, ("center", "top-right"), offset=(1, 0))
    wide = svg.rect(0, 0, 5, 5)
    grid = svg.Grid(wide, *[svg.rect(0, 0, 5, 5) for _ in range(4)], columns=3, gap=(2, 3), padding=1)
    grid.span(wide, columns=2)
    return [
        column,
        svg.HStack(svg.circle(0, 0, 4), svg.Spacer(2), svg.rect(0, 0, 5, 5), width=60, align="center"),
        grid,
        svg.Overlay(svg.rect(0, 0, 20, 20), svg.circle(0, 0, 3), align="top_right"),
        svg.TextBlock("a few words to wrap", width=40, max_lines=2, line_height=1.4),
        svg.Cascade(*[svg.rect(0, 0, 20, 30) for _ in range(3)], offset=(6, -4), rotate=(-12, 12), seed=5, reverse=True,
                    padding=3, fill="#eee"),
    ]


class TestRoundTrip:
    @pytest.mark.parametrize("index", range(9))
    def test_shape_classes(self, index: int) -> None:
        original = shapes()[index]
        text = save(original)
        doc, notes = reopen(text)
        back = doc[0]
        assert type(back) is type(original) and not notes
        assert back.to_params() == original.to_params()
        assert doc.to_string() == text

    @pytest.mark.parametrize("index", range(6))
    def test_layouts(self, index: int) -> None:
        original = layouts()[index]
        text = save(original)
        doc, notes = reopen(text)
        back = doc[0]
        assert type(back) is type(original) and not notes
        assert _rounded(doc.to_string()) == _rounded(text)
        if hasattr(back, "slots"):
            assert [type(child) for child in back.slots] == [type(child) for child in original.slots]

    def test_reopened_objects_stay_editable(self) -> None:
        star = svg.paths.Star(50, 50, 40, 20, 5)
        column = svg.VStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), gap=2)
        doc, _ = reopen(save(star, column))
        back_star, back_column = doc[0], doc[1]
        back_star.tips = 8
        back_column.gap = 10
        assert len(back_star.d) == 17
        assert back_column.bbox.height == pytest.approx(30)

    def test_edits_after_construction_are_saved(self) -> None:
        column = svg.VStack(svg.rect(0, 0, 10, 10), gap=2)
        column.add(svg.circle(0, 0, 3))
        column.gap = 7
        wheel = svg.paths.Gear(0, 0, 10)
        wheel.teeth = 5
        doc, _ = reopen(save(column, wheel))
        assert doc[0].gap == 7 and len(doc[0].slots) == 2
        assert doc[1].teeth == 5

    def test_nested_components(self) -> None:
        inner = svg.HStack(svg.paths.Star(0, 0, 5), svg.TextBlock("hi"), gap=3)
        outer = svg.VStack(inner, Badge("x"), gap=4)
        text = save(outer)
        doc, notes = reopen(text)
        assert not notes and type(doc[0]) is svg.VStack
        assert [type(child) for child in doc[0].slots] == [svg.HStack, Badge]
        assert [type(child) for child in doc[0].slots[0].slots] == [svg.paths.Star, svg.TextBlock]
        assert doc.to_string() == text

    def test_layouts_that_size_their_children(self) -> None:
        cards = svg.Grid(*[svg.VStack(svg.TextBlock(f"card {index} text", width=60), svg.paths.Star(0, 0, 8), gap=2)
                           for index in range(4)], columns=2)
        text = save(cards)
        doc, notes = reopen(text)
        assert not notes and type(doc[0]) is svg.Grid
        assert [type(card) for card in doc[0].slots] == [svg.VStack] * 4
        assert type(doc[0].slots[0].slots[0]) is svg.TextBlock
        assert doc.to_string() == text

    def test_inner_objects_go_plain_with_their_layout(self) -> None:
        cards = svg.Grid(*[svg.VStack(svg.TextBlock(f"card {index} text", width=60), svg.paths.Star(0, 0, 8))
                           for index in range(2)], columns=2)
        text = save(cards).replace("&quot;columns&quot;:2", "&quot;columns&quot;:1", 1)
        doc, notes = reopen(text)
        assert type(doc[0]) is svg.Group
        assert type(doc[0].children[0].children[1]) is svg.paths.Star
        assert doc.to_string(plain=True) == svg.Document.from_string(text, plain=True).to_string(plain=True)
        assert any("draws differently" in note for note in notes)

    def test_rebuilt_objects_keep_their_gradients(self) -> None:
        text = save(svg.VStack(Meter(0.5), Meter(0.7)))
        doc, notes = reopen(text)
        assert not notes and [type(child) for child in doc[0].slots] == [Meter, Meter]
        assert doc.to_string() == text
        shown = doc._repr_svg_()  # rewrites the file's ids, so every reference must name a definition in it
        targets = set(re.findall(r"url\(#([\w-]+)\)", shown))
        assert len(targets) == 1 and targets <= set(re.findall(r'id="([\w-]+)"', shown))

    def test_moved_and_restyled_objects_stay_components(self) -> None:
        text = save(svg.paths.Gear(0, 0, 10, fill="red"))
        edited = text.replace('fill="red"', 'fill="blue" transform="translate(5 5)"')
        doc, notes = reopen(edited)
        assert type(doc[0]) is svg.paths.Gear and not notes
        assert doc[0].get("fill") == "blue"


class TestUserClasses:
    def test_subclass_round_trips_with_its_arguments(self) -> None:
        badge = Badge("hi", size=4, fill="red")
        badge.translate(5, 5)
        text = save(badge)
        data = component_attributes(text)[0]
        assert data["component"] == f"{__name__}.Badge"
        assert json.loads(data["params"].replace("&quot;", '"')) == {"label": "hi", "size": 4, "fill": "red"}
        doc, notes = reopen(text)
        assert type(doc[0]) is Badge and not notes
        assert doc.to_string() == text

    def test_edited_children_save_plain(self) -> None:
        badge = Badge("hi")
        badge.add(svg.circle(0, 0, 2))
        text = save(badge)
        assert "svgwriter:" not in text
        doc, _ = reopen(text)
        assert type(doc[0]) is svg.Group and len(doc[0].children) == 3

    def test_undecorated_classes_are_saved_but_not_listed(self) -> None:
        assert f"{__name__}.Badge" not in svg.components.list()
        assert COMPONENTS.lineage(Badge) == [f"{__name__}.Badge"]
        assert component_attributes(save(Badge("x")))[0]["component"] == f"{__name__}.Badge"

    def test_decorated_classes_are_listed(self) -> None:
        @svg.component("test-listed", category="tests")
        class Listed(Badge):
            pass

        try:
            assert "test-listed" in svg.components.list("tests") and svg.components.get("test-listed") is Listed
            text = save(Listed("x"))
            assert component_attributes(text)[0]["bases"] == f"{__name__}.Badge"
            assert type(reopen(text)[0][0]) is Listed
        finally:
            COMPONENTS.unregister("test-listed")

    def test_data_values(self) -> None:
        holder = Holder({"a": [1, 2.5, None, True], "$odd": "kept"}, svg.Color(0.1, 0.2, 0.3, 0.5),
                        svg.Length(2, "mm"), np.array([[0, 0], [10, 5]], dtype=np.float32), (1, 2),
                        svg.paths.Heart(0, 0, 4))
        text = save(holder)
        doc, notes = reopen(text)
        back = doc[0]
        assert type(back) is Holder and not notes
        assert back.values == {"a": [1, 2.5, None, True], "$odd": "kept"}
        assert back.colour == holder.colour and back.size == holder.size and back.pair == (1, 2)
        assert back.points.dtype == np.float32 and back.points.tolist() == [[0, 0], [10, 5]]
        assert type(back.children[1]) is svg.paths.Heart

    def test_values_without_data_form_save_plain_with_a_warning(self) -> None:
        with pytest.warns(svg.errors.ComponentWarning, match=r"Callback\(action=\.\.\.\).*functions"):
            text = save(Callback(print))
        assert "svgwriter:" not in text

    def test_to_params_and_from_params(self) -> None:
        text = save(Custom(3))
        assert '{&quot;n&quot;:3}' in text
        doc, _ = reopen(text)
        assert type(doc[0]) is Custom and doc[0].count == 3

    def test_redefined_class_replaces_the_old_one(self) -> None:
        def define() -> type:
            class Again(svg.Group):
                pass

            return Again

        first, second = define(), define()
        assert registry.find_maker(registry.saved_name(second) or "") is second
        assert registry.saved_name(first) is None

    def test_short_name_taken_by_another_class(self) -> None:
        @svg.component("test-taken")
        class First(svg.Group):
            pass

        try:
            with pytest.raises(ValueError, match="already registered"):
                @svg.component("test-taken")
                class Second(svg.Group):
                    pass
        finally:
            COMPONENTS.unregister("test-taken")

    def test_clone_stays_a_component(self) -> None:
        badge = Badge("hi")
        text = save(badge.clone())
        assert reopen(text)[0][0].__class__ is Badge


class TestRegistration:
    def test_call_form(self) -> None:
        class Chip(svg.Group):
            def __init__(self, label: str) -> None:
                super().__init__()
                self.add(svg.Text(label))

        svg.registry.component(Chip, name="test-chip")
        try:
            text = save(Chip("a"))
            assert 'svgwriter:component="test-chip"' in text
            assert type(reopen(text)[0][0]) is Chip
        finally:
            COMPONENTS.unregister("test-chip")

    def test_entry_point(self, monkeypatch: pytest.MonkeyPatch) -> None:
        state = COMPONENTS.state()
        text = save(Badge("plugin")).replace(f"{__name__}.Badge", "acme.Plugged")
        defined: list[type] = []

        def load() -> type:
            @svg.component("acme.Plugged")
            class Plugged(Badge):
                pass

            defined.append(Plugged)
            return Plugged

        point = metadata.EntryPoint("acme.Plugged", "acme:Plugged", "svgwriter.component")
        monkeypatch.setattr(metadata.EntryPoint, "load", lambda self: load())
        monkeypatch.setattr(metadata, "entry_points", lambda group=None: [point] if group == "svgwriter.component" else [])
        monkeypatch.setattr(COMPONENTS, "_plugins_loaded", False)
        try:
            doc, notes = reopen(text)
            assert defined and type(doc[0]) is defined[0] and not notes
        finally:
            COMPONENTS.restore(state)

    def test_native_writers(self) -> None:
        def write_card(element: svg.Element, context: Any) -> str:
            return "roundRect"

        @svg.component("test-card")
        class Card(svg.Group, native={"pptx": write_card}):
            pass

        @svg.component("test-wide")
        class Wide(Card):
            pass

        try:
            assert COMPONENTS.native_for(Wide(), "PPTX") is write_card
            assert COMPONENTS.native_for(svg.Group(), "pptx") is None
        finally:
            COMPONENTS.unregister("test-wide")
            COMPONENTS.unregister("test-card")

    def test_browsing(self) -> None:
        names = svg.registry.component.list()
        assert {"star", "gear", "vstack", "text_block", "cascade"} <= set(names)
        assert svg.registry.component.describe("gear").startswith("gear: svgwriter.library.paths.Gear(cx, cy, radius")
        assert COMPONENTS.lineage(NotedBadge) == [f"{__name__}.NotedBadge", f"{__name__}.Badge"]


class TestFallback:
    def test_unknown_class_opens_plain_with_a_hint(self) -> None:
        text = save(Badge("hi")).replace(f"{__name__}.Badge", "mypkg.widgets.Badge")
        doc, notes = reopen(text)
        assert type(doc[0]) is svg.Group
        assert notes == ["Badge comes from the mypkg package, which isn't installed; opened as a plain Group. "
                         "Install the package that provides mypkg and open the file again to get Badge back."]
        assert "svgwriter:" not in doc.to_string()

    def test_nearest_ancestor(self) -> None:
        text = save(NotedBadge("hi", note="kept in params"))
        assert f'svgwriter:bases="{__name__}.Badge"' in text
        del registry._SAVED[f"{__name__}.NotedBadge"]
        registry._CLASSES.clear()
        try:
            doc, notes = reopen(text)
        finally:
            registry._SAVED[f"{__name__}.NotedBadge"] = NotedBadge
            registry._CLASSES.clear()
        assert type(doc[0]) is Badge
        assert notes == ["NotedBadge isn't loaded; opened as its base Badge. Import "
                         f"{__name__} before opening to get NotedBadge back."]

    def test_library_ancestor(self) -> None:
        @svg.component("test-pill")
        class Pill(svg.VStack):
            pass

        text = save(Pill(svg.rect(0, 0, 4, 4), gap=1))
        COMPONENTS.unregister("test-pill")
        doc, notes = reopen(text)
        assert type(doc[0]) is svg.VStack and len(notes) == 1 and "opened as its base VStack" in notes[0]

    def test_edited_elsewhere(self) -> None:
        text = save(svg.paths.Gear(0, 0, 10))
        points = re.search(r'points="([^"]*)"', text).group(1)
        doc, notes = reopen(text.replace(points, "0,0 10,0 10,10"))
        assert type(doc[0]) is svg.Polygon
        assert notes == ["Gear was changed by another program after svgwriter saved it; it opened as a plain "
                         "Polygon so nothing changes."]

    def test_child_edited_elsewhere(self) -> None:
        text = save(svg.VStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), gap=2))
        doc, notes = reopen(text.replace("translate(0 12)", "translate(3 12)"))
        assert type(doc[0]) is svg.Group and "changed by another program" in notes[0]

    def test_newer_format(self) -> None:
        text = save(svg.paths.Heart(0, 0, 10)).replace(COMPONENT_NS, COMPONENT_NS[:-1] + "9")
        doc, notes = reopen(text)
        assert type(doc[0]) is svg.Path and "newer svgwriter" in notes[0]

    def test_older_format(self) -> None:
        text = save(svg.paths.Heart(0, 0, 10)).replace(COMPONENT_NS, COMPONENT_NS[:-1] + "1")
        doc, notes = reopen(text)
        assert type(doc[0]) is svg.Path and "older svgwriter" in notes[0]

    def test_migration_hook(self, monkeypatch: pytest.MonkeyPatch) -> None:
        text = save(svg.paths.Heart(0, 0, 10)).replace(COMPONENT_NS, COMPONENT_NS[:-1] + "1")
        text = text.replace('svgwriter:component="heart"', 'svgwriter:component="old-heart"')
        seen: list[dict[str, str]] = []

        def upgrade(data: dict[str, str]) -> dict[str, str]:
            seen.append(data)
            return {**data, "component": "heart"}

        monkeypatch.setitem(_component.MIGRATIONS, 1, upgrade)
        doc, notes = reopen(text)
        assert type(doc[0]) is svg.paths.Heart and not notes and seen[0]["component"] == "old-heart"

    def test_class_that_draws_differently_now(self, monkeypatch: pytest.MonkeyPatch) -> None:
        text = save(svg.paths.Heart(0, 0, 10))
        monkeypatch.setattr(svg.paths.Heart, "_builder", staticmethod(lambda **params: svg.Path("M0 0 L1 1")))
        doc, notes = reopen(text)
        assert type(doc[0]) is svg.Path and "draws differently" in notes[0]

    @pytest.mark.slow
    def test_fresh_program_without_the_class(self, tmp_path: Path) -> None:
        module = tmp_path / "component_widgets_fixture.py"
        module.write_text(textwrap.dedent("""
            import svgwriter as svg

            class Badge(svg.Group):
                def __init__(self, label):
                    super().__init__()
                    self.add(svg.Text(label))
        """), encoding="utf-8")
        script = textwrap.dedent(f"""
            import sys
            sys.path.insert(0, {str(tmp_path)!r})
            import svgwriter as svg
            import component_widgets_fixture
            doc = svg.Document(20, 20)
            doc.add(component_widgets_fixture.Badge("hi"))
            doc.save({str(tmp_path / 'badge.svg')!r})
        """)
        subprocess.run([sys.executable, "-c", script], check=True, cwd=ROOT)
        check = textwrap.dedent(f"""
            import sys, warnings
            sys.path.insert(0, {str(tmp_path)!r})
            import svgwriter as svg
            warnings.simplefilter("ignore")
            doc = svg.Document.open({str(tmp_path / 'badge.svg')!r})
            print(type(doc[0]).__name__, "component_widgets_fixture" in sys.modules)
            import component_widgets_fixture
            print(type(svg.Document.open({str(tmp_path / 'badge.svg')!r})[0]).__name__)
        """)
        result = subprocess.run([sys.executable, "-c", check], check=True, cwd=ROOT, capture_output=True, text=True)
        assert result.stdout.split() == ["Group", "False", "Badge"]


class TestPlain:
    def test_documents_without_components_do_not_change(self) -> None:
        doc = svg.Document(50, 50)
        doc.rect(0, 0, 10, 10, fill="red")
        doc.add(svg.paths.star(20, 20, 8))
        doc.add(svg.paths.gear(30, 30, 8))
        text = doc.to_string()
        assert "svgwriter:" not in text and COMPONENT_NS not in text and doc.to_string(plain=True) == text

    def test_save_plain(self, tmp_path: Path) -> None:
        doc = svg.Document(50, 50)
        doc.add(svg.VStack(svg.paths.Star(5, 5, 4), Badge("x")))
        doc.save(tmp_path / "plain.svg", plain=True)
        text = (tmp_path / "plain.svg").read_text(encoding="utf-8")
        assert "svgwriter:" not in text and COMPONENT_NS not in text
        assert doc.plain().to_string(plain=True) == text
        assert type(svg.Document.open(tmp_path / "plain.svg")[0]) is svg.Group

    def test_open_plain(self, tmp_path: Path) -> None:
        path = tmp_path / "component.svg"
        doc = svg.Document(50, 50)
        doc.add(svg.paths.Gear(10, 10, 8))
        doc.save(path)
        for back in (svg.Document.open(path, plain=True),
                     svg.Document.from_string(path.read_text(encoding="utf-8"), plain=True)):
            assert type(back[0]) is svg.Polygon and "svgwriter" not in back.to_string()

    def test_element_plain(self) -> None:
        column = svg.VStack(svg.paths.Star(5, 5, 4), Badge("x"), gap=3)
        flat = column.plain()
        assert all(svg.Element.lookup(node.tag) is type(node) for node in flat.iter())
        assert type(flat) is svg.Group and [type(child) for child in flat] == [svg.Path, svg.Group]
        assert type(column) is svg.VStack
        assert flat.to_string(plain=True) == column.to_string(plain=True)


class TestSafety:
    def test_names_in_files_are_never_imported(self) -> None:
        text = save(Badge("x")).replace(f"{__name__}.Badge", "component_never_imported_module.Badge")
        text = text.replace("<g ", '<g svgwriter:bases="os.system subprocess.Popen" ', 1)
        doc, notes = reopen(text)
        assert type(doc[0]) is svg.Group and "component_never_imported_module" not in sys.modules

    @pytest.mark.parametrize("params", [
        "not json", "[1, 2]", '{"cx": NaN}', '{"cx": Infinity}', "{" * 5000, '{"a": ' * 100 + "1" + "}" * 100,
        '{"cx": {"$child": [99]}}', '{"cx": {"$child": "x"}}', '{"cx": {"$unknown": 1}}',
        '{"cx": {"$array": [[1, 2]], "dtype": "object"}}', '{"cx": "a", "cy": 0, "radius": 1}',
        '{"cx": {"$element": "<g>"}}', '{"cx": {"$color": [1]}}', '{"radius": -1e308, "cx": 0, "cy": 0}',
        "{}", '{"cx": 0, "cy": 0, "radius": 5, "teeth": 3, "evil": "__import__(\'os\')"}',
    ])
    def test_garbage_parameters_open_plain(self, params: str) -> None:
        text = save(svg.paths.Gear(0, 0, 10))
        escaped = params.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
        text = re.sub(r'svgwriter:params="[^"]*"', lambda _: f'svgwriter:params="{escaped}"', text)
        doc, notes = reopen(text)
        assert type(doc[0]) in (svg.Polygon, svg.paths.Gear)
        assert type(doc[0]) is svg.Polygon and len(notes) == 1

    def test_element_markup_bomb(self) -> None:
        inner = '{"$element": "X"}'
        for _ in range(8):
            inner = json.dumps({"$element": f'<g xmlns="http://www.w3.org/2000/svg" xmlns:svgwriter="{COMPONENT_NS}" '
                                f'svgwriter:component="gear" svgwriter:params={json.dumps(inner)}/>'})
        text = save(svg.paths.Gear(0, 0, 10))
        escaped = inner.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
        text = re.sub(r'svgwriter:params="[^"]*"', lambda _: f'svgwriter:params="{escaped}"', text)
        doc, _ = reopen(text)
        assert type(doc[0]) is svg.Polygon

    def test_fuzzed_attributes_never_raise(self) -> None:
        generator = random.Random(1234)
        alphabet = 'ab$.:{}[]",0123456789 <>&\\-xyz'
        base = save(svg.paths.Star(5, 5, 4), svg.VStack(svg.rect(0, 0, 3, 3), Badge("q")))
        targets = ["component", "bases", "params", "hash"]
        for _ in range(200):
            text = base
            for name in generator.sample(targets, generator.randint(1, 4)):
                value = "".join(generator.choice(alphabet) for _ in range(generator.randint(0, 40)))
                value = value.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
                text = re.sub(rf'svgwriter:{name}="[^"]*"', lambda _, n=name, v=value: f'svgwriter:{n}="{v}"', text,
                              count=1)
            doc, _ = reopen(text)
            for element in doc.root.iter():
                assert not any(str(key).startswith("svgwriter:") for key in element.attributes)
            assert type(doc[0]) in (svg.Path, svg.paths.Star)
            assert type(doc[1]) in (svg.Group, svg.VStack)


def test_pptx_text_boxes_reopen_as_themselves() -> None:
    from svgwriter.formats.export._office._pptx_paragraphs import BoxSettings, TextParagraph, TextRun
    from svgwriter.formats.export._office._pptx_text import PptxText

    box = PptxText((TextParagraph((TextRun("Hello ", 16, bold=True, fill=svg.Color(1, 0, 0)), TextRun("world", 16)),
                                  align="ctr"),), BoxSettings(anchor="ctr"), width=80, height=40)
    text = save(box)
    doc, notes = reopen(text)
    back = doc[0]
    assert type(back) is PptxText and not notes
    assert back.paragraphs == box.paragraphs and back.settings == box.settings
    assert doc.to_string() == text


def _rounded(text: str) -> str:
    """The markup with numbers to 2 decimals: reopening may move a turned child by the last saved digit."""
    return re.sub(r"-?\d+\.\d+", lambda found: f"{float(found.group()):.2f}", text)


def test_str_hides_the_reopen_data_that_saved_files_keep() -> None:
    callout = svg.Callout("hi")
    assert "svgwriter:" not in str(callout)
    assert 'svgwriter:component="callout"' in callout.to_string()
    assert "svgwriter:" not in callout.to_string(reopen=False)


def test_a_box_saved_before_the_rename_opens_as_an_overlay() -> None:
    doc = svg.Document(100, 100)
    doc.add(svg.Overlay(svg.rect(0, 0, 10, 10), padding=2))
    text = doc.to_string().replace('component="overlay"', 'component="box"')
    assert isinstance(svg.Document.from_string(text).root[0], svg.Overlay)


def test_layout_parameters_saved_before_the_rename_still_open() -> None:
    doc = svg.Document(100, 100)
    doc.add(svg.VStack(svg.rect(0, 0, 10, 10), fill="red", corner_radius=2, sizing="geometry"))
    text = doc.to_string().replace("corner_radius&quot;", "radius&quot;").replace("sizing&quot;", "measure&quot;")
    assert "radius&quot;:2" in text and "corner_radius" not in text
    stack = svg.Document.from_string(text).root[0]
    assert isinstance(stack, svg.VStack) and stack.corner_radius == 2 and stack.sizing == "geometry"


def test_a_reopened_component_leaves_no_stale_clip_paths(tmp_path: Path) -> None:
    @svg.component("doc.clipped")
    def clipped(width: float = 10) -> svg.Group:
        return svg.Group(svg.Group(svg.rect(0, 0, width, width)).clip(svg.circle(5, 5, 5)))

    try:
        doc = svg.Document(50, 50)
        doc.add(clipped(20))
        doc.save(tmp_path / "first.svg")
        svg.Document.open(tmp_path / "first.svg").save(tmp_path / "second.svg")
        assert (tmp_path / "second.svg").read_text() == (tmp_path / "first.svg").read_text()
    finally:
        svg.registry.component.unregister("doc.clipped")


def test_a_cloned_function_component_points_at_its_own_children() -> None:
    @svg.component("doc.boxed")
    def boxed(content: svg.Element) -> svg.Group:
        return svg.Group(svg.rect(0, 0, 10, 10), content)

    try:
        made = boxed(svg.circle(5, 5, 2))
        copy = made.clone()
        doc = svg.Document(20, 20)
        doc.add(copy)
        assert '"$child"' in doc.to_string().replace("&quot;", '"')
    finally:
        svg.registry.component.unregister("doc.boxed")


def _definitions() -> dict[str, Any]:
    """One drawing per kind of definition, each made fresh."""
    arrow = svg.Marker(svg.Path("M0 0 L10 5 L0 10 z"), ref_x=10, ref_y=5, orient="auto", marker_width=4,
                       view_box=(0, 0, 10, 10))
    mask = svg.Mask(svg.Rect(0, 0, 60, 30, fill="white"), mask_units="userSpaceOnUse", x=0, width=60)
    return {
        "filter": svg.Group(svg.rect(10, 10, 40, 40, fill="#0284c7"), filter=svg.filters.blur(4)),
        "clip": svg.Group(svg.rect(0, 0, 60, 60, fill="#16a34a")).clip(svg.circle(30, 30, 25)),
        "mask": svg.rect(0, 0, 60, 60, fill="#e11d48", mask=mask),
        "gradient": svg.rect(0, 0, 60, 60, fill=svg.LinearGradient.horizontal("#38bdf8", "#7c3aed")),
        "marker": svg.Path("M5 5 L50 50", stroke="black", stroke_width=2, marker_end=arrow),
        "pattern": svg.rect(0, 0, 60, 60, fill=svg.patterns.stripes(color="#f59e0b")),
    }


def _reopened_like_plain(text: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # every component rebuilds and checks out
        rebuilt = svg.Document.from_string(text).rasterize()
    plain = svg.Document.from_string(text, plain=True).rasterize()
    assert rebuilt.shape == plain.shape
    assert (np.abs(rebuilt - plain).max(axis=-1) > 0.1).mean() < 1e-3


@pytest.mark.parametrize("kind", ["filter", "clip", "mask", "gradient", "marker", "pattern"])
def test_a_reopened_component_keeps_every_definition_it_draws(kind: str) -> None:
    @svg.component("doc.made")
    def made(size: float = 60) -> svg.Group:
        return svg.Group(_definitions()[kind], svg.rect(0, 0, size, 2))

    try:
        doc = svg.Document(70, 70)
        doc.add(svg.VStack(made(60)))
        text = doc.to_string()
        _reopened_like_plain(text)
    finally:
        svg.registry.component.unregister("doc.made")


@pytest.mark.parametrize("kind", ["filter", "clip", "mask", "gradient", "marker", "pattern"])
def test_a_rebuilt_layout_keeps_the_definitions_of_its_plain_children(kind: str) -> None:
    doc = svg.Document(70, 70)
    doc.add(svg.VStack(_definitions()[kind]))
    text = doc.to_string()
    assert isinstance(svg.Document.from_string(text).root[-1], svg.VStack)
    _reopened_like_plain(text)


def test_a_saved_paint_parameter_does_not_take_an_id_the_file_gives_another_definition() -> None:
    doc = svg.Document(70, 70)
    doc.add(svg.rect(0, 0, 70, 10, fill=svg.LinearGradient.vertical("#e11d48", "#16a34a")))
    doc.add(svg.VStack(svg.rect(0, 0, 40, 40, fill="white"), fill=svg.LinearGradient.horizontal("#38bdf8", "#7c3aed"),
                       padding=5))
    text = doc.to_string()
    saved = 'id=\\&quot;linearGradient2\\&quot;'
    assert saved in text
    _reopened_like_plain(text.replace(saved, saved.replace("2", "1")))  # saved where another drawing numbered it


@pytest.mark.parametrize("layout", [
    lambda: svg.VStack(svg.rect(0, 0, 9, 9), fill="card", padding=8),
    lambda: svg.HStack(svg.rect(0, 0, 9, 9), shadow="raised"),
    lambda: svg.Overlay(svg.rect(0, 0, 9, 9), fill="overlay"),
])
def test_a_layout_on_an_elevated_role_reopens_without_its_shadow_as_an_edit(layout) -> None:
    doc = svg.Document(100, 100)
    made = doc.add(layout())
    text = doc.to_string()
    assert "filter" in text and 'svgwriter:component="' in text
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        (again,) = [node for node in svg.Document.from_string(text).root if node.tag == "g"]
    assert type(again) is type(made) and "parts" not in again.to_params()
    assert "filter" not in again.parts.box.style


@pytest.mark.parametrize("name", [
    pytest.param(name, marks=pytest.mark.xfail(strict=True, reason="a theme path effect redraws the bars, so their "
                                               "corners cannot be compared")) if reshaped_classes(svg.themes.get(name))
    else name for name in svg.themes.list()])
def test_a_redraw_with_other_corner_radii_opens_plain(name: str) -> None:
    doc = svg.Document(theme=svg.themes.get(name).replace(name=f"{name}-unregistered"))
    doc += svg.charts.Bar({"a": 3, "b": 5}, width=160, height=90)
    text = doc.to_string()
    square = svg.themes.get(name).replace(name=f"{name}-square", dimensions={"chart.bar.radius": 0})
    with square, pytest.warns(svg.errors.ComponentWarning, match="draws differently"):
        again = svg.Document.from_string(text)
    assert not any(isinstance(item, svg.charts.Bar) for item in again.root.iter())
    assert again.to_string(plain=True) == doc.to_string(plain=True)


@pytest.mark.parametrize("name", svg.themes.list())
def test_a_file_reopened_in_the_theme_that_made_it_keeps_its_components(name: str) -> None:
    roomy = svg.themes.get(name).replace(name=f"{name}-roomy", dimensions={"code.padding": 30})
    with roomy:
        doc = svg.Document()
        doc += svg.CodeBlock("x = 1")
        text = doc.to_string()
        again = svg.Document.from_string(text)
        assert again.theme is roomy and isinstance(again[-1], svg.CodeBlock)
        assert again.to_string() == text


def test_a_role_element_keeps_its_own_effect_when_its_layout_reopens() -> None:
    doc = svg.Document(240, 80)
    word = svg.text("Ember", x=10, y=60, font_size=48).as_role("title")
    word.effect("fire")
    doc.add(svg.VStack(word))
    text = doc.to_string()
    _reopened_like_plain(text)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        (again,) = [node for node in svg.Document.from_string(text).root if node.tag == "g"]
    assert isinstance(again, svg.VStack) and "filter" in again[0].style
