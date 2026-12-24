"""Function components, ``@svg.component`` on element classes (typed parameters, redraws), packages and browsing."""

from __future__ import annotations

import re
import warnings
from collections.abc import Iterator
from importlib import metadata
from typing import Any

import pytest

import svgwriter as svg
from svgwriter._internal._component import COMPONENTS, MADE_BY, maker_of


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
        with pytest.warns(svg.errors.ComponentWarning, match="dot was edited after it was drawn"):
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

        with pytest.raises(ValueError, match="already registered.*pass replace=True"):
            @svg.component("test.taken")
            def second() -> svg.Group:
                return svg.group()

    @pytest.mark.parametrize("kind", ["function", "class"])
    def test_replace_takes_a_name_from_another_owner(self, kind: str) -> None:
        @svg.component("test.taken")
        def first() -> svg.Group:
            return svg.group()

        if kind == "function":
            @svg.component("test.taken", replace=True)
            def second() -> svg.Group:
                return svg.group(svg.circle(0, 0, 1))

            assert svg.registry.component.get("test.taken") is second
            assert second()[0].tag == "circle"
        else:
            @svg.component("test.taken", replace=True)
            class Second(svg.Group):
                pass

            assert svg.registry.component.get("test.taken") is Second

    def test_plain_copy_drops_the_record(self) -> None:
        @svg.component("test.plain")
        def plain() -> svg.Group:
            return svg.group(svg.circle(0, 0, 1))

        assert MADE_BY not in plain().plain().__dict__


class TestClassDecorator:
    def test_renames_and_describes(self) -> None:
        @svg.component("test.chip", category="labels", preview={"label": "a"})
        class Chip(svg.Group):
            def __init__(self, label: str) -> None:
                super().__init__()
                self.add(svg.text(label))

        assert f"{__name__}.Chip" not in COMPONENTS.list()
        assert COMPONENTS.get("test.chip") is Chip and COMPONENTS.category_of("test.chip") == "labels"
        opened, notes = reopen(one(Chip("b")))
        assert type(opened[0]) is Chip and not notes
        preview = COMPONENTS.preview("test.chip")
        assert isinstance(preview, Chip) and preview[0].children == ["a"]

    def test_bare_decorator_on_a_class_lists_it_by_module_path(self) -> None:
        @svg.component
        class Tile(svg.Group):
            pass

        assert COMPONENTS.get(f"{Tile.__module__}.{Tile.__qualname__}") is Tile

    def test_only_element_classes(self) -> None:
        with pytest.raises(TypeError, match="element class"):
            svg.component(int)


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
        labels = set(svg.components.list("labels"))

        @svg.component("test.tag", category="labels")
        def tag() -> svg.Group:
            return svg.group(svg.rect(0, 0, 10, 4))

        names = svg.components.list()
        assert names == sorted(names) and {"star", "vstack", "test.tag"} <= set(names)
        assert set(svg.components.list("labels")) - labels == {"test.tag"}
        assert "star" in svg.components.list("shapes") and "vstack" in svg.components.list("layout")
        assert {"labels", "layout", "shapes"} <= set(svg.components.categories())
        assert svg.components.get("test.tag") is tag
        with pytest.raises(svg.errors.UnknownNameError):
            svg.components.get("test.nope")

    def test_swatches_draw_previews(self) -> None:
        labels = len(svg.components.list("labels"))

        @svg.component("test.swatch", category="labels", preview=lambda: swatch(3))
        def swatch(r: float) -> svg.Circle:
            return svg.circle(0, 0, r, fill="red")

        sheet = svg.components.swatches()
        text = sheet.to_string()
        assert sheet.width > 0 and f"labels ({labels + 1})" in text and "shapes (" in text and "test.swatch" in text
        assert isinstance(COMPONENTS.preview("star"), svg.paths.Star)
        assert isinstance(COMPONENTS.preview("vstack"), svg.VStack)

    def test_swatches_filter_like_list(self) -> None:
        text = svg.components.swatches("mockups", tag="device").to_string()
        assert "mockups (3)" in text and "shapes (" not in text
        assert "layout (" in svg.components.swatches("layout").to_string()
        with pytest.raises(ValueError, match=r"no component has category 'mockup'; did you mean 'mockups'\?"):
            svg.components.swatches("mockup")
        with pytest.raises(ValueError, match="no component has category 'mockups' and tag 'nothing'"):
            svg.components.swatches("mockups", tag="nothing")


