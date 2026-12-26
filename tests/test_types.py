"""``vs.types`` exports every input alias and overloaded methods show each form to type checkers."""

from __future__ import annotations

import ast
import importlib
import json
import shutil
import subprocess
import sys
import textwrap
import typing
from pathlib import Path

import pytest

import vecscript as vs
from vecscript.model.elements._behavior._measure import Measurement
from vecscript.model.transform.matrix import Matrix

ALIASES = {
    "AlphaLike", "Anchor", "GroundShadow", "Cutter", "LayerOperation", "AngleLike", "ArrayLike", "AttributeType", "BlendModeName", "Cap", "Child", "ClipboardPlatform", "Clock", "Copyable", "CRSLike", "DataFrameLike", "TableRows", "TimelineEvents",
    "ColorLike", "ColorSpaceName", "ProfileLike", "Coordinates", "CornerFilter", "Drawable", "EaseLike", "EaseName", "EffectFunction",
    "EventLike", "EventName", "FillRule", "Fillet", "FilterInput", "FilterLike", "FontFamilyLike", "FontKerning", "FontSource", "FontStyle", "FontVariantLigatures", "FontVariations", "FontWeight",
    "EdgeLines", "FrameData", "Geometry", "HiddenEdges", "HiddenFaces", "HueMethod", "InterpolatorFunction", "Join", "LayoutLength", "SizingMode",
    "LengthAdjust", "LengthLike", "LegendEntries", "LigatureKeyword", "MarkerLike", "MarkerOrient", "NumbersLike", "Operator", "OpticalSizing", "PaddingLike", "PaintLike", "PaintOrder", "PaletteSource",
    "PathDataLike", "PathLike", "Pivot", "Pivot3D", "Point3DLike", "PointLike", "Points3DLike", "PointsLike", "RadiusLike", "Renderer", "RepeatCount", "RoleLike", "RoleSource",
    "SortKey", "SpreadMethod", "StampOrient", "StopSpec", "StyleLike", "StylerFunction", "TrackLike", "TracksLike",
    "TransformLike", "TurnDirection", "CoordinateUnits", "Update", "ViewBoxLike", "View3DExport", "Visibility3D", "MeshShading",
    "TextAnchor", "DominantBaseline", "AlignmentBaseline", "Display", "Visibility", "Overflow", "PointerEvents", "Direction", "UnicodeBidi",
    "WritingMode", "FontVariant", "FontStretch", "ColorInterpolation", "RenderingHint", "ImageRendering", "ShapeRendering", "TextRendering", "Cursor",
    "FormatName", "RendererName", "VideoBackendName", "VideoBackendLike",
}

ANY_ALLOWED = {
    # vs.batch columns: per-copy values of any attribute (a scalar, a sequence or an array)
    "Batch.add(child)", "Batch.insert(child)", "Batch.remove(child)", "Batch.set(value)", "colormap(values)",
    *(f"{name}({column})" for name in ("circles", "ellipses", "rects", "polygons", "polylines", "lines", "points",
                                       "instances", "texts") for column in ("fill", "stroke", "points", "text")),
    # attribute values of any SVG attribute, from the generated element signatures
    *(f"{tag}.__init__({name})" for tag in ("Animate", "AnimateColor", "AnimateMotion", "AnimateTransform")
      for name in ("from_", "to", "by")),
    "Set.__init__(to)",
    # objects of other libraries, or of any kind, handed to converters and registries
    "Converter.read(item)", "Converter.draw_on(target)", "ConverterPresets.register(item)",
    "Document.from_object(item)", "FontPresets.register(item)", "InterpolatorPresets.register(item)",
    "PathEffectPresets.register(item)", "converter(item)", "interpolator(item)", "path_effect(item)",
    "draw(graph)", "from_skia(path)", "Face.__init__(typeface)", "Face.of(typeface)",
    "Motion.tween(start)", "Motion.tween(end)",
    # widget values, whose type is the control's own
    "control(spec)", "Recorder.set(raw)",
}
WIDGETS = ("Control", "ColorPicker", "Dropdown", "MultiSelect", "NumberInput", "RangeSlider", "Segmented", "Slider",
           "SwatchPicker", "TextInput", "ThemePicker", "Toggle")


