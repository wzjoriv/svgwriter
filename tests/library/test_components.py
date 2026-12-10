"""Function components, ``@svg.component`` on classes, package names, browsing and ``svg.Component`` redraws."""

from __future__ import annotations

import warnings
from collections.abc import Iterator
from importlib import metadata
from typing import Any

import pytest

import svgwriter as svg
from svgwriter._internal._component import COMPONENTS, MADE_BY


@pytest.fixture(autouse=True)
def _clean_registry() -> Iterator[None]:
    state = COMPONENTS.state()
    yield
    COMPONENTS.restore(state)


def reopen(doc: svg.Document) -> tuple[svg.Document, list[str]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        opened = svg.Document.from_string(doc.to_string())
    return opened, [str(w.message) for w in caught if w.category is svg.errors.ComponentWarning]


def one(element: svg.Element) -> svg.Document:
    doc = svg.Document(100, 40)
    doc.add(element)
    return doc


class TestFunctionComponents:
    def test_round_trip(self) -> None:
        @svg.component("test.badge")
        def badge(text: str, color: str = "teal") -> svg.Group:
            return svg.group(svg.rect(0, 0, 40, 16, fill=color), svg.text(text, x=4, y=12))

        made = badge("New", color="red")
        assert isinstance(made, svg.Group) and made[0].fill.name == "red"
        doc = one(made)
        opened, notes = reopen(doc)
        assert not notes
        maker, args, kwargs = opened[0].__dict__[MADE_BY]
        assert maker is badge and {**dict(zip(("text",), args, strict=False)), **kwargs} == {"text": "New",
                                                                                            "color": "red"}
        assert opened.to_string() == doc.to_string()

    def test_bare_decorator_uses_module_path(self) -> None:
        @svg.component
        def ring(r: float = 5) -> svg.Circle:
            return svg.circle(0, 0, r)

        assert ring.name == f"{__name__}.{ring.__qualname__}"
        assert "test_bare_decorator_uses_module_path.&lt;locals&gt;.ring" in one(ring(3)).to_string()

    def test_edited_result_saves_plain(self) -> None:
        @svg.component("test.dot")
        def dot() -> svg.Group:
            return svg.group(svg.circle(0, 0, 2))

        made = dot()
        made.add(svg.rect(0, 0, 1, 1))
        assert "svgwriter:" not in one(made).to_string()

    def test_must_return_an_element(self) -> None:
        @svg.component("test.wrong")
        def wrong() -> Any:
            return 3

        with pytest.raises(TypeError, match="not an element"):
            wrong()

    def test_name_taken_by_another_owner(self) -> None:
        @svg.component("test.taken")
        def first() -> svg.Group:
            return svg.group()

        with pytest.raises(ValueError, match="already registered"):
            @svg.component("test.taken")
            def second() -> svg.Group:
                return svg.group()

    def test_plain_copy_drops_the_record(self) -> None:
        @svg.component("test.plain")
        def plain() -> svg.Group:
            return svg.group(svg.circle(0, 0, 1))

        assert MADE_BY not in plain().plain().__dict__


class TestClassDecorator:
    def test_renames_and_describes(self) -> None:
        @svg.component("test.chip", category="labels", example={"label": "a"})
        class Chip(svg.Group):
            def __init__(self, label: str) -> None:
                super().__init__()
                self.add(svg.text(label))

        assert f"{__name__}.Chip" not in COMPONENTS.list()
        assert COMPONENTS.get("test.chip") is Chip and COMPONENTS.category_of("test.chip") == "labels"
        opened, notes = reopen(one(Chip("b")))
        assert type(opened[0]) is Chip and not notes
        example = COMPONENTS.example("test.chip")
        assert isinstance(example, Chip) and example[0].children == ["a"]

    def test_opted_out_class_joins(self) -> None:
        @svg.component("test.off")
        class Off(svg.Group, component=False):
            pass

        assert COMPONENTS.get("test.off") is Off


class TestPackages:
    def entry_points(self, monkeypatch: pytest.MonkeyPatch, point: metadata.EntryPoint, load: Any) -> None:
        monkeypatch.setattr(metadata.EntryPoint, "load", lambda self: load())
        monkeypatch.setattr(metadata, "entry_points",
                            lambda group=None: [point] if group == "svgwriter.component" else [])
        monkeypatch.setattr(COMPONENTS, "_plugins_loaded", False)

    def test_function_from_an_entry_point(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def face(mood: str = "happy") -> svg.Group:
            return svg.group(svg.circle(0, 0, 10), svg.text(mood))

        self.entry_points(monkeypatch, metadata.EntryPoint("avatar.face", "avatar.parts:face", "svgwriter.component"),
                          lambda: face)
        assert "avatar.face" in svg.components.list()
        made = svg.components.get("avatar.face")("sad")
        opened, notes = reopen(one(made))
        assert not notes and opened[0].__dict__[MADE_BY][0] is COMPONENTS.get("avatar.face")

    def test_unprefixed_name_is_skipped(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.entry_points(monkeypatch, metadata.EntryPoint("face", "avatar.parts:face", "svgwriter.component"),
                          lambda: lambda: svg.group())
        with pytest.warns(RuntimeWarning, match="avatar.face"):
            names = COMPONENTS.list()
        assert "face" not in names

    def test_registered_names_need_the_prefix(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def load() -> object:
            @svg.component("face")
            def face() -> svg.Group:
                return svg.group()

            return face

        self.entry_points(monkeypatch, metadata.EntryPoint("avatar.face", "avatar.parts:face", "svgwriter.component"),
                          load)
        with pytest.warns(RuntimeWarning, match="avatar.<name>"):
            names = COMPONENTS.list()
        assert "face" not in names

    def test_missing_package_names_it(self) -> None:
        @svg.component("nosuchpackage.face")
        def face() -> svg.Group:
            return svg.group(svg.circle(0, 0, 1))

        text = one(face()).to_string()
        COMPONENTS.unregister("nosuchpackage.face")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            opened = svg.Document.from_string(text)
        notes = [str(w.message) for w in caught]
        assert type(opened[0]) is svg.Group
        assert notes == ["face comes from the nosuchpackage package, which isn't installed; opened as a plain Group. "
                         "Install the package that provides nosuchpackage and open the file again to get face back."]

    def test_script_class_says_to_run_it(self) -> None:
        from svgwriter.formats.io._component import _missing

        assert _missing("__main__.Badge", "a plain Group").startswith("Badge isn't defined; opened as a plain Group. "
                                                                     "Run the script")


class TestBrowsing:
    def test_list_get_categories(self) -> None:
        @svg.component("test.tag", category="labels")
        def tag() -> svg.Group:
            return svg.group(svg.rect(0, 0, 10, 4))

        names = svg.components.list()
        assert names == sorted(names) and {"star", "vstack", "test.tag"} <= set(names)
        assert svg.components.list("labels") == ["test.tag"]
        assert "star" in svg.components.list("shapes") and "vstack" in svg.components.list("layout")
        assert {"labels", "layout", "shapes"} <= set(svg.components.categories())
        assert svg.components.get("test.tag") is tag
        with pytest.raises(svg.errors.UnknownNameError):
            svg.components.get("test.nope")

    def test_swatches_draw_examples(self) -> None:
        @svg.component("test.swatch", category="labels", example=lambda: swatch(3))
        def swatch(r: float) -> svg.Circle:
            return svg.circle(0, 0, r, fill="red")

        sheet = svg.components.swatches()
        text = sheet.to_string()
        assert sheet.width > 0 and "labels (1)" in text and "shapes (" in text and "test.swatch" in text
        assert isinstance(COMPONENTS.example("star"), svg.paths.Star)
        assert isinstance(COMPONENTS.example("vstack"), svg.VStack)


class Gauge(svg.Component):
    value: float = 50
    width: float = 80

    def draw(self) -> list[svg.Element]:
        return [svg.rect(0, 0, self.width, 8, fill="#ddd"), svg.rect(0, 0, self.width * self.value / 100, 8)]


class Label(svg.Component):
    text: str

    def draw(self) -> svg.Text:
        return svg.text(self.text)


class TestRedraw:
    def test_set_redraws_and_saves(self) -> None:
        gauge = Gauge(30, fill="teal")
        gauge.value = 70
        assert gauge[1].width == 56 and len(gauge) == 2 and gauge.fill.name == "teal"
        opened, notes = reopen(one(gauge))
        assert not notes and type(opened[0]) is Gauge and opened[0].to_params() == {"value": 70, "width": 80}
        assert opened[0][1].width == 56

    def test_parameters_and_signature(self) -> None:
        import inspect

        assert Gauge.parameters == ("value", "width")
        assert list(inspect.signature(Gauge).parameters) == ["value", "width", "kwargs"]
        assert Label("hi")[0].children == ["hi"] and Label(text="yo").text == "yo"
        with pytest.raises(TypeError, match="needs 'text'"):
            Label()  # pyright: ignore[reportCallIssue]
        with pytest.raises(TypeError, match="twice"):
            Gauge(1, value=2)

    def test_subclass_adds_parameters(self) -> None:
        class Wide(Gauge):
            label: str = "x"

        assert Wide.parameters == ("value", "width", "label") and Wide(label="y").to_params()["label"] == "y"

    def test_default_after_required_is_an_error(self) -> None:
        with pytest.raises(TypeError, match="without a default"):
            class Bad(svg.Component):
                a: int = 1
                b: int  # pyright: ignore[reportGeneralTypeIssues]


class NotebookBadge(svg.Group):
    def __init__(self, label: str, *, size: float = 24, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.add(svg.rect(0, 0, size, size, rx=4).as_role("box"))
        self.add(svg.rect(4, 4, 8, 8, fill=svg.gradients.sunset(), filter=svg.filters.blur()))
        self.add(svg.text(label, x=size / 2, y=size * 0.65, text_anchor="middle", style="font-weight: bold"))


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_component_shown_in_a_notebook_reopens_as_itself(theme: str) -> None:
    badge = NotebookBadge("A")
    doc = svg.Document(60, 40, theme=theme)
    doc.add(badge).translate(4, 4)
    for shown in (doc._repr_svg_(), badge._repr_svg_()):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            again = svg.Document.from_string(shown)[-1]
        assert type(again) is NotebookBadge
