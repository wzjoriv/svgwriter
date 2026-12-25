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

import vecscript as vs
from vecscript._internal import _component as registry
from vecscript._internal._component import COMPONENTS
from vecscript._internal._constants import COMPONENT_NS
from vecscript.formats.io import _component
from vecscript.model.theme.sheet import reshaped_classes

ROOT = Path(__file__).resolve().parents[3]


class Badge(vs.Group):
    """A labeled square: the test's own component."""

    def __init__(self, label: str, *, size: float = 10, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.add(vs.rect(0, 0, size, size))
        self.add(vs.Text(label, x=0, y=size + 8))


class NotedBadge(Badge):
    """A badge with a note that does not change the drawing."""

    def __init__(self, label: str, note: str = "", **kwargs: Any) -> None:
        super().__init__(label, **kwargs)
        self.note = note


class Meter(vs.Group):
    """A bar filled with a gradient it makes itself: the rebuilt copy brings a fresh definition."""

    def __init__(self, value: float) -> None:
        super().__init__()
        self.add(vs.rect(0, 0, 100 * value, 8, fill=vs.LinearGradient.horizontal("#38bdf8", "#0284c7")))


class Holder(vs.Group):
    """Takes values of every data type the parameters carry."""

    def __init__(self, values: Any, colour: vs.Color, length: vs.Length, points: np.ndarray,
                 pair: tuple[int, int], extra: vs.Element) -> None:
        super().__init__()
        self.values, self.colour, self.size, self.points, self.pair = values, colour, length, points, pair
        self.add(vs.Polyline(points.tolist(), fill=colour, stroke_width=length))
        self.add(extra)


class Callback(vs.Group):
    def __init__(self, action: Any) -> None:
        super().__init__()
        self.add(vs.rect(0, 0, 1, 1))


class Custom(vs.Group):
    """Saves through to_params/from_params instead of its constructor."""

    def __init__(self, count: int) -> None:
        super().__init__()
        self.count = count
        for index in range(count):
            self.add(vs.circle(index * 4, 0, 1))

    def to_params(self) -> dict[str, Any]:
        return {"n": self.count}

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> Custom:
        return cls(int(params["n"]))


def save(*items: vs.Element, **options: Any) -> str:
    doc = vs.Document(200, 200)
    for item in items:
        doc.add(item)
    return doc.to_string(**options)


def reopen(text: str, **options: Any) -> tuple[vs.Document, list[str]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        doc = vs.Document.from_string(text, **options)
    return doc, [str(w.message) for w in caught if w.category is vs.errors.ComponentWarning]


def component_attributes(text: str) -> list[dict[str, str]]:
    found = []
    for match in re.finditer(r"<\w+([^>]*vecscript:component=[^>]*)>", text):
        found.append(dict(re.findall(r'vecscript:(\w+)="([^"]*)"', match.group(1))))
    return found


def shapes() -> list[vs.Element]:
    paths = vs.paths
    return [paths.Star(50, 50, 40, 20, 6, rounded=0.1, fill="gold"), paths.Arc(10, 10, 5, 3, start=10, end=200),
            paths.RegularPolygon(0, 0, 10, 6, corner_radius=2), paths.Gear(0, 0, 10, teeth=8, fill="red"),
            paths.Arrow(0, 0, 40, 10, stroke="black"), paths.Heart(5, 5, 10),
            paths.Spiral(0, 0, turns=2.5, start_radius=1, end_radius=10),
            paths.Wave(0, 0, 100, amplitude=5, wavelength=20, kind="square"),
            paths.Cross(0, 0, 9, thickness=2)]


def layouts() -> list[vs.Element]:
    badge = vs.circle(0, 0, 3)
    column = vs.VStack(vs.rect(0, 0, 20, 10), vs.rect(0, 0, 10, 10), badge, gap=4, padding=2, fill="#eef")
    column.pin(badge, ("center", "top-right"), offset=(1, 0))
    wide = vs.rect(0, 0, 5, 5)
    grid = vs.Grid(wide, *[vs.rect(0, 0, 5, 5) for _ in range(4)], columns=3, gap=(2, 3), padding=1)
    grid.span(wide, columns=2)
    return [
        column,
        vs.HStack(vs.circle(0, 0, 4), vs.Spacer(2), vs.rect(0, 0, 5, 5), width=60, align="center"),
        grid,
        vs.Overlay(vs.rect(0, 0, 20, 20), vs.circle(0, 0, 3), align="top_right"),
        vs.TextBlock("a few words to wrap", width=40, max_lines=2, line_height=1.4),
        vs.Cascade(*[vs.rect(0, 0, 20, 30) for _ in range(3)], offset=(6, -4), rotate=(-12, 12), seed=5, reverse=True,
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
        star = vs.paths.Star(50, 50, 40, 20, 5)
        column = vs.VStack(vs.rect(0, 0, 10, 10), vs.rect(0, 0, 10, 10), gap=2)
        doc, _ = reopen(save(star, column))
        back_star, back_column = doc[0], doc[1]
        back_star.tips = 8
        back_column.gap = 10
        assert len(back_star.d) == 17
        assert back_column.bbox.height == pytest.approx(30)

    def test_edits_after_construction_are_saved(self) -> None:
        column = vs.VStack(vs.rect(0, 0, 10, 10), gap=2)
        column.add(vs.circle(0, 0, 3))
        column.gap = 7
        wheel = vs.paths.Gear(0, 0, 10)
        wheel.teeth = 5
        doc, _ = reopen(save(column, wheel))
        assert doc[0].gap == 7 and len(doc[0].slots) == 2
        assert doc[1].teeth == 5

    def test_nested_components(self) -> None:
        inner = vs.HStack(vs.paths.Star(0, 0, 5), vs.TextBlock("hi"), gap=3)
        outer = vs.VStack(inner, Badge("x"), gap=4)
        text = save(outer)
        doc, notes = reopen(text)
        assert not notes and type(doc[0]) is vs.VStack
        assert [type(child) for child in doc[0].slots] == [vs.HStack, Badge]
        assert [type(child) for child in doc[0].slots[0].slots] == [vs.paths.Star, vs.TextBlock]
        assert doc.to_string() == text

    def test_layouts_that_size_their_children(self) -> None:
        cards = vs.Grid(*[vs.VStack(vs.TextBlock(f"card {index} text", width=60), vs.paths.Star(0, 0, 8), gap=2)
                           for index in range(4)], columns=2)
        text = save(cards)
        doc, notes = reopen(text)
        assert not notes and type(doc[0]) is vs.Grid
        assert [type(card) for card in doc[0].slots] == [vs.VStack] * 4
        assert type(doc[0].slots[0].slots[0]) is vs.TextBlock
        assert doc.to_string() == text

    def test_inner_objects_go_plain_with_their_layout(self) -> None:
        cards = vs.Grid(*[vs.VStack(vs.TextBlock(f"card {index} text", width=60), vs.paths.Star(0, 0, 8))
                           for index in range(2)], columns=2)
        text = save(cards).replace("&quot;columns&quot;:2", "&quot;columns&quot;:1", 1)
        doc, notes = reopen(text)
        assert type(doc[0]) is vs.Group
        assert type(doc[0].children[0].children[1]) is vs.paths.Star
        assert doc.to_string(plain=True) == vs.Document.from_string(text, plain=True).to_string(plain=True)
        assert any("draws differently" in note for note in notes)

    def test_rebuilt_objects_keep_their_gradients(self) -> None:
        text = save(vs.VStack(Meter(0.5), Meter(0.7)))
        doc, notes = reopen(text)
        assert not notes and [type(child) for child in doc[0].slots] == [Meter, Meter]
        assert doc.to_string() == text
        shown = doc._repr_svg_()  # rewrites the file's ids, so every reference must name a definition in it
        targets = set(re.findall(r"url\(#([\w-]+)\)", shown))
        assert len(targets) == 1 and targets <= set(re.findall(r'id="([\w-]+)"', shown))

    def test_moved_and_restyled_objects_stay_components(self) -> None:
        text = save(vs.paths.Gear(0, 0, 10, fill="red"))
        edited = text.replace('fill="red"', 'fill="blue" transform="translate(5 5)"')
        doc, notes = reopen(edited)
        assert type(doc[0]) is vs.paths.Gear and not notes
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
        badge.add(vs.circle(0, 0, 2))
        text = save(badge)
        assert "vecscript:" not in text
        doc, _ = reopen(text)
        assert type(doc[0]) is vs.Group and len(doc[0].children) == 3

    def test_undecorated_classes_are_saved_but_not_listed(self) -> None:
        assert f"{__name__}.Badge" not in vs.components.list()
        assert COMPONENTS.lineage(Badge) == [f"{__name__}.Badge"]
        assert component_attributes(save(Badge("x")))[0]["component"] == f"{__name__}.Badge"

    def test_decorated_classes_are_listed(self) -> None:
        @vs.component("test-listed", category="tests")
        class Listed(Badge):
            pass

        try:
            assert "test-listed" in vs.components.list("tests") and vs.components.get("test-listed") is Listed
            text = save(Listed("x"))
            assert component_attributes(text)[0]["bases"] == f"{__name__}.Badge"
            assert type(reopen(text)[0][0]) is Listed
        finally:
            COMPONENTS.unregister("test-listed")

    def test_data_values(self) -> None:
        holder = Holder({"a": [1, 2.5, None, True], "$odd": "kept"}, vs.Color(0.1, 0.2, 0.3, 0.5),
                        vs.Length(2, "mm"), np.array([[0, 0], [10, 5]], dtype=np.float32), (1, 2),
                        vs.paths.Heart(0, 0, 4))
        text = save(holder)
        doc, notes = reopen(text)
        back = doc[0]
        assert type(back) is Holder and not notes
        assert back.values == {"a": [1, 2.5, None, True], "$odd": "kept"}
        assert back.colour == holder.colour and back.size == holder.size and back.pair == (1, 2)
        assert back.points.dtype == np.float32 and back.points.tolist() == [[0, 0], [10, 5]]
        assert type(back.children[1]) is vs.paths.Heart

    def test_values_without_data_form_save_plain_with_a_warning(self) -> None:
        with pytest.warns(vs.errors.ComponentWarning, match=r"Callback\(action=\.\.\.\).*functions"):
            text = save(Callback(print))
        assert "vecscript:" not in text

    def test_to_params_and_from_params(self) -> None:
        text = save(Custom(3))
        assert '{&quot;n&quot;:3}' in text
        doc, _ = reopen(text)
        assert type(doc[0]) is Custom and doc[0].count == 3

    def test_redefined_class_replaces_the_old_one(self) -> None:
        def define() -> type:
            class Again(vs.Group):
                pass

            return Again

        first, second = define(), define()
        assert registry.find_maker(registry.saved_name(second) or "") is second
        assert registry.saved_name(first) is None

    def test_short_name_taken_by_another_class(self) -> None:
        @vs.component("test-taken")
        class First(vs.Group):
            pass

        try:
            with pytest.raises(ValueError, match="already registered"):
                @vs.component("test-taken")
                class Second(vs.Group):
                    pass
        finally:
            COMPONENTS.unregister("test-taken")

    def test_clone_stays_a_component(self) -> None:
        badge = Badge("hi")
        text = save(badge.clone())
        assert reopen(text)[0][0].__class__ is Badge


class TestRegistration:
    def test_call_form(self) -> None:
        class Chip(vs.Group):
            def __init__(self, label: str) -> None:
                super().__init__()
                self.add(vs.Text(label))

        vs.registry.component(Chip, name="test-chip")
        try:
            text = save(Chip("a"))
            assert 'vecscript:component="test-chip"' in text
            assert type(reopen(text)[0][0]) is Chip
        finally:
            COMPONENTS.unregister("test-chip")

    def test_entry_point(self, monkeypatch: pytest.MonkeyPatch) -> None:
        state = COMPONENTS.state()
        text = save(Badge("plugin")).replace(f"{__name__}.Badge", "acme.Plugged")
        defined: list[type] = []

        def load() -> type:
            @vs.component("acme.Plugged")
            class Plugged(Badge):
                pass

            defined.append(Plugged)
            return Plugged

        point = metadata.EntryPoint("acme.Plugged", "acme:Plugged", "vecscript.component")
        monkeypatch.setattr(metadata.EntryPoint, "load", lambda self: load())
        monkeypatch.setattr(metadata, "entry_points", lambda group=None: [point] if group == "vecscript.component" else [])
        monkeypatch.setattr(COMPONENTS, "_plugins_loaded", False)
        try:
            doc, notes = reopen(text)
            assert defined and type(doc[0]) is defined[0] and not notes
        finally:
            COMPONENTS.restore(state)

    def test_native_writers(self) -> None:
        def write_card(element: vs.Element, context: Any) -> str:
            return "roundRect"

        @vs.component("test-card")
        class Card(vs.Group, native={"pptx": write_card}):
            pass

        @vs.component("test-wide")
        class Wide(Card):
            pass

        try:
            assert COMPONENTS.native_for(Wide(), "PPTX") is write_card
            assert COMPONENTS.native_for(vs.Group(), "pptx") is None
        finally:
            COMPONENTS.unregister("test-wide")
            COMPONENTS.unregister("test-card")

    def test_browsing(self) -> None:
        names = vs.registry.component.list()
        assert {"star", "gear", "vstack", "text_block", "cascade"} <= set(names)
        assert vs.registry.component.describe("gear").startswith("gear: vecscript.library.paths.Gear(cx, cy, radius")
        assert COMPONENTS.lineage(NotedBadge) == [f"{__name__}.NotedBadge", f"{__name__}.Badge"]


class TestFallback:
    def test_unknown_class_opens_plain_with_a_hint(self) -> None:
        text = save(Badge("hi")).replace(f"{__name__}.Badge", "mypkg.widgets.Badge")
        doc, notes = reopen(text)
        assert type(doc[0]) is vs.Group
        assert notes == ["Badge comes from the mypkg package, which isn't installed; opened as a plain Group. "
                         "Install the package that provides mypkg and open the file again to get Badge back."]
        assert "vecscript:" not in doc.to_string()

    def test_nearest_ancestor(self) -> None:
        text = save(NotedBadge("hi", note="kept in params"))
        assert f'vecscript:bases="{__name__}.Badge"' in text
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
        @vs.component("test-pill")
        class Pill(vs.VStack):
            pass

        text = save(Pill(vs.rect(0, 0, 4, 4), gap=1))
        COMPONENTS.unregister("test-pill")
        doc, notes = reopen(text)
        assert type(doc[0]) is vs.VStack and len(notes) == 1 and "opened as its base VStack" in notes[0]

    def test_edited_elsewhere(self) -> None:
        text = save(vs.paths.Gear(0, 0, 10))
        points = re.search(r'points="([^"]*)"', text).group(1)
        doc, notes = reopen(text.replace(points, "0,0 10,0 10,10"))
        assert type(doc[0]) is vs.Polygon
        assert notes == ["Gear was changed by another program after vecscript saved it; it opened as a plain "
                         "Polygon so nothing changes."]

    def test_child_edited_elsewhere(self) -> None:
        text = save(vs.VStack(vs.rect(0, 0, 10, 10), vs.rect(0, 0, 10, 10), gap=2))
        doc, notes = reopen(text.replace("translate(0 12)", "translate(3 12)"))
        assert type(doc[0]) is vs.Group and "changed by another program" in notes[0]

    def test_newer_format(self) -> None:
        text = save(vs.paths.Heart(0, 0, 10)).replace(COMPONENT_NS, COMPONENT_NS[:-1] + "9")
        doc, notes = reopen(text)
        assert type(doc[0]) is vs.Path and "newer vecscript" in notes[0]

    def test_older_format(self) -> None:
        text = save(vs.paths.Heart(0, 0, 10)).replace(COMPONENT_NS, COMPONENT_NS[:-1] + "1")
        doc, notes = reopen(text)
        assert type(doc[0]) is vs.Path and "older vecscript" in notes[0]

    def test_migration_hook(self, monkeypatch: pytest.MonkeyPatch) -> None:
        text = save(vs.paths.Heart(0, 0, 10)).replace(COMPONENT_NS, COMPONENT_NS[:-1] + "1")
        text = text.replace('vecscript:component="heart"', 'vecscript:component="old-heart"')
        seen: list[dict[str, str]] = []

        def upgrade(data: dict[str, str]) -> dict[str, str]:
            seen.append(data)
            return {**data, "component": "heart"}

        monkeypatch.setitem(_component.MIGRATIONS, 1, upgrade)
        doc, notes = reopen(text)
        assert type(doc[0]) is vs.paths.Heart and not notes and seen[0]["component"] == "old-heart"

    def test_class_that_draws_differently_now(self, monkeypatch: pytest.MonkeyPatch) -> None:
        text = save(vs.paths.Heart(0, 0, 10))
        monkeypatch.setattr(vs.paths.Heart, "_builder", staticmethod(lambda **params: vs.Path("M0 0 L1 1")))
        doc, notes = reopen(text)
        assert type(doc[0]) is vs.Path and "draws differently" in notes[0]

    @pytest.mark.slow
    def test_fresh_program_without_the_class(self, tmp_path: Path) -> None:
        module = tmp_path / "component_widgets_fixture.py"
        module.write_text(textwrap.dedent("""
            import vecscript as vs

            class Badge(vs.Group):
                def __init__(self, label):
                    super().__init__()
                    self.add(vs.Text(label))
        """), encoding="utf-8")
        script = textwrap.dedent(f"""
            import sys
            sys.path.insert(0, {str(tmp_path)!r})
            import vecscript as vs
            import component_widgets_fixture
            doc = vs.Document(20, 20)
            doc.add(component_widgets_fixture.Badge("hi"))
            doc.save({str(tmp_path / 'badge.svg')!r})
        """)
        subprocess.run([sys.executable, "-c", script], check=True, cwd=ROOT)
        check = textwrap.dedent(f"""
            import sys, warnings
            sys.path.insert(0, {str(tmp_path)!r})
            import vecscript as vs
            warnings.simplefilter("ignore")
            doc = vs.Document.open({str(tmp_path / 'badge.svg')!r})
            print(type(doc[0]).__name__, "component_widgets_fixture" in sys.modules)
            import component_widgets_fixture
            print(type(vs.Document.open({str(tmp_path / 'badge.svg')!r})[0]).__name__)
        """)
        result = subprocess.run([sys.executable, "-c", check], check=True, cwd=ROOT, capture_output=True, text=True)
        assert result.stdout.split() == ["Group", "False", "Badge"]


class TestPlain:
    def test_documents_without_components_do_not_change(self) -> None:
        doc = vs.Document(50, 50)
        doc.rect(0, 0, 10, 10, fill="red")
        doc.add(vs.paths.star(20, 20, 8))
        doc.add(vs.paths.gear(30, 30, 8))
        text = doc.to_string()
        assert "vecscript:" not in text and COMPONENT_NS not in text and doc.to_string(plain=True) == text

    def test_save_plain(self, tmp_path: Path) -> None:
        doc = vs.Document(50, 50)
        doc.add(vs.VStack(vs.paths.Star(5, 5, 4), Badge("x")))
        doc.save(tmp_path / "plain.svg", plain=True)
        text = (tmp_path / "plain.svg").read_text(encoding="utf-8")
        assert "vecscript:" not in text and COMPONENT_NS not in text
        assert doc.plain().to_string(plain=True) == text
        assert type(vs.Document.open(tmp_path / "plain.svg")[0]) is vs.Group

    def test_open_plain(self, tmp_path: Path) -> None:
        path = tmp_path / "component.svg"
        doc = vs.Document(50, 50)
        doc.add(vs.paths.Gear(10, 10, 8))
        doc.save(path)
        for back in (vs.Document.open(path, plain=True),
                     vs.Document.from_string(path.read_text(encoding="utf-8"), plain=True)):
            assert type(back[0]) is vs.Polygon and "vecscript" not in back.to_string()

    def test_element_plain(self) -> None:
        column = vs.VStack(vs.paths.Star(5, 5, 4), Badge("x"), gap=3)
        flat = column.plain()
        assert all(vs.Element.lookup(node.tag) is type(node) for node in flat.iter())
        assert type(flat) is vs.Group and [type(child) for child in flat] == [vs.Path, vs.Group]
        assert type(column) is vs.VStack
        assert flat.to_string(plain=True) == column.to_string(plain=True)


class TestSafety:
    def test_names_in_files_are_never_imported(self) -> None:
        text = save(Badge("x")).replace(f"{__name__}.Badge", "component_never_imported_module.Badge")
        text = text.replace("<g ", '<g vecscript:bases="os.system subprocess.Popen" ', 1)
        doc, notes = reopen(text)
        assert type(doc[0]) is vs.Group and "component_never_imported_module" not in sys.modules

    @pytest.mark.parametrize("params", [
        "not json", "[1, 2]", '{"cx": NaN}', '{"cx": Infinity}', "{" * 5000, '{"a": ' * 100 + "1" + "}" * 100,
        '{"cx": {"$child": [99]}}', '{"cx": {"$child": "x"}}', '{"cx": {"$unknown": 1}}',
        '{"cx": {"$array": [[1, 2]], "dtype": "object"}}', '{"cx": "a", "cy": 0, "radius": 1}',
        '{"cx": {"$element": "<g>"}}', '{"cx": {"$color": [1]}}', '{"radius": -1e308, "cx": 0, "cy": 0}',
        "{}", '{"cx": 0, "cy": 0, "radius": 5, "teeth": 3, "evil": "__import__(\'os\')"}',
    ])
    def test_garbage_parameters_open_plain(self, params: str) -> None:
        text = save(vs.paths.Gear(0, 0, 10))
        escaped = params.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
        text = re.sub(r'vecscript:params="[^"]*"', lambda _: f'vecscript:params="{escaped}"', text)
        doc, notes = reopen(text)
        assert type(doc[0]) in (vs.Polygon, vs.paths.Gear)
        assert type(doc[0]) is vs.Polygon and len(notes) == 1

    def test_element_markup_bomb(self) -> None:
        inner = '{"$element": "X"}'
        for _ in range(8):
            inner = json.dumps({"$element": f'<g xmlns="http://www.w3.org/2000/svg" xmlns:vecscript="{COMPONENT_NS}" '
                                f'vecscript:component="gear" vecscript:params={json.dumps(inner)}/>'})
        text = save(vs.paths.Gear(0, 0, 10))
        escaped = inner.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
        text = re.sub(r'vecscript:params="[^"]*"', lambda _: f'vecscript:params="{escaped}"', text)
        doc, _ = reopen(text)
        assert type(doc[0]) is vs.Polygon

    def test_fuzzed_attributes_never_raise(self) -> None:
        generator = random.Random(1234)
        alphabet = 'ab$.:{}[]",0123456789 <>&\\-xyz'
        base = save(vs.paths.Star(5, 5, 4), vs.VStack(vs.rect(0, 0, 3, 3), Badge("q")))
        targets = ["component", "bases", "params", "hash"]
        for _ in range(200):
            text = base
            for name in generator.sample(targets, generator.randint(1, 4)):
                value = "".join(generator.choice(alphabet) for _ in range(generator.randint(0, 40)))
                value = value.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
                text = re.sub(rf'vecscript:{name}="[^"]*"', lambda _, n=name, v=value: f'vecscript:{n}="{v}"', text,
                              count=1)
            doc, _ = reopen(text)
            for element in doc.root.iter():
                assert not any(str(key).startswith("vecscript:") for key in element.attributes)
            assert type(doc[0]) in (vs.Path, vs.paths.Star)
            assert type(doc[1]) in (vs.Group, vs.VStack)


def test_pptx_text_boxes_reopen_as_themselves() -> None:
    from vecscript.formats.export._office._pptx_paragraphs import BoxSettings, TextParagraph, TextRun
    from vecscript.formats.export._office._pptx_text import PptxText

    box = PptxText((TextParagraph((TextRun("Hello ", 16, bold=True, fill=vs.Color(1, 0, 0)), TextRun("world", 16)),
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
    callout = vs.Callout("hi")
    assert "vecscript:" not in str(callout)
    assert 'vecscript:component="callout"' in callout.to_string()
    assert "vecscript:" not in callout.to_string(reopen=False)


def test_a_box_saved_before_the_rename_opens_as_an_overlay() -> None:
    doc = vs.Document(100, 100)
    doc.add(vs.Overlay(vs.rect(0, 0, 10, 10), padding=2))
    text = doc.to_string().replace('component="overlay"', 'component="box"')
    assert isinstance(vs.Document.from_string(text).root[0], vs.Overlay)


def test_layout_parameters_saved_before_the_rename_still_open() -> None:
    doc = vs.Document(100, 100)
    doc.add(vs.VStack(vs.rect(0, 0, 10, 10), fill="red", corner_radius=2, sizing="geometry"))
    text = doc.to_string().replace("corner_radius&quot;", "radius&quot;").replace("sizing&quot;", "measure&quot;")
    assert "radius&quot;:2" in text and "corner_radius" not in text
    stack = vs.Document.from_string(text).root[0]
    assert isinstance(stack, vs.VStack) and stack.corner_radius == 2 and stack.sizing == "geometry"


def test_a_reopened_component_leaves_no_stale_clip_paths(tmp_path: Path) -> None:
    @vs.component("doc.clipped")
    def clipped(width: float = 10) -> vs.Group:
        return vs.Group(vs.Group(vs.rect(0, 0, width, width)).clip(vs.circle(5, 5, 5)))

    try:
        doc = vs.Document(50, 50)
        doc.add(clipped(20))
        doc.save(tmp_path / "first.svg")
        vs.Document.open(tmp_path / "first.svg").save(tmp_path / "second.svg")
        assert (tmp_path / "second.svg").read_text() == (tmp_path / "first.svg").read_text()
    finally:
        vs.registry.component.unregister("doc.clipped")


def test_a_cloned_function_component_points_at_its_own_children() -> None:
    @vs.component("doc.boxed")
    def boxed(content: vs.Element) -> vs.Group:
        return vs.Group(vs.rect(0, 0, 10, 10), content)

    try:
        made = boxed(vs.circle(5, 5, 2))
        copy = made.clone()
        doc = vs.Document(20, 20)
        doc.add(copy)
        assert '"$child"' in doc.to_string().replace("&quot;", '"')
    finally:
        vs.registry.component.unregister("doc.boxed")


def _definitions() -> dict[str, Any]:
    """One drawing per kind of definition, each made fresh."""
    arrow = vs.Marker(vs.Path("M0 0 L10 5 L0 10 z"), ref_x=10, ref_y=5, orient="auto", marker_width=4,
                       view_box=(0, 0, 10, 10))
    mask = vs.Mask(vs.Rect(0, 0, 60, 30, fill="white"), mask_units="userSpaceOnUse", x=0, width=60)
    return {
        "filter": vs.Group(vs.rect(10, 10, 40, 40, fill="#0284c7"), filter=vs.filters.blur(4)),
        "clip": vs.Group(vs.rect(0, 0, 60, 60, fill="#16a34a")).clip(vs.circle(30, 30, 25)),
        "mask": vs.rect(0, 0, 60, 60, fill="#e11d48", mask=mask),
        "gradient": vs.rect(0, 0, 60, 60, fill=vs.LinearGradient.horizontal("#38bdf8", "#7c3aed")),
        "marker": vs.Path("M5 5 L50 50", stroke="black", stroke_width=2, marker_end=arrow),
        "pattern": vs.rect(0, 0, 60, 60, fill=vs.patterns.stripes(color="#f59e0b")),
    }


def _reopened_like_plain(text: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # every component rebuilds and checks out
        rebuilt = vs.Document.from_string(text).rasterize()
    plain = vs.Document.from_string(text, plain=True).rasterize()
    assert rebuilt.shape == plain.shape
    assert (np.abs(rebuilt - plain).max(axis=-1) > 0.1).mean() < 1e-3


@pytest.mark.parametrize("kind", ["filter", "clip", "mask", "gradient", "marker", "pattern"])
def test_a_reopened_component_keeps_every_definition_it_draws(kind: str) -> None:
    @vs.component("doc.made")
    def made(size: float = 60) -> vs.Group:
        return vs.Group(_definitions()[kind], vs.rect(0, 0, size, 2))

    try:
        doc = vs.Document(70, 70)
        doc.add(vs.VStack(made(60)))
        text = doc.to_string()
        _reopened_like_plain(text)
    finally:
        vs.registry.component.unregister("doc.made")


@pytest.mark.parametrize("kind", ["filter", "clip", "mask", "gradient", "marker", "pattern"])
def test_a_rebuilt_layout_keeps_the_definitions_of_its_plain_children(kind: str) -> None:
    doc = vs.Document(70, 70)
    doc.add(vs.VStack(_definitions()[kind]))
    text = doc.to_string()
    assert isinstance(vs.Document.from_string(text).root[-1], vs.VStack)
    _reopened_like_plain(text)


def test_a_saved_paint_parameter_does_not_take_an_id_the_file_gives_another_definition() -> None:
    doc = vs.Document(70, 70)
    doc.add(vs.rect(0, 0, 70, 10, fill=vs.LinearGradient.vertical("#e11d48", "#16a34a")))
    doc.add(vs.VStack(vs.rect(0, 0, 40, 40, fill="white"), fill=vs.LinearGradient.horizontal("#38bdf8", "#7c3aed"),
                       padding=5))
    text = doc.to_string()
    saved = 'id=\\&quot;linearGradient2\\&quot;'
    assert saved in text
    _reopened_like_plain(text.replace(saved, saved.replace("2", "1")))  # saved where another drawing numbered it


@pytest.mark.parametrize("layout", [
    lambda: vs.VStack(vs.rect(0, 0, 9, 9), fill="card", padding=8),
    lambda: vs.HStack(vs.rect(0, 0, 9, 9), shadow="raised"),
    lambda: vs.Overlay(vs.rect(0, 0, 9, 9), fill="overlay"),
])
def test_a_layout_on_an_elevated_role_reopens_without_its_shadow_as_an_edit(layout) -> None:
    doc = vs.Document(100, 100)
    made = doc.add(layout())
    text = doc.to_string()
    assert "filter" in text and 'vecscript:component="' in text
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        (again,) = [node for node in vs.Document.from_string(text).root if node.tag == "g"]
    assert type(again) is type(made) and "parts" not in again.to_params()
    assert "filter" not in again.parts.box.style


@pytest.mark.parametrize("name", [
    pytest.param(name, marks=pytest.mark.xfail(strict=True, reason="a theme path effect redraws the bars, so their "
                                               "corners cannot be compared")) if reshaped_classes(vs.themes.get(name))
    else name for name in vs.themes.list()])
def test_a_redraw_with_other_corner_radii_opens_plain(name: str) -> None:
    doc = vs.Document(theme=vs.themes.get(name).replace(name=f"{name}-unregistered"))
    doc += vs.charts.Bar({"a": 3, "b": 5}, width=160, height=90)
    text = doc.to_string()
    square = vs.themes.get(name).replace(name=f"{name}-square", dimensions={"chart.bar.radius": 0})
    with square, pytest.warns(vs.errors.ComponentWarning, match="draws differently"):
        again = vs.Document.from_string(text)
    assert not any(isinstance(item, vs.charts.Bar) for item in again.root.iter())
    assert again.to_string(plain=True) == doc.to_string(plain=True)


@pytest.mark.parametrize("name", vs.themes.list())
def test_a_file_reopened_in_the_theme_that_made_it_keeps_its_components(name: str) -> None:
    roomy = vs.themes.get(name).replace(name=f"{name}-roomy", dimensions={"code.padding": 30})
    with roomy:
        doc = vs.Document()
        doc += vs.CodeBlock("x = 1")
        text = doc.to_string()
        again = vs.Document.from_string(text)
        assert again.theme is roomy and isinstance(again[-1], vs.CodeBlock)
        assert again.to_string() == text


def test_a_role_element_keeps_its_own_effect_when_its_layout_reopens() -> None:
    doc = vs.Document(240, 80)
    word = vs.text("Ember", x=10, y=60, font_size=48).as_role("title")
    word.effect("fire")
    doc.add(vs.VStack(word))
    text = doc.to_string()
    _reopened_like_plain(text)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        (again,) = [node for node in vs.Document.from_string(text).root if node.tag == "g"]
    assert isinstance(again, vs.VStack) and "filter" in again[0].style