def _any_parameters() -> set[str]:
    """``Qualname(param)`` for every public callable parameter annotated with a bare ``Any``."""
    import inspect
    import types as pytypes

    seen: set[int] = set()
    found: set[str] = set()

    def walk(owner: object, depth: int) -> None:
        if id(owner) in seen or depth > 4:
            return
        seen.add(id(owner))
        if isinstance(owner, pytypes.ModuleType):
            names = getattr(owner, "__all__", [n for n in dir(owner) if not n.startswith("_")])
        else:
            names = [n for n in vars(owner) if not n.startswith("_") or n == "__init__"]
        for name in names:
            try:
                value = getattr(owner, name)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(value, pytypes.ModuleType):
                if value.__name__.startswith("vecscript"):
                    walk(value, depth + 1)
                continue
            if not str(getattr(value, "__module__", "") or "").startswith("vecscript"):
                continue
            if inspect.isclass(value):
                walk(value, depth + 1)
                continue
            if not callable(value):
                continue
            try:
                parameters = inspect.signature(value).parameters.values()
            except (TypeError, ValueError):
                continue
            for parameter in parameters:
                if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
                    continue
                if parameter.annotation in ("Any", typing.Any):
                    found.add(f"{getattr(value, '__qualname__', name)}({parameter.name})")

    walk(vs, 0)
    return found


def test_public_parameters_name_their_types():
    loose = {entry for entry in _any_parameters() - ANY_ALLOWED if entry.split(".")[0] not in WIDGETS}
    assert not loose, f"type these with vs.types aliases or allow them: {sorted(loose)}"


def test_new_aliases_cover_their_forms():
    assert set(typing.get_args(vs.types.FilterLike)) == {vs.Filter, vs.elements.FilterPrimitive}
    assert set(typing.get_args(vs.types.MarkerLike)) == {str, vs.Marker, vs.Element}
    import inspect as _inspect

    for name in ("marker", "marker_start", "marker_mid", "marker_end"):
        annotation = str(_inspect.signature(vs.Path).parameters[name].annotation)
        assert annotation == "MarkerLike | None", (name, annotation)
    assert "multiply" in typing.get_args(vs.types.BlendModeName)
    assert "ease-in-out" in typing.get_args(vs.types.EaseName)
    from vecscript._internal._constants import BUILTIN_EVENTS

    assert set(typing.get_args(vs.types.EventName)) == set(BUILTIN_EVENTS)
    assert str in typing.get_args(vs.types.SortKey)
    import inspect

    assert "LengthLike" in str(inspect.signature(vs.Document).parameters["width"].annotation)


def test_every_ease_name_the_type_lists_makes_an_ease():
    for name in typing.get_args(vs.types.EaseName):
        assert vs.Ease(name)(1.0) == 1.0


def test_named_eases_take_underscores():
    assert vs.Ease("ease_in_out")(0.5) == vs.Ease("ease-in-out")(0.5)


def test_animations_start_on_an_event_object():
    rect = vs.rect(0, 0, 4, 4, id="r")
    rect.animate.on(vs.registry.event.get("click")).pulse()
    assert "r.click" in vs.io.to_string(rect)


ENTRY_TYPES = {"ColorSpaceDefinition", "Event"}
"""Classes a registry stores, built by hand to register one."""

KEYWORD_TYPES = {"StyleKeywords"}
"""Typed dicts of keyword arguments, defined beside the elements that take them."""

THEME_TYPES = {"Role"}
"""Objects a theme hands out, for annotating code that takes them."""


