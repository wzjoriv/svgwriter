from __future__ import annotations

import inspect

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.attributes.names import CSS_PROPERTIES, PRESENTATION_ATTRIBUTES, SVG2_ATTRIBUTES, py_name
from svgwriter.model.elements import Element, PresentationAttributes
from svgwriter.model.elements._behavior._presentation import PresentationKeywords

ELEMENTS = sorted(
    [*(cls for cls in Element._registry.values() if cls.__module__.startswith("svgwriter.model.elements.")), svg.Video],
    key=lambda cls: cls.__name__,
)
FRAMES_ONLY = {"Video": {"alpha", "space", "profile"}}
"""Image keywords a video leaves out: its pixels are the footage's frames."""
KEYWORD_KINDS = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)


def _keywords(function: object) -> set[str]:
    return {p.name for p in inspect.signature(function).parameters.values() if p.kind in KEYWORD_KINDS} - {"self"}


def _expected(cls: type) -> set[str]:
    """Every keyword the attribute groups (the ``__init__`` of each base) accept, plus `PresentationKeywords`."""
    names: set[str] = set()
    for base in cls.__mro__[1:]:
        if "__init__" in base.__dict__ and base.__module__.startswith("svgwriter."):
            names |= _keywords(base.__dict__["__init__"])
    if issubclass(cls, PresentationAttributes):
        names |= set(PresentationKeywords.__annotations__)
    return names


@pytest.mark.parametrize("cls", ELEMENTS, ids=lambda cls: cls.__name__)
def test_every_element_lists_its_attributes(cls: type) -> None:
    assert "__init__" in cls.__dict__, f"{cls.__name__} has no generated __init__"
    parameters = inspect.signature(cls).parameters
    missing = _expected(cls) - set(parameters) - FRAMES_ONLY.get(cls.__name__, set())
    assert not missing, f"{cls.__name__} does not list {sorted(missing)}"
    assert any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values())
    assert all(p.annotation is not inspect.Parameter.empty for p in parameters.values())


def test_presentation_keywords_complete_the_presentation_attributes() -> None:
    named = _keywords(PresentationAttributes.__init__)
    extra = set(PresentationKeywords.__annotations__)
    assert not named & extra
    assert named | extra == {py_name(name) for name in PRESENTATION_ATTRIBUTES | CSS_PROPERTIES | SVG2_ATTRIBUTES}


def test_lowercase_aliases_share_the_signature() -> None:
    assert svg.text is svg.Text and inspect.signature(svg.text) == inspect.signature(svg.Text)
    assert {"x", "y", "font_size", "fill", "font_style", "class_", "transform"} <= set(inspect.signature(svg.text).parameters)
    assert list(inspect.signature(svg.rect).parameters)[:4] == ["x", "y", "width", "height"]


@pytest.mark.parametrize(
    "cls", [c for c in ELEMENTS if issubclass(c, PresentationAttributes)], ids=lambda cls: cls.__name__
)
def test_listed_keywords_reach_the_attributes(cls: type) -> None:
    sizes = {"Rect": (0, 0, 1, 1), "Circle": (0, 0, 1), "Ellipse": (0, 0, 1, 1),
             "Video": (svg.video.Footage.from_array(np.zeros((1, 2, 2)), fps=1),)}.get(cls.__name__, ())
    element = cls(*sizes, font_style="italic", fill="red", id="e", data_note="kept")
    assert element.get("font-style") == "italic" and element.get("fill") == "red"
    assert element.id == "e" and element.get("data-note") == "kept"


def test_listed_keywords_keep_their_conversions() -> None:
    text = svg.Text("Hi", x=[1, 2], decoration="underline", class_=["a", "b"], letter_spacing=2)
    assert str(text) == '<text x="1 2" letter-spacing="2" text-decoration="underline" class="a b">Hi</text>'
    use = svg.Use("#a", 1, 2, fill="red")
    assert list(use.attributes.items()) == [("x", 1), ("y", 2), ("xlink:href", "#a"), ("fill", "red")]


def _typed_stand_ins(cls: type) -> dict[str, str]:
    """The ``name = _wrapper(module.function)`` stand-ins in *cls*'s ``if TYPE_CHECKING:`` block, by name."""
    import ast
    import textwrap

    found = {}
    for node in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(cls)))):
        if isinstance(node, ast.If) and getattr(node.test, "id", None) == "TYPE_CHECKING":
            for line in node.body:
                match line:
                    case ast.Assign(targets=[ast.Name(id=alias)], value=ast.Call(args=[ast.Attribute(attr=wrapped)])):
                        found[alias] = wrapped
    return found


@pytest.mark.parametrize(("kind", "owner"), [
    ("effect", "svgwriter.model.elements._accessors:_EffectNames"),
    ("interaction", "svgwriter.model.elements._accessors:Interactions"),
    ("animation", "svgwriter.model.elements._motion:Motion"),
])
def test_every_built_in_preset_is_typed_for_editors(kind: str, owner: str) -> None:
    import importlib

    module, name = owner.split(":")
    cls = getattr(importlib.import_module(module), name)
    typed = _typed_stand_ins(cls)
    assert all(alias == wrapped for alias, wrapped in typed.items())
    untyped = [preset for preset in getattr(svg.registry, kind).list()
               if preset not in typed and not callable(cls.__dict__.get(preset)) and not any(
                   preset in vars(base) for base in cls.__mro__[1:] if base is not object)]
    assert untyped == []