@svg.component("test.gauge")
class Gauge(svg.Group):
    value: float = 50
    width: float = 80

    def draw(self) -> list[svg.Element]:
        return [svg.rect(0, 0, self.width, 8, fill="#ddd"), svg.rect(0, 0, self.width * self.value / 100, 8)]


@svg.component("test.label")
class Label(svg.Group):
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
            @svg.component
            class Bad(svg.Group):
                a: int = 1
                b: int  # pyright: ignore[reportGeneralTypeIssues]


@svg.component("test.thumb")
class Thumb(svg.Image):
    size: float = 16

    def draw(self) -> None:
        self.width = self.height = self.size


@svg.component("test.pile")
class Pile(svg.Cascade):
    count: int = 3

    def draw(self) -> list[svg.Element]:
        return [svg.rect(0, 0, 10, 14) for _ in range(self.count)]


class TestOtherElementClasses:
    def test_an_image_draws_its_own_attributes(self) -> None:
        thumb = Thumb(8, href="data:image/png;base64,AA==")
        assert thumb.width == 8
        thumb.size = 20
        assert thumb.width == 20 and thumb.to_params() == {"size": 20}

    def test_drawing_children_into_an_image_is_an_error(self) -> None:
        @svg.component("test.bad_image")
        class Broken(svg.Image):
            def draw(self) -> svg.Element:
                return svg.circle(0, 0, 1)

        with pytest.raises(TypeError, match="holds no children"):
            Broken()

    def test_a_layout_redraws_inside_its_box(self) -> None:
        pile = Pile(fill="#eee", padding=2, offset=(4, 0))
        assert len(pile) == 3 and pile.box is not None
        pile.count = 5
        assert len(pile) == 5 and pile.box is not None and pile.bbox.width == pytest.approx(30)
        opened, notes = reopen(one(pile))
        assert not notes and type(opened[0]) is Pile and opened[0].count == 5