def test_types_exports_every_alias():
    assert set(vs.types.__all__) == ALIASES | ENTRY_TYPES | KEYWORD_TYPES | THEME_TYPES
    assert "types" in vs.__all__
    for name in ALIASES:
        assert getattr(vs.types, name) is not None


def _declared_for_type_checkers() -> dict[str, str]:
    """Each name ``vs.types`` defines or re-exports at top level, under ``TYPE_CHECKING`` too, and where from."""
    declared: dict[str, str] = {}

    def walk(statements: list[ast.stmt]) -> None:
        for node in statements:
            if isinstance(node, ast.If):
                walk(node.body)
            elif isinstance(node, ast.ImportFrom):
                declared.update({a.name: str(node.module) for a in node.names if a.asname == a.name})
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                declared[node.target.id] = ""
            elif isinstance(node, ast.ClassDef):
                declared[node.name] = ""

    walk(ast.parse(Path(vs.types.__file__).read_text(encoding="utf-8")).body)
    return declared


def test_type_checkers_see_every_name():
    declared = _declared_for_type_checkers()
    assert not set(vs.types.__all__) - KEYWORD_TYPES - ENTRY_TYPES - set(declared)
    lazy = {name for name in dir(vs.types) if not name.startswith("_")} - set(vs.types.__all__)
    assert lazy, "the keyword enums are listed by dir()"
    for name in lazy:
        module = importlib.import_module(f"vecscript.{declared[name]}")
        assert getattr(module, name) is getattr(vs.types, name), name


@pytest.mark.parametrize("name", sorted(ALIASES))
def test_aliases_live_only_in_types(name):
    import vecscript.model.attributes
    import vecscript.model.color
    import vecscript.model.elements
    import vecscript.model.elements.filters
    import vecscript.model.theme

    modules = (vs, vecscript.model.attributes, vecscript.model.color, vecscript.model.elements,
               vecscript.model.elements.filters, vs.ops, vs.video, vecscript.model.theme)
    for module in modules:
        assert name not in getattr(module, "__all__", ())
        assert not hasattr(module, name)


def test_role_type_is_what_theme_roles_gives():
    assert type(vs.themes.get("default").roles.line) is vs.types.Role


def test_point_alias_covers_point():
    assert vs.Point in typing.get_args(vs.types.PointLike)


@pytest.mark.skipif(sys.version_info < (3, 11), reason="typing.get_overloads needs Python 3.11")
@pytest.mark.parametrize(("func", "count"), [
    (Measurement.contains, 3),
    (Matrix.__matmul__, 3),
])
def test_overloads_registered(func, count):
    assert len(typing.get_overloads(func)) == count


REVEAL = """
import numpy as np
import vecscript as vs

r = vs.rect(0, 0, 10, 10)
reveal_type(r.contains(1, 2))
reveal_type(r.contains((1, 2)))
reveal_type(r.contains(np.zeros((3, 2))))
p: vs.types.PointLike = (1.0, 2.0)
reveal_type(vs.Matrix.translate(1, 2) @ p)
operand: vs.types.FilterLike = vs.elements.FeGaussianBlur(std_deviation=2)
reveal_type(operand)
key: vs.types.SortKey = "y"
reveal_type(key)
ease: vs.types.EaseName = "ease-in"
reveal_type(ease)
space: vs.types.ColorSpaceName = "oklch"
reveal_type(space)
reveal_type(vs.Color.from_string("red").mix("blue", space="hsl", hue="longer"))
paint: vs.types.PaintLike = "red"
reveal_type(paint)
doc = vs.Document(100, 100)
reveal_type(doc.paths.star(50, 50, 20))
reveal_type(doc.paths.polygon(50, 50, 20, 6))
reveal_type(doc.paths.arrow(0, 0, 10, 10))
"""


def _pyright() -> str | None:
    found = shutil.which("pyright", path=str(Path(sys.executable).parent))
    return found or shutil.which("pyright")


