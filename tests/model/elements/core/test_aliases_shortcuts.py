from __future__ import annotations

import builtins
import re

import pytest

import vecscript as vs
from tests.conftest import roundtrip, wellformed
from vecscript import _aliases as aliases
from vecscript.model.elements import Element, ElementFactory, GraphicsContainer

SHORTCUTS_PLACED = {
    "rect": ((0, 0, 4, 4), {"rx": 1}, vs.Rect),
    "circle": ((1, 1, 2), {"fill": "red"}, vs.Circle),
    "ellipse": ((1, 1, 2, 3), {}, vs.Ellipse),
    "line": ((0, 0, 4, 4), {"stroke": "black"}, vs.Line),
    "polyline": (([(0, 0), (1, 1)],), {}, vs.Polyline),
    "polygon": (([(0, 0), (1, 1), (1, 0)],), {}, vs.Polygon),
    "path": (("M0 0 H4",), {"stroke_width": 2}, vs.Path),
    "text": (("hi",), {"x": 3, "y": 4}, vs.Text),
    "group": ((), {"opacity": 0.5}, vs.Group),
    "link": ((), {"href": "https://example.org"}, vs.A),
    "switch": ((), {}, vs.elements.Switch),
    "use": (("#x",), {"x": 1}, vs.Use),
    "image": (("pic.png", 0, 0, 10, 10), {}, vs.Image),
}
SHORTCUTS_DEFINED = {
    "linear_gradient": ((vs.Stop(0, "red"),), {"x2": 1}, vs.LinearGradient),
    "radial_gradient": ((), {"r": 0.5}, vs.RadialGradient),
    "pattern": ((), {"width": 4, "height": 4}, vs.Pattern),
    "clip_path": ((), {"clip_path_units": "userSpaceOnUse"}, vs.ClipPath),
    "mask": ((), {}, vs.Mask),
    "marker": ((), {"ref_x": 2, "orient": "auto"}, vs.Marker),
    "filter": ((vs.elements.FeGaussianBlur(2),), {}, vs.Filter),
    "symbol": ((), {"view_box": (0, 0, 4, 4)}, vs.Symbol),
}


def _snake(name: str) -> str:
    special = {"TSpan": "tspan", "TRef": "tref", "MPath": "mpath", "HKern": "hkern", "VKern": "vkern", "Svg": "svg", "StyleTag": "style_tag"}
    return special.get(name) or re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


class TestAliases:
    def test_every_registered_class_has_a_lowercase_alias(self) -> None:
        for cls in Element.registered().values():
            if getattr(vs, cls.__name__, None) is not cls or cls.__name__.startswith("Fe"):
                assert not hasattr(aliases, _snake(cls.__name__)), cls.__name__
                continue
            alias = _snake(cls.__name__)
            assert getattr(vs, alias) is cls, alias
            assert getattr(aliases, alias) is cls

    def test_all_exports_skip_builtin_names(self) -> None:
        assert "circle" in vs.__all__ and "linear_gradient" in vs.__all__ and "FeGaussianBlur" not in vs.__all__
        assert "fe_gaussian_blur" not in vs.__all__ and "font_face" not in vs.__all__ and "Font" not in vs.__all__
        assert "filter" not in vs.__all__ and "set" not in vs.__all__
        assert vs.filter is vs.Filter and vs.set is vs.Set and "Set" in vs.__all__
        assert "AnimateColor" not in vs.__all__ and not hasattr(vs, "AnimateColor")
        namespace: dict[str, object] = {}
        exec("from vecscript import *", namespace)
        assert "filter" not in namespace and "set" not in namespace and namespace["Set"] is vs.Set
        assert builtins.set is set

    def test_alias_builds_elements(self) -> None:
        group = vs.group(vs.circle(1, 2, 3), vs.rect(0, 0, 1, 1), vs.linear_gradient())
        assert [c.tag for c in group] == ["circle", "rect", "linearGradient"]
        assert vs.path is vs.Path and vs.svg is vs.Svg and vs.a is vs.A

    def test_path_builder_is_not_public(self) -> None:
        import vecscript.model.pathdata as pathdata

        assert not hasattr(vs, "PathBuilder") and "PathBuilder" not in pathdata.__all__