class NotebookBadge(svg.Group):
    def __init__(self, label: str, *, size: float = 24, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.add(svg.rect(0, 0, size, size, rx=4).as_role("box"))
        self.add(svg.rect(4, 4, 8, 8, fill=svg.gradients.sunset(), filter=svg.filters.blur()))
        self.add(svg.text(label, x=size / 2, y=size * 0.65, text_anchor="middle", style="font-weight: bold"))


@pytest.mark.parametrize("theme", ["default", svg.themes.get("default").dark])
def test_a_component_shown_in_a_notebook_reopens_as_itself(theme: str | svg.Theme) -> None:
    badge = NotebookBadge("A")
    doc = svg.Document(60, 40, theme=theme)
    doc.add(badge).translate(4, 4)
    for shown in (doc._repr_svg_(), badge._repr_svg_()):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            again = svg.Document.from_string(shown)[-1]
        assert type(again) is NotebookBadge


def _builtin_names() -> list[str]:
    return [name for name in COMPONENTS.list() if name in COMPONENTS.builtins]


@pytest.mark.parametrize("name", _builtin_names())
def test_every_builtin_preview_paints(name: str) -> None:
    preview = COMPONENTS.preview(name)
    assert preview is not None, f"{name} has no working preview"
    box = preview.visual_bbox
    assert box is not None and box.width > 0 and box.height > 0
    def paints(node: svg.Element) -> bool:
        fill, stroke = node.computed("fill"), node.computed("stroke")
        return fill is None or str(fill) != "none" or (stroke is not None and str(stroke) != "none")

    painted = [node for node in preview.iter() if node.tag not in ("g", "svg", "tspan") and paints(node)]
    assert painted, f"{name}'s preview paints nothing"


def test_swatches_show_a_placeholder_for_components_without_a_preview() -> None:
    @svg.component("test.needs_args")
    def needs(size: float) -> svg.Rect:
        return svg.rect(0, 0, size, size)

    assert "add preview=" in svg.components.swatches().to_string()


@pytest.mark.parametrize("name", _builtin_names())
def test_every_builtin_follows_the_editing_model(name: str) -> None:
    item = COMPONENTS.preview(name)
    assert item is not None
    names = list(getattr(item, "parts", ()))
    if names:
        getattr(item.parts, names[0]).opacity = 0.5
    redraw = getattr(item, "redraw", None)
    if callable(redraw):
        redraw()
    if names:
        assert str(getattr(item.parts, names[0]).opacity) == "0.5", f"{name}: part edit lost on redraw"
    doc = svg.Document(400, 400)
    doc.add(item)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        opened = svg.Document.from_string(doc.to_string())[0]
    assert not [w for w in caught if issubclass(w.category, svg.errors.ComponentWarning)], name
    assert type(opened) is type(item), f"{name} reopened as {type(opened).__name__}"
    if names:
        assert str(getattr(opened.parts, names[0]).opacity) == "0.5", f"{name}: part edit lost on reopen"
    flat = item.plain()
    holder = svg.Document(400, 400)
    holder.add(flat)
    plain_text = holder.to_string()
    assert "svgwriter:" not in re.sub(r'svgwriter:(?:theme|color-scheme)="[^"]*"', "", plain_text), \
        f"{name}: plain output keeps component data (only theme scope attributes may stay)"
    assert plain_text == svg.Document.from_string(doc.to_string(), plain=True).to_string(), \
        f"{name}: plain copy draws differently"


def test_function_component_names_parts_by_returning_a_mapping() -> None:
    @svg.component("test.tagged")
    def tagged(text: str = "New") -> Any:
        plate = svg.rect(0, 0, 60, 20, rx=10, fill="teal")
        label = svg.text(text, fill="white")
        label.center = plate.center
        return {"plate": plate, "label": label}

    made = tagged("Sale")
    assert list(made.parts) == ["plate", "label"] and len(made) == 2
    made.parts.plate.fill = "tomato"
    doc = svg.Document(80, 30)
    doc.add(made)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        opened = svg.Document.from_string(doc.to_string())[0]
    assert str(opened.parts.plate.fill) == "tomato" and opened.parts.label.text_content == "Sale"
    assert "svgwriter:" not in svg.Document(80, 30).add(made.plain()).to_string()


def test_parts_cannot_be_deleted_or_replaced() -> None:
    chart = svg.charts.Bar([1, 2])
    with pytest.raises(AttributeError, match="can't be deleted"):
        del chart.parts.x_axis
    with pytest.raises(AttributeError):
        chart.parts.x_axis = svg.group()
    with pytest.raises(AttributeError, match="no part 'legend'"):
        _ = chart.parts.legend


EXTRAS = {"stroke": "red", "opacity": 0.5, "id": "extra"}


@pytest.mark.parametrize("name", _builtin_names())
def test_every_builtin_keeps_extra_keywords(name: str) -> None:
    from svgwriter.formats.io._component import _params_of, build

    sample = COMPONENTS.preview(name)
    assert sample is not None
    maker = maker_of(sample)
    params = _params_of(sample, maker)
    assert params is not None, f"{name} records no parameters"
    item, left = build(maker, {**params, **EXTRAS})
    assert not set(left) & set(EXTRAS), f"{name} does not take {left}"
    doc = svg.Document(400, 400)
    doc.add(item)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        opened = svg.Document.from_string(doc.to_string())[0]
    assert not [w for w in caught if issubclass(w.category, svg.errors.ComponentWarning)], name
    assert type(opened) is type(item), f"{name} reopened as {type(opened).__name__}"
    written = item.to_string()
    assert opened.to_string() == written and 'id="extra"' in written and "red" in written


class TestAttributeBrowsing:
    def test_class_names_and_registered_names_are_the_same_object(self) -> None:
        components = svg.components
        assert components.VStack is components.vstack is svg.VStack
        assert components.Star is components.star is svg.paths.Star
        assert components.RegularPolygon is components.regular_polygon
        assert components.Callout is svg.Callout

    def test_dotted_names_nest(self) -> None:
        @svg.component("mypkg.badge")
        def badge() -> svg.Group:
            return svg.group(svg.rect(0, 0, 4, 4))

        assert svg.components.charts.bar is svg.components.charts.Bar is svg.charts.Bar
        assert getattr(svg.components, "charts.bar") is svg.charts.Bar
        assert svg.components.mypkg.badge is badge
        assert "mypkg" in dir(svg.components) and "badge" in dir(svg.components.mypkg)

    def test_dir_lists_names_class_names_and_prefixes(self) -> None:
        names = dir(svg.components)
        assert {"vstack", "VStack", "charts", "list", "swatches"} <= set(names)
        assert {"bar", "Bar", "pie"} <= set(dir(svg.components.charts))

    def test_unknown_names_suggest(self) -> None:
        with pytest.raises(svg.errors.UnknownNameError, match="vstack"):
            _ = svg.components.Vstak
        with pytest.raises(svg.errors.UnknownNameError, match="charts.bar"):
            _ = svg.components.charts.barr


def test_typed_names_match_the_builtins() -> None:
    """The generated names in components.py list every built-in (run `dev.py svgwriter component-names write`)."""
    import re
    from pathlib import Path

    COMPONENTS.list()
    expected: set[str] = set()
    for name in COMPONENTS.builtins:
        prefix, _, local = name.rpartition(".")
        expected.add(f"{prefix}.{local}" if prefix else local)
        spelled = getattr(COMPONENTS.builtins[name], "__name__", "")
        if spelled.replace("_", "").lower() == local.replace("_", "").lower():
            expected.add(f"{prefix}.{spelled}" if prefix else spelled)
        if prefix:
            expected.add(prefix)
    for path in (Path(svg.components.__file__),):
        text = path.read_text(encoding="utf-8")
        block = text[text.index("# -- built-in component names"):text.index("# -- end of built-in component names")]
        found: set[str] = set()
        group = ""
        for line in block.splitlines():
            klass = re.match(r"\s*class _(\w+)Components:", line)
            if klass:
                group = klass.group(1).lower()
                continue
            field = re.match(r"(\s*)(\w+): ", line)
            if field:
                nested = len(field.group(1)) > 4
                found.add(f"{group}.{field.group(2)}" if nested else field.group(2))
        assert found == expected, f"{path.name} is stale: run python scripts/dev.py svgwriter component-names write"


def test_paths_namespace_lists_only_shapes_and_browsing() -> None:
    assert not {"COMPONENTS", "SHAPES", "OUTLINES", "Outline", "browsing", "describe_component"} & set(dir(svg.paths))


class TestRenamedParameters:
    @pytest.mark.parametrize(("make", "message"), [
        (lambda: svg.charts.ColorBar(ramp="viridis"), "ColorBar(ramp=) is now colormap="),  # pyright: ignore[reportCallIssue]
        (lambda: svg.VStack(svg.rect(0, 0, 4, 4), radius=3), "VStack(radius=) is now corner_radius="),
        (lambda: svg.Grid(columns=2, measure="visual"), "Grid(measure=) is now sizing="),
        (lambda: svg.charts.Bar([1, 2], horizontal=True), "Bar(horizontal=True) is now direction='horizontal'"),  # pyright: ignore[reportCallIssue]
        (lambda: svg.charts.Axis(log=True), "Axis(log=True) is now scale='log'"),  # pyright: ignore[reportCallIssue]
        (lambda: svg.paths.RoundedRect(0, 0, 5, 5, radius=2), "RoundedRect(radius=) is now corner_radius="),
        (lambda: svg.paths.Star(5, 5, 4, sides=5), "Star(sides=) is now points="),
    ])
    def test_an_old_keyword_names_the_new_one(self, make: Any, message: str) -> None:
        with pytest.raises(TypeError) as caught:
            make()
        assert str(caught.value) == message

    def test_subclasses_and_function_components_check_too(self, monkeypatch: pytest.MonkeyPatch) -> None:
        class Wide(svg.charts.ColorBar):
            extra: int = 1

        with pytest.raises(TypeError, match=r"^Wide\(ramp=\) is now colormap=$"):
            Wide(ramp="viridis")  # pyright: ignore[reportCallIssue]
        from svgwriter._internal import _component_state

        def tag(text: str, tone: str = "teal") -> svg.Group:
            return svg.group(svg.text(text, fill=tone))

        tag.__module__ = "svgwriter.test"
        monkeypatch.setitem(_component_state.RENAMED_PARAMETERS, tag.__qualname__, {"color": "tone"})
        made = svg.component("test.tag")(tag)
        with pytest.raises(TypeError, match=r"^tag\(color=\) is now tone=$"):
            made("New", color="red")  # pyright: ignore[reportCallIssue]
        assert made("New", tone="red").tag == "g"

    def test_unknown_keywords_suggest_the_components_own_parameters_first(self) -> None:
        with pytest.raises(TypeError, match="did you mean 'colormap'"):
            svg.charts.ColorBar(colourmap="viridis")  # pyright: ignore[reportCallIssue]
        with pytest.raises(TypeError) as caught:
            svg.charts.ColorBar(dark=True)  # pyright: ignore[reportCallIssue]
        assert "did you mean" not in str(caught.value)


def _bar() -> tuple[svg.Document, Any]:
    bar = svg.charts.Bar([3, 5, 2], labels=["a", "b", "c"])
    return one(bar), bar


def _component_warnings(run: Any) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        run()
    return [str(w.message) for w in caught if w.category is svg.errors.ComponentWarning]


class TestEditedDrawings:
    def test_saving_a_deep_edit_warns_and_keeps_the_edit(self) -> None:
        doc, bar = _bar()
        bar.parts.series[1].fill = "green"
        texts: list[str] = []
        caught = _component_warnings(lambda: texts.append(doc.to_string()))
        assert len(caught) == 1 and caught[0].startswith("Bar was edited after it was drawn")
        assert ".parts" in caught[0] and ".plain()" in caught[0] and "plain Group" in caught[0]
        opened, notes = reopen_text(texts[0])
        group = opened.root.children[-1]
        assert type(group) is svg.Group and not notes
        assert "green" in group.to_string()

    def test_redrawing_after_a_deep_edit_warns_once(self) -> None:
        _, bar = _bar()
        bar.parts.series[1].fill = "green"

        def change() -> None:
            bar.data = [4, 4, 4]

        caught = _component_warnings(change)
        assert len(caught) == 1 and "drawing it again replaces those edits" in caught[0]
        assert "green" not in bar.to_string()
        assert not _component_warnings(lambda: setattr(bar, "data", [1, 2, 3]))

    def test_a_layout_component_warns_for_edited_children_only(self) -> None:
        @svg.component("test.card")
        class Card(svg.VStack):
            title: str = "x"

            def draw(self) -> list[svg.Element]:
                return [svg.rect(0, 0, 10, 10), svg.text(self.title), svg.group(svg.circle(0, 0, 3))]

        card = Card()
        doc = one(card)

        def retitle() -> None:
            doc.to_string()
            card.title = "longer title"
            doc.to_string()
            card.title = "y"

        assert not _component_warnings(retitle)
        card[1].fill = "red"
        assert len(_component_warnings(lambda: setattr(card, "title", "z"))) == 1

    def test_part_edits_and_untouched_components_stay_quiet(self) -> None:
        doc, bar = _bar()

        def edit() -> None:
            doc.to_string()
            bar.parts.series.opacity = 0.5
            bar.parts.x_axis.opacity = 0.3
            doc.to_string()
            bar.data = [2, 2, 2]
            doc.to_string()
            bar.clone().data = [1, 1, 1]

        assert not _component_warnings(edit)
        opened, notes = reopen_text(doc.to_string())
        assert type(opened.root.children[-1]) is svg.charts.Bar and not notes

    def test_a_copy_of_an_edited_component_still_warns(self) -> None:
        _, bar = _bar()
        bar.parts.series[0].fill = "green"
        copy = bar.clone()
        assert len(_component_warnings(lambda: setattr(copy, "data", [1, 1, 1]))) == 1


def reopen_text(text: str) -> tuple[svg.Document, list[str]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        opened = svg.Document.from_string(text)
    return opened, [str(w.message) for w in caught if w.category is svg.errors.ComponentWarning]