@pytest.mark.skipif(_pyright() is None, reason="pyright not installed")
def test_editors_see_each_form(tmp_path):
    check = tmp_path / "reveal.py"
    check.write_text(textwrap.dedent(REVEAL), encoding="utf-8")
    root = Path(vs.__file__).resolve().parent.parent
    (tmp_path / "pyrightconfig.json").write_text(json.dumps({
        "extraPaths": [str(root)], "pythonVersion": f"{sys.version_info[0]}.{sys.version_info[1]}",
    }), encoding="utf-8")
    result = subprocess.run(
        [_pyright(), "--outputjson", "--pythonpath", sys.executable, str(check)],
        capture_output=True, text=True, cwd=tmp_path, timeout=300,
    )
    report = json.loads(result.stdout)
    revealed = [d["message"] for d in report["generalDiagnostics"] if "Type of" in d["message"]]
    assert len(revealed) == 13, report["generalDiagnostics"]
    assert '"bool"' in revealed[0]
    assert '"bool"' in revealed[1]
    assert "ndarray" in revealed[2]
    assert '"Point"' in revealed[3]
    assert "FeGaussianBlur" in revealed[4]
    assert '"str"' in revealed[5] or "Literal['y']" in revealed[5]
    assert "ease-in" in revealed[6]
    assert "oklch" in revealed[7]
    assert '"Color"' in revealed[8]
    assert '"str"' in revealed[9] or "Literal['red']" in revealed[9]
    assert '"Polygon | Path"' in revealed[10]
    assert '"Polygon"' in revealed[11]
    assert '"Path"' in revealed[12]
    errors = [d["message"] for d in report["generalDiagnostics"] if d["severity"] == "error"]
    assert not errors, errors


ACCESSORS = """
import vecscript as vs

dot = vs.circle(0, 0, 5)
reveal_type(dot.effect.glow)
reveal_type(dot.effect("glow"))
reveal_type(vs.path("M0 0 L5 5").path_effect.roughen)
motion: vs.elements.Motion = vs.elements.Motion(dot)
reveal_type(motion.fade_in)
motion.fade_in(1, bogus=2)
"""


@pytest.mark.skipif(_pyright() is None, reason="pyright not installed")
def test_stubs_type_preset_accessors(tmp_path):
    check = tmp_path / "accessors.py"
    check.write_text(textwrap.dedent(ACCESSORS), encoding="utf-8")
    root = Path(vs.__file__).resolve().parent.parent
    (tmp_path / "pyrightconfig.json").write_text(json.dumps({
        "extraPaths": [str(root)], "pythonVersion": f"{sys.version_info[0]}.{sys.version_info[1]}",
    }), encoding="utf-8")
    result = subprocess.run(
        [_pyright(), "--outputjson", "--pythonpath", sys.executable, str(check)],
        capture_output=True, text=True, cwd=tmp_path, timeout=300,
    )
    diagnostics = json.loads(result.stdout)["generalDiagnostics"]
    revealed = [d["message"] for d in diagnostics if "Type of" in d["message"]]
    assert len(revealed) == 4, diagnostics
    assert "Circle" in revealed[0] and "Circle" in revealed[1]
    assert "Path" in revealed[2]
    assert "dur" in revealed[3] and "ease" in revealed[3]
    errors = [d for d in diagnostics if d["severity"] == "error"]
    assert len(errors) == 1 and errors[0]["range"]["start"]["line"] == 9 and "bogus" in errors[0]["message"], errors


def test_point_attributes_are_typed_properties():
    """Named points and edges are real annotated properties, so editors and stubs see them."""
    import typing

    from vecscript.model.elements._behavior._placement import Placement
    from vecscript.model.pathdata.data import BBox
    from vecscript.model.transform.matrix import Point

    for name in ("center", "top_left", "top_center", "top_right", "center_left",
                 "center_right", "bottom_left", "bottom_center", "bottom_right"):
        prop = getattr(Placement, name)
        assert isinstance(prop, property) and prop.fset is not None and prop.__doc__
        assert typing.get_type_hints(prop.fget)["return"] is Point
        assert typing.get_type_hints(getattr(BBox, name).fget)["return"] is Point
    for name in ("left", "right", "top", "bottom"):
        assert typing.get_type_hints(getattr(Placement, name).fget)["return"] is float


