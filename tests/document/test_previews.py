"""Every public object shows a picture in notebooks and can be added to a document."""

import enum
import importlib
import inspect
import pkgutil
import re
import typing

import pytest

import svgwriter as svg
from svgwriter import Typeface
from svgwriter._internal._drawable import notebook_markup
from svgwriter.model.pathdata import CenterArc, CurveTo, MoveTo, PathBuilder
from svgwriter.model.theme import Palette
from svgwriter.model.transform import Point, Rotate

# Objects that have no picture, and why. A new public class must preview or be listed here.
SKIPPED = {
    "Quantity": "a product or ratio of units (area, speed) has no shape; its text repr is the value",
    "Format": "a file format description; nothing to draw",
    "Writer": "serializer state; nothing to draw",
    "SerializeOptions": "serializer settings; nothing to draw",
    "Connection": "a live Inkscape connection; nothing to draw",
    "ExportHints": "Inkscape export metadata; nothing to draw",
    "Guide": "Inkscape guide metadata, shown by Inkscape itself",
    "Attr": "an attribute descriptor on element classes",
    "LengthAttr": "an attribute descriptor on element classes",
    "Rule": "a CSS rule; its text is the clearest view",
    "RuleSet": "CSS rules; their text is the clearest view",
    "Style": "CSS declarations; their text is the clearest view",
    "StyleSheet": "a CSS sheet; its text is the clearest view",
    "IRI": "a reference by id; the referenced element previews",
    "FuncIRI": "a reference by id; the referenced element previews",
    "PaintRef": "a reference to a paint server; the server previews",
    "PreserveAspectRatio": "an alignment keyword pair; its text is the clearest view",
    "BatchMotion": "an accessor bound to elements; the elements preview",
    "Motion": "an accessor bound to an element (element.animate); the element previews",
    "ElementFactory": "builds elements; the elements preview",
    "EventStart": "an event timing value; its text is the clearest view",
    "Event": "an event name mapping; the event registry lists them",
    "Character": "a view into a text element; the text previews",
    "CharacterRange": "a view into a text element; the text previews",
    "CharacterSelection": "a view into a text element; the text previews",
    "Arc": "the editable parameters of a path already in a drawing; the path previews",
    "Star": "the editable parameters of a path already in a drawing; the path previews",
    "FontBuilder": "a font under construction; the built Typeface previews",
    "Corner": "a vertex record from outline analysis; nothing useful to draw alone",
    "FaceMetrics": "font metric numbers; their text is the clearest view",
    "GlyphBox": "a glyph measurement record; nothing useful to draw alone",
    "Frame": "an encoder-internal rendered frame",
    "Video": "reading frames needs ffmpeg; video[i] is an <image>, which previews",
    "Converter": "a conversion plug-in; the converter registry lists them",
    "Project": "project tooling with its own gallery preview",
    "ProjectConfig": "project settings; nothing to draw",
    "Preset": "a project template; nothing to draw",
    "Preview": "already an HTML gallery of rendered outputs",
    "PreviewConfig": "preview settings; nothing to draw",
    "Interactive": "a live widget; displays through ipywidgets",
    "Recorder": "a live widget; displays through ipywidgets",
    "Control": "a widget control; displays through ipywidgets",
    "Checkbox": "a widget control; displays through ipywidgets",
    "ColorPicker": "a widget control; displays through ipywidgets",
    "Dropdown": "a widget control; displays through ipywidgets",
    "IntSlider": "a widget control; displays through ipywidgets",
    "MultiSelect": "a widget control; displays through ipywidgets",
    "Number": "a widget control; displays through ipywidgets",
    "RangeSlider": "a widget control; displays through ipywidgets",
    "Segmented": "a widget control; displays through ipywidgets",
    "Slider": "a widget control; displays through ipywidgets",
    "Swatches": "a widget control; displays through ipywidgets",
    "Text": "a widget control; displays through ipywidgets",
    "Toggle": "a widget control; displays through ipywidgets",
}


def _public_classes() -> dict[str, type]:
    """Every class a public module exports, except elements (which draw), errors, keywords and protocols."""
    found: dict[str, type] = {}
    modules = [svg] + [importlib.import_module(info.name) for info in pkgutil.walk_packages(svg.__path__, "svgwriter.")
                       if not any(part.startswith("_") for part in info.name.split(".")[1:])]
    for module in modules:
        for name in getattr(module, "__all__", ()):
            item = getattr(module, name, None)
            if not inspect.isclass(item) or not item.__module__.startswith("svgwriter"):
                continue
            if issubclass(item, (svg.Element, BaseException, enum.Enum)) or typing.Protocol in item.__mro__:
                continue
            if item.__module__.startswith("svgwriter.tools.widgets") and module.__name__ != "svgwriter.tools.widgets":
                continue
            found.setdefault(f"{item.__module__}.{item.__qualname__}", item)
    return found


def test_every_public_class_previews_or_says_why_not():
    classes = _public_classes()
    missing = sorted(path for path, cls in classes.items() if cls.__name__ not in SKIPPED
                     and not (hasattr(cls, "_repr_svg_") and hasattr(cls, "__svgwriter__"))
                     and cls is not svg.Document and not hasattr(cls, "_repr_html_"))
    assert not missing, f"public classes without a preview (add one, or a reason to SKIPPED): {missing}"


