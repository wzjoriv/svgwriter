"""Every public object shows a picture in notebooks and can be added to a document."""

import enum
import importlib
import inspect
import pkgutil
import re
import typing

import pytest

import vecscript as vs
from vecscript import Typeface
from vecscript._internal._pathbuilder import PathBuilder
from vecscript.model.attributes import PreserveAspectRatio
from vecscript.model.attributes.reference import IRI, FuncIRI
from vecscript.model.color import PaintRef, parse_color
from vecscript.model.pathdata import CenterArc, CurveTo, MoveTo
from vecscript.model.theme import Palette
from vecscript.model.transform import Point, Rotate
from vecscript.motion.video import Frame
from vecscript.ops import FaceMetrics, corners, frame_at_length
from vecscript.ops._text_ops import layout_glyphs

# Objects that have no picture, and why. A new public class must preview or be listed here.
SKIPPED = {
    "Polygons": "flat corner arrays inside the 3D renderer; the faces they become preview as a View3D",
    "Tree": "the 3D renderer's plane partition, ordering data with no shape of its own",
    "Rendered": "the 3D renderer's result data (faces, shading, ground faces); a View3D previews what it draws",
    "RenderJob": "what a View3D hands its renderer (world, camera, size, dpi); the View3D previews the drawing",
    "BBox3D": "a node's box as numbers (corner and size); the node it measures previews itself",
    "Point3D": "a point in space as three numbers; nothing to draw on its own",
    "EdgeParts": "the edge-line segments a View3D draws; the View3D previews the lines",
    "RenderResult": "what a renderer hands back to its View3D (children, attributes); the View3D previews them",
    "Ground": "settings of a World (height and shadow style); it shows through the View3D of that world",
    "BaselinePoints": "a mixin giving Text and TextBlock their baseline points; nothing to draw on its own",
    "Quantity": "a product or ratio of units (area, speed) has no shape; its text repr is the value",
    "Format": "a file format description; nothing to draw",
    "ThemeData": "a theme's tables of your own: text, numbers and lengths with no look; its repr lists them",
    "Roles": "every role of a theme: the theme previews them on its swatch sheet, and each Role its own look",
    "Projection": "a map's CRS, extent and page size as numbers; the map it belongs to previews it",
    "MeshFormat": "a 3D model file format; nothing to draw (the models it reads preview as meshes)",
    "Glb": "a 3D model file format; nothing to draw (the models it reads preview as meshes)",
    "Gltf": "a 3D model file format; nothing to draw (the models it reads preview as meshes)",
    "Obj": "a 3D model file format; nothing to draw (the models it reads preview as meshes)",
    "Off": "a 3D model file format; nothing to draw (the models it reads preview as meshes)",
    "Ply": "a 3D model file format; nothing to draw (the models it reads preview as meshes)",
    "Stl": "a 3D model file format; nothing to draw (the models it reads preview as meshes)",
    "MeshSource": "the file a 3D model was read from (bytes and names); the model previews",
    "LiveTab": "the browser tab show() updates; it displays drawings rather than being one",
    "BrowserBackend": "the explore panel in a browser tab; nothing to draw",
    "VideoBackend": "a video encoder and decoder protocol; nothing to draw",
    "Writer": "serializer state; nothing to draw",
    "SerializeOptions": "serializer settings; nothing to draw",
    "ExportHints": "Inkscape export metadata; nothing to draw",
    "Scope": "a theme scope found while a document is written; the drawing it belongs to previews it",
    "Attr": "an attribute descriptor on element classes",
    "LengthAttr": "an attribute descriptor on element classes",
    "StyleKeywords": "a typed dict of presentation keywords; nothing to draw",
    "Rule": "a CSS rule; its text is the clearest view",
    "RuleSet": "CSS rules; their text is the clearest view",
    "Style": "CSS declarations; their text is the clearest view",
    "StyleSheet": "a CSS sheet; its text is the clearest view",
    "ElementFactory": "builds elements; the elements preview",
    "Event": "an event name mapping; the event registry lists them",
    "Converter": "a conversion plug-in; the converter registry lists them",
    "MapProvider": "a map data source plug-in; the map_provider registry lists them",
    "Project": "project tooling with its own gallery preview",
    "ProjectConfig": "project settings; nothing to draw",
    "Preset": "a project template; nothing to draw",
    "Interactive": "a live widget; displays through ipywidgets",
    "Recorder": "a live widget; displays through ipywidgets",
    "Control": "a widget control; displays through ipywidgets",
    "ColorPicker": "a widget control; displays through ipywidgets",
    "Dropdown": "a widget control; displays through ipywidgets",
    "MultiSelect": "a widget control; displays through ipywidgets",
    "NumberInput": "a widget control; displays through ipywidgets",
    "RangeSlider": "a widget control; displays through ipywidgets",
    "Segmented": "a widget control; displays through ipywidgets",
    "Slider": "a widget control; displays through ipywidgets",
    "SwatchPicker": "a widget control; displays through ipywidgets",
    "ThemePicker": "a widget control; displays through ipywidgets",
    "TextInput": "a widget control; displays through ipywidgets",
    "Toggle": "a widget control; displays through ipywidgets",
}