SWEEP_SETUP = """
import typing
import numpy as np
import vecscript as vs

moving = typing.cast(vs.types.Drawable, vs.circle(0, 0, 5))
line = vs.text("Hello world", x=0, y=30)
dot = vs.circle(0, 0, 5)
scene = typing.cast(vs.video.Scene, None)


def grow(element: vs.types.Drawable, progress: float, *, width: float = 40) -> None: ...
"""
SWEEP = [
    ('reveal_type(vs.Color("red"))', '"Color"'),
    ("reveal_type(vs.Color(1, 0.5, 0))", '"Color"'),
    ('reveal_type(vs.Color([0.7, 0.1, 30], "oklch"))', '"Color"'),
    ('reveal_type(vs.Color(np.zeros((2, 4, 3)), "oklab", alpha=0.5))', '"Color"'),
    ('reveal_type(vs.Color(["red"] * 3, space="oklch"))', '"Color"'),
    ("vs.Color(1, 0)", None),
    ('vs.Color("red", "srgb")', None),
    ("reveal_type(vs.circle(0, 0, 5).home)", '"Circle"'),
    ("reveal_type(moving.matrix)", '"Matrix"'),
    ("reveal_type(moving.home.matrix)", '"Matrix"'),
    ("reveal_type(moving.translate(1, 2))", '"Transformable"'),
    ("reveal_type(moving.place(1, 2))", '"Transformable"'),
    ("reveal_type(line[0:5])", '"CharacterRange"'),
    ("reveal_type(line[:5].translate(1))", '"CharacterRange"'),
    ("reveal_type(line[::2])", "CharacterSelection"),
    ("reveal_type(line[[0, 2]].translate(1, 2))", '"CharacterSelection"'),
    ("reveal_type(line[[0, 2]].bbox)", '"BBox"'),
    ("reveal_type(line[[0, 2]].isolate())", '"list[Text]"'),
    ("reveal_type(dot.cx)", '"float | Length"'),
    ('dot.cx = "5mm"', ""),
    ("reveal_type(dot.opacity)", '"float | None"'),
    ("reveal_type(vs.group().bbox)", '"BBox"'),
    ("reveal_type(vs.Image(vs.Pixels(np.zeros((2, 2, 3)))).pixels)", '"Pixels"'),
    ('vs.text("a", text_anchor="midle")', None),
    ('vs.text("a", dominant_baseline="central", writing_mode="vertical-rl", pointer_events="none")', ""),
    ('vs.text("a", font_family=vs.Document(1, 1).theme.fonts.family)', ""),
    ('vs.rect(0, 0, 1, 1).below(dot, align="upper")', None),
    ('vs.HStack(dot, justify="between")', None),
    ('vs.Document(1, 1).export("png")', ""),
    ('reveal_type(vs.Document(1, 1).export("png"))', '"bytes"'),
    ('reveal_type(vs.Document(1, 1).export("svg"))', '"str"'),
    ('reveal_type(vs.filters.get("blur")())', '"Filter"'),
    ('reveal_type(vs.markers.get("arrow")())', '"Marker"'),
    ('reveal_type(vs.fonts.get("x"))', '"Typeface"'),
    ("reveal_type(vs.patterns.list())", '"list[str]"'),
    ("reveal_type(vs.gradients.swatches())", '"Document"'),
    ("vs.VStack(vs.Document(10, 10), dot, gap=2)", ""),
    ("vs.Image(vs.Pixels(np.zeros((2, 2, 3))))", ""),
    ("reveal_type(vs.Document(10, 10).root)", '"Svg"'),
    ("reveal_type(scene.attach(dot, grow, begin=1, duration=0.5, width=3))", '"Circle"'),
    ("reveal_type(scene.attach(dot, grow, width=3))", '"Circle"'),
    ("scene.attach(dot, grow, widht=3)", None),
]
"""Each line of the editor sweep and what its ``reveal_type`` shows; "" means it type-checks, None that it must not."""