def test_skip_list_names_real_classes_without_previews():
    names = {cls.__name__: cls for cls in _public_classes().values()}
    assert set(SKIPPED) <= set(names), sorted(set(SKIPPED) - set(names))
    previewing = [name for name in SKIPPED if hasattr(names[name], "__svgwriter__")]
    assert not previewing, f"skipped classes that do preview now: {previewing}"


def _objects() -> dict[str, object]:
    dark = svg.themes.get("dark")
    objects = {
        "theme": dark,
        "palette": dark.palette,
        "fonts": dark.fonts,
        "typeface": Typeface("Arial"),
        "face": Typeface("Arial").faces[0],
        "ease": svg.Ease("ease-in-out"),
        "ease_overshoot": svg.Ease((0.3, -0.5, 0.7, 1.5)),
        "ease_steps": svg.Ease(("steps", 4)),
        "point": Point(3, 4),
        "decomposition": svg.Matrix.rotate(30).decompose(),
        "transform": svg.Transform.parse("rotate(20) scale(1.5)"),
        "transform_op": Rotate(30),
        "length": svg.mm(30),
        "length_relative": svg.Length.parse("50%"),
        "length_unit": svg.cm,
        "angle": svg.deg(120),
        "angle_unit": svg.turn,
        "path_builder": PathBuilder().move_to(0, 0).line_to(10, 10),
        "path_command": CurveTo(10, -10, 20, 10, 30, 0),
        "move_to": MoveTo(5, 5),
        "center_arc": CenterArc(0, 0, 10, 5, 0, 0, 180),
        "page_size": svg.sizes.a4,
        "view_box": svg.ViewBox(0, 0, 100, 50),
        "color": svg.parse_color("teal"),
        "matrix": svg.Matrix.rotate(30),
        "path_data": svg.PathData("M0 0 L10 10"),
        "bbox": svg.BBox(0, 0, 10, 5),
        "filter": svg.filters.glow(),
        "gradient": svg.registry.gradient.get("sunset")(),
        "pattern": svg.registry.pattern.get("stripes")(),
        "marker": svg.registry.marker.get("arrow")(),
        "themes": svg.themes,
    }
    for name in ("animation", "behavior", "converter", "effect", "event", "filter", "font", "gradient", "interaction",
                 "interpolator", "marker", "path_effect", "pattern", "shape", "size"):
        objects[f"registry_{name}"] = getattr(svg.registry, name)
    return objects


OBJECTS = _objects()


@pytest.mark.parametrize("name", list(OBJECTS))
def test_preview_is_svg_markup_or_png(name):
    markup = OBJECTS[name]._repr_svg_()
    if markup is None:  # filters and embedded images show as PNG, which GitHub keeps
        assert OBJECTS[name]._repr_png_().startswith(b"\x89PNG")
        return
    assert markup.startswith("<svg")
    assert svg.parse(markup).tag == "svg"


@pytest.mark.parametrize("name", list(OBJECTS))
def test_add_draws_the_preview(name):
    doc = svg.Document()
    added = doc.add(OBJECTS[name])
    assert isinstance(added, svg.Element) and added.parent is doc.root
    assert added.visual_bbox is not None
    assert svg.Document.from_object(OBJECTS[name]).root.children


def test_scene_adds_its_drawing():
    class Still(svg.Scene):
        width, height, duration = 20, 10, 1.0

        def build(self, doc: svg.Document) -> None:
            doc.circle(10, 5, 4)

    scene = Still()
    doc = svg.Document()
    group = doc.add(scene)
    assert any(child.tag == "circle" for child in group.iter())


def test_definitions_draw_a_sample_when_added_and_stay_undrawn_when_defined():
    doc = svg.Document(100, 100)
    glow = svg.filters.glow()
    sample = doc.add(glow)
    assert glow.parent is sample
    assert any(child.get("filter") is not None for child in sample.iter() if child is not glow)
    defined = svg.filters.glow()
    doc.define(defined)
    assert defined.parent is doc.defs


def test_definition_preview_scopes_its_ids():
    markup = notebook_markup(svg.Document.from_object(svg.filters.glow()).to_string(xml_declaration=False))
    ids = re.findall(r'id="([^"]+)"', markup)
    assert ids and all(re.match(r"s[0-9a-f]{6}-", value) for value in ids)


def test_registry_sheet_is_limited_and_names_the_rest():
    markup = svg.Document.from_object(svg.registry.effect).to_string(xml_declaration=False)
    assert f"and {len(svg.registry.effect.list()) - 36} more" in markup


def test_theme_sheet_uses_the_theme_colors():
    dark = svg.themes.get("dark")
    markup = dark._repr_svg_().lower()
    assert dark.palette.background.hex.lower() in markup and dark.palette.primary.hex.lower() in markup


def test_palette_mapping_access_still_works():
    palette = Palette({"background": "white", "foreground": "black"})
    assert palette.background.hex == "#ffffff"
    assert "background" in palette._repr_svg_()


def test_png_preview():
    assert svg.Ease("ease-out")._repr_png_().startswith(b"\x89PNG")


def test_font_registry_sheet_samples_each_registered_family():
    from svgwriter._internal._presets import FONTS

    from ..ops.test_fonts import _box_font

    state = FONTS.state()
    try:
        svg.registry.font(_box_font("SvgwPreviewBox"))
        markup = svg.registry.font._repr_svg_()
    finally:
        FONTS.restore(state)
    assert "SvgwPreviewBox" in markup and ">Aa<" in markup