def _public_classes() -> dict[str, type]:
    """Every class a public module exports, except elements (which draw), errors, keywords and protocols."""
    found: dict[str, type] = {}
    modules = [vs] + [importlib.import_module(info.name) for info in pkgutil.walk_packages(vs.__path__, "vecscript.")
                       if not any(part.startswith("_") for part in info.name.split(".")[1:])]
    for module in modules:
        for name in getattr(module, "__all__", ()):
            item = getattr(module, name, None)
            if not inspect.isclass(item) or not item.__module__.startswith("vecscript"):
                continue
            if issubclass(item, (vs.Element, BaseException, enum.Enum)) or typing.Protocol in item.__mro__:
                continue
            if item.__module__.startswith("vecscript.tools.widgets") and module.__name__ != "vecscript.tools.widgets":
                continue
            found.setdefault(f"{item.__module__}.{item.__qualname__}", item)
    return found


def _previews(cls: type) -> bool:
    """An SVG preview that can also be drawn (``_repr_svg_`` with ``__vecscript__``), HTML, or a raster preview."""
    if hasattr(cls, "_repr_svg_"):
        return hasattr(cls, "__vecscript__")
    return any(hasattr(cls, name) for name in ("_repr_html_", "_repr_png_", "_repr_jpeg_"))


def test_every_public_class_previews_or_says_why_not():
    classes = _public_classes()
    missing = sorted(path for path, cls in classes.items() if cls.__name__ not in SKIPPED
                     and not _previews(cls) and cls is not vs.Document)
    assert not missing, f"public classes without a preview (add one, or a reason to SKIPPED): {missing}"


def test_skip_list_names_real_classes_without_previews():
    names = {cls.__name__: cls for cls in _public_classes().values()}
    assert set(SKIPPED) <= set(names), sorted(set(SKIPPED) - set(names))
    previewing = [name for name in SKIPPED if _previews(names[name])]
    assert not previewing, f"skipped classes that do preview now: {previewing}"


def _objects() -> dict[str, object]:
    dark = vs.themes.get("default").dark
    words = vs.text("Hello world", x=0, y=20)
    dot = vs.circle(10, 10, 5)
    dot.animate.fade_in(1).pulse(begin=1)
    dots = vs.batch.circles([10, 30], 10, 5)
    dots.animate.fade_in(1, stagger=0.5)
    sunset = vs.registry.gradient.get("sunset")()
    fonts = vs.FontBuilder()
    fonts.glyph("o", vs.circle(300, -300, 250))
    objects = {
        "character": words[1],
        "character_range": words[2:7],
        "character_selection": words[[0, 2, 4]],
        "aspect_meet": PreserveAspectRatio(),
        "aspect_slice": PreserveAspectRatio.from_string("xMinYMax slice"),
        "aspect_none": PreserveAspectRatio.from_string("none"),
        "face_metrics": FaceMetrics(1000, 800, 200, 500, 700),
        "face_metrics_of_face": Typeface("Arial").faces[0].metrics,
        "glyph_box": layout_glyphs("g", size=40)[0],
        "corner": corners("M0 0 L10 0 L10 10")[0],
        "motion": dot.animate,
        "batch_motion": dots.animate,
        "event_start": vs.types.EventStart(vs.rect(0, 0, 10, 10, id="key"), "click", 0.25),
        "iri": IRI("#sunset", sunset),
        "iri_unresolved": IRI("#nowhere"),
        "func_iri": FuncIRI("#sunset", sunset),
        "paint_ref": PaintRef(FuncIRI("#sunset", sunset)),
        "paint_ref_unresolved": PaintRef(FuncIRI("#nowhere"), parse_color("teal")),
        "guide": vs.Guide(10, 20, 30, label="edge"),
        "font_builder": fonts,
        "theme": dark,
        "palette": dark.palette,
        "resolved_role": dark.replace(roles={"arrow": {"stroke-width": 3}}).resolve("arrow.head"),
        "fonts": dark.fonts,
        "typeface": Typeface("Arial"),
        "face": Typeface("Arial").faces[0],
        "ease": vs.Ease("ease-in-out"),
        "ease_overshoot": vs.Ease((0.3, -0.5, 0.7, 1.5)),
        "ease_steps": vs.Ease(("steps", 4)),
        "point": Point(3, 4),
        "path_node": vs.path("M0 0 C10 0 20 10 30 10 L40 10")[1],
        "path_frame": frame_at_length("M0 0 C10 0 20 10 30 10", 12),
        "decomposition": vs.Matrix.rotate(30).decompose(),
        "transform": vs.Transform.from_string("rotate(20) scale(1.5)"),
        "transform_op": Rotate(30),
        "length": vs.mm(30),
        "length_relative": vs.Length.from_string("50%"),
        "length_unit": vs.cm,
        "angle": vs.deg(120),
        "angle_unit": vs.turn,
        "path_builder": PathBuilder().move_to(0, 0).line_to(10, 10),
        "path_command": CurveTo(10, -10, 20, 10, 30, 0),
        "move_to": MoveTo(5, 5),
        "center_arc": CenterArc(0, 0, 10, 5, 0, 0, 180),
        "page_size": vs.sizes.a4,
        "view_box": vs.ViewBox(0, 0, 100, 50),
        "color": vs.Color("teal"),
        "matrix": vs.Matrix.rotate(30),
        "path_data": vs.PathData("M0 0 L10 10"),
        "bbox": vs.BBox(0, 0, 10, 5),
        "filter": vs.filters.glow(),
        "gradient": vs.registry.gradient.get("sunset")(),
        "pattern": vs.registry.pattern.get("stripes")(),
        "marker": vs.registry.marker.get("arrow")(),
        "themes": vs.themes,
        "footage": vs.video.Footage.from_array([[[0.2, 0.5, 0.8]] * 4] * 3, fps=1),
    }
    for name in ("animation", "converter", "effect", "event", "filter", "font", "gradient", "interaction",
                 "interpolator", "marker", "path_effect", "pattern", "shape", "size"):
        objects[f"registry_{name}"] = getattr(vs.registry, name)
    return objects