class TestDocumentShortcuts:
    @pytest.mark.parametrize("name", sorted(SHORTCUTS_PLACED))
    def test_placed_shortcut(self, name: str) -> None:
        args, kwargs, cls = SHORTCUTS_PLACED[name]
        doc = vs.Document(10, 10)
        element = getattr(doc, name)(*args, **kwargs)
        assert type(element) is cls and element.parent is doc.root
        expected = cls(*args, **kwargs)
        assert element.attributes == expected.attributes

    @pytest.mark.parametrize("name", sorted(SHORTCUTS_DEFINED))
    def test_defined_shortcut(self, name: str) -> None:
        args, kwargs, cls = SHORTCUTS_DEFINED[name]
        doc = vs.Document(10, 10)
        element = getattr(doc, name)(*args, **kwargs)
        assert type(element) is cls and element.parent is doc.defs and element.id
        assert doc.root[0] is doc.defs
        wellformed(doc.to_string())

    def test_shortcut_errors_come_from_the_constructor(self) -> None:
        with pytest.raises(TypeError):
            vs.Document().circle(1, 2, 3, 4)

    def test_with_nesting_on_returned_containers(self) -> None:
        doc = vs.Document(50, 50)
        with doc.group(id="outer") as outer:
            doc.rect(0, 0, 5, 5)
            with outer.group(id="inner") as inner:
                doc.circle(1, 1, 1)
                inner.line(0, 0, 1, 1)
            doc.ellipse(1, 1, 1, 1)
        doc.text("after")
        assert [c.tag for c in outer] == ["rect", "g", "ellipse"]
        assert [c.tag for c in inner] == ["circle", "line"]
        assert [c.tag for c in doc.root] == ["g", "text"]

    def test_definition_used_as_context(self) -> None:
        doc = vs.Document(20, 20)
        with doc.clip_path() as clip:
            doc.circle(10, 10, 8)
        doc.rect(0, 0, 20, 20, clip_path=clip)
        assert clip.parent is doc.defs and clip[0].tag == "circle"
        assert doc.root.find(vs.Rect).get("clip-path") == clip.url  # type: ignore[union-attr]

    def test_with_on_detached_container_is_harmless(self) -> None:
        with vs.Group() as group:
            group.circle(1, 1, 1)
        assert len(group) == 1

    def test_style_and_document_text_shortcuts(self) -> None:
        doc = vs.Document(10, 10)
        doc.accessible_title("T")
        sheet = doc.add_style(vs.types.StyleSheet().rule("rect", fill="red"))
        assert doc.root.children[1] is sheet
        assert str(doc).startswith("<svg") and doc._repr_svg_() == str(doc)

    def test_shortcuts_work_on_every_graphics_container(self) -> None:
        for cls in (vs.Group, vs.Defs, vs.Symbol, vs.elements.Switch, vs.A, vs.ClipPath, vs.Mask, vs.Marker, vs.Pattern, vs.Svg):
            container = cls()
            assert isinstance(container, GraphicsContainer) and isinstance(container, ElementFactory)
            dot = container.circle(1, 1, 1)
            assert dot.parent is container

    def test_container_definitions_go_to_root_defs(self) -> None:
        doc = vs.Document(10, 10)
        group = doc.group()
        grad = group.linear_gradient()
        assert grad.parent is doc.defs
        loose = vs.Group()
        local = loose.radial_gradient()
        assert local.parent is loose.defs and loose[0].tag == "defs"
        defs = vs.Defs()
        assert defs.marker().parent is defs

    def test_container_text_shortcut_replaces_property(self) -> None:
        group = vs.Group()
        label = group.text("hello", x=1)
        assert label.text_content == "hello" and label.parent is group

    def test_document_is_round_trippable(self) -> None:
        doc = vs.Document(30, 30)
        sky = doc.linear_gradient(vs.Stop(0, "white"), vs.Stop(1, "blue"), x2=0, y2=1)
        doc.rect(0, 0, 30, 30, fill=sky)
        doc.polygon([(0, 0), (5, 5), (0, 5)])
        first, second = roundtrip(doc.root)
        assert first == second