@pytest.mark.skipif(_pyright() is None, reason="pyright not installed")
def test_editor_sweep(tmp_path):
    lines = [line for line, _ in SWEEP]
    check = tmp_path / "sweep.py"
    setup = textwrap.dedent(SWEEP_SETUP).strip().splitlines()
    check.write_text("\n".join([*setup, *lines]) + "\n", encoding="utf-8")
    root = Path(vs.__file__).resolve().parent.parent
    (tmp_path / "pyrightconfig.json").write_text(json.dumps({
        "extraPaths": [str(root)], "pythonVersion": f"{sys.version_info[0]}.{sys.version_info[1]}",
    }), encoding="utf-8")
    pyright = _pyright()
    assert pyright is not None
    result = subprocess.run(
        [pyright, "--outputjson", "--pythonpath", sys.executable, str(check)],
        capture_output=True, text=True, cwd=tmp_path, timeout=300,
    )
    found: dict[int, list[dict]] = {}
    for diagnostic in json.loads(result.stdout)["generalDiagnostics"]:
        found.setdefault(diagnostic["range"]["start"]["line"] - len(setup), []).append(diagnostic)
    problems = []
    for index, (line, expected) in enumerate(SWEEP):
        seen = found.get(index, [])
        errors = [d["message"] for d in seen if d["severity"] == "error"]
        if expected is None:
            if not errors:
                problems.append(f"{line}: expected a type error")
            continue
        revealed = [d["message"] for d in seen if "Type of" in d["message"]]
        if not expected:
            if errors:
                problems.append(f"{line}: {errors}")
            continue
        if errors or not revealed or expected not in revealed[0] or "Unknown" in revealed[0]:
            problems.append(f"{line}: {errors or revealed}")
    assert not problems, "\n".join(problems)


def test_format_renderer_and_video_backend_names_match_their_registries():
    names = typing.get_args(typing.get_args(vs.types.FormatName)[0])
    assert set(names) == set(vs.formats.list())
    assert set(typing.get_args(typing.get_args(vs.types.RendererName)[0])) <= set(vs.registry.renderer)
    assert set(typing.get_args(typing.get_args(vs.types.VideoBackendName)[0])) == set(vs.registry.video_backend.list())


def test_export_return_types_follow_each_format():
    from vecscript._internal._typing import BinaryFormatName, TextFormatName

    binary, text = set(typing.get_args(BinaryFormatName)), set(typing.get_args(TextFormatName))
    writers = {name: vs.formats.get(name).binary for name in vs.formats.writers() if name != "video"}
    assert binary == {name for name, is_binary in writers.items() if is_binary}
    assert text == {name for name, is_binary in writers.items() if not is_binary}


@pytest.mark.parametrize("preset", ["filters.drop_shadow", "markers.arrow", "patterns.dots", "gradients.sunset"])
def test_preset_runtime_signatures_spell_out_keywords(preset):
    import inspect

    module, name = preset.split(".")
    parameters = inspect.signature(getattr(getattr(vs, module), name)).parameters
    assert "stroke_width" in parameters and "id" in parameters
    assert list(parameters.values())[-1].kind is inspect.Parameter.VAR_KEYWORD


def test_public_modules_list_no_private_names():
    import importlib
    import pkgutil

    modules = [importlib.import_module(info.name) for info in pkgutil.walk_packages(vs.__path__, "vecscript.")]
    leaks = {}
    for module in modules:
        if any(part.startswith("_") for part in module.__name__.split(".")):
            continue
        hidden = [name for name in dir(module) if name.startswith("_") and not name.startswith("__")]
        if hidden:
            leaks[module.__name__] = hidden
    assert not leaks, leaks