OBJECTS = _objects()


@pytest.mark.parametrize("name", list(OBJECTS))
def test_preview_is_svg_markup(name):
    markup = OBJECTS[name]._repr_svg_()
    assert markup.startswith("<svg")
    assert vs.io.parse(markup).tag == "svg"


@pytest.mark.parametrize("name", list(OBJECTS))
def test_add_draws_the_preview(name):
    doc = vs.Document()
    added = doc.add(OBJECTS[name])
    assert isinstance(added, vs.Element) and added.parent is doc.root
    assert not added.visual_bbox.empty
    assert vs.Document.from_object(OBJECTS[name]).root.children


def test_scene_adds_its_drawing():
    class Still(vs.video.Scene):
        width, height, duration = 20, 10, 1.0

        def build(self, doc: vs.Document) -> None:
            doc.circle(10, 5, 4)

    scene = Still()
    doc = vs.Document()
    group = doc.add(scene)
    assert any(child.tag == "circle" for child in group.iter())


def test_definitions_draw_a_sample_when_added_and_stay_undrawn_when_defined():
    doc = vs.Document(100, 100)
    glow = vs.filters.glow()
    sample = doc.add(glow)
    assert glow.parent is sample
    assert any(child.get("filter") is not None for child in sample.iter() if child is not glow)
    defined = vs.filters.glow()
    doc.define(defined)
    assert defined.parent is doc.defs


def test_definition_preview_scopes_its_ids():
    markup = vs.filters.glow()._repr_svg_() or ""
    ids = re.findall(r'id="([^"]+)"', markup)
    assert ids and all(re.match(r"s[0-9a-f]{6}_", value) for value in ids)


def test_registry_sheet_is_limited_and_names_the_rest():
    markup = vs.registry.effect._repr_svg_()
    assert f"and {len(vs.registry.effect.list()) - 36} more" in markup


def test_theme_sheet_uses_the_theme_colors():
    dark = vs.themes.get("default").dark
    markup = dark._repr_svg_().lower()
    assert dark.palette.background.hex.lower() in markup and dark.palette.primary.hex.lower() in markup


def test_palette_mapping_access_still_works():
    palette = Palette({"background": "white", "foreground": "black"})
    assert palette.background.hex == "#ffffff"
    assert "background" in palette._repr_svg_()


def test_png_preview():
    assert vs.Ease("ease-out")._repr_png_().startswith(b"\x89PNG")


def test_font_registry_sheet_samples_each_registered_family():
    from tests.conftest import box_font
    from vecscript._internal._presets import FONTS

    state = FONTS.state()
    try:
        vs.registry.font(box_font("SvgwPreviewBox"))
        markup = vs.registry.font._repr_svg_()
    finally:
        FONTS.restore(state)
    assert "SvgwPreviewBox" in markup and ">Aa<" in markup


def test_raw_frame_previews_as_png():
    frame = Frame(0, 0.0, 2, 1, bytes([255, 0, 0, 255] * 2), png=False)
    assert frame._repr_png_().startswith(b"\x89PNG")


def test_character_preview_highlights_only_its_characters():
    words = vs.text("Hello", x=0, y=20)
    group = words[1:3].__vecscript__()
    marks = [node for node in group.iter() if node.tag == "rect"]
    assert len(marks) == 2


def test_unresolved_reference_says_so_and_shows_the_fallback():
    markup = PaintRef(FuncIRI("#nowhere"), parse_color("teal"))._repr_svg_() or ""
    assert "not resolved" in markup and "fallback" in markup


def test_motion_timeline_names_each_animated_attribute():
    dot = vs.circle(10, 10, 5)
    dot.animate.fade_in(1).pulse(begin=1)
    markup = dot.animate._repr_svg_() or ""
    assert ">opacity<" in markup and ">transform<" in markup and "repeats" in markup


def test_face_metrics_preview_draws_sample_letters_and_a_negative_descent():
    metrics = Typeface("Arial").faces[0].metrics
    markup = metrics._repr_svg_() or ""
    assert ">Hxgd<" in markup and f">-{metrics.descent:g}<" in markup
