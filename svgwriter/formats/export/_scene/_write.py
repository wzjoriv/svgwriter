"""
Excalidraw scenes out: native rectangles, ellipses, diamonds and arrows bound to them, with bound labels.
"""

from __future__ import annotations

import base64
import json
import math
import random
from collections import Counter
from typing import TYPE_CHECKING, Any

from ...._internal._constants import MARKER_DEFAULT_SIZE
from ...._internal._losses import lost
from ....model.attributes.connectors import drawn_ids, head_kind, marker_length
from .._fallback import FALLBACK_DPI, Fallback, effect_scale, every_text
from .._nodes import Outline, centered_on, connector_labels, is_wire, outline_of, wire_ends, wire_of
from ._constants import (
    ARROWHEADS,
    ASCENT,
    CURVE_SAMPLES,
    CUSTOM_KEY,
    DASHED,
    DOTTED,
    EXPORT_FAMILIES,
    EXPORT_TOLERANCE,
    GENERATED_ID,
    LABEL_TOLERANCE,
    LINE_HEIGHT,
    OPACITY_SCALE,
    PAGE_KEY,
    ROUND_FRACTION,
    ROUNDNESS_ADAPTIVE,
    ROUNDNESS_PROPORTIONAL,
    SCENE_TYPE,
    SOURCE,
    TRANSPARENT,
)

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item, Point
    from ...._internal._flat._text_runs import TextRun
    from ....document import Document
    from ....model.elements.core import Element

__all__ = ["to_excalidraw"]

_SHAPES = {"rect": "rectangle", "ellipse": "ellipse", "diamond": "diamond"}
_ENDS = {"marker-start": "startArrowhead", "marker-end": "endArrowhead"}


def to_excalidraw(document: Document, *, seed: int = 0, fallback: Fallback = "image", dpi: float = FALLBACK_DPI) -> str:
    """An Excalidraw scene of native elements, editable in Excalidraw as if drawn there.

    Rectangles (rounded ones too), ellipses and diamonds stay Excalidraw rectangles, ellipses and diamonds; a
    connector joining two drawn shapes (``doc.line(a, b)``) becomes an arrow bound to them, its markers
    arrowheads and its label text bound to it; an open path with markers an arrow, a text centered on the
    shape drawn before it that shape's label; other outlines become ``line`` elements (one per subpath),
    pictures image elements. Groups of two or more shapes become Excalidraw groups, links links, locked
    layers locked elements, and the layer of each element is kept in its ``customData``.

    Parameters
    ----------
    document : Document
        The document to convert.
    seed : int, optional
        Seed for the random seeds Excalidraw stores, so output is reproducible. Defaults to 0.
    fallback : {"image", "drop"}, optional
        What happens to elements with filters or masks, which Excalidraw cannot draw: ``"image"`` embeds a picture
        of the element as it looks, ``"drop"`` keeps it as shapes without the effect. Defaults to "image".
    dpi : float, optional
        Resolution of those pictures. Defaults to 192.

    Returns
    -------
    str
        The scene as JSON text.

    See Also
    --------
    read_excalidraw : Read a scene back.

    Notes
    -----
    Excalidraw has no gradients, holes, bold or italic text, and only its own dash patterns: gradients are
    drawn as their average color, a shape with holes filled whole, text in its regular face and other dash
    patterns as Excalidraw's dashed or dotted line, each reported.

    Examples
    --------
    >>> import json
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._scene._write import to_excalidraw
    >>> doc = svg.Document(120, 40)
    >>> wire = doc.line(doc.rect(0, 10, 20, 20), doc.circle(100, 20, 10), stroke="black", marker_end="arrow")
    >>> scene = json.loads(to_excalidraw(doc))
    >>> [(item["type"], item.get("endArrowhead")) for item in scene["elements"]]
    [('rectangle', None), ('ellipse', None), ('arrow', 'triangle')]
    """
    from ...._internal._flat._flatten import flatten

    scene = flatten(document, handled=frozenset({"image"}), keep_text=every_text, effect_scale=effect_scale(fallback, dpi))
    writer = _Writer(random.Random(seed))
    writer.write(scene)
    return json.dumps({"type": SCENE_TYPE, "version": 2, "source": SOURCE, "elements": writer.elements,
                       "appState": {"viewBackgroundColor": "#ffffff"}, "files": writer.files,
                       PAGE_KEY: {"width": scene.width, "height": scene.height}}, indent=1)


class _Writer:
    """Collects the elements and files of one scene, keeping which element draws which shape and connector."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.elements: list[dict[str, Any]] = []
        self.files: dict[str, Any] = {}
        self.arrows: dict[int, dict[str, Any]] = {}
        self.shapes: dict[str, dict[str, Any]] = {}
        self.heads: set[tuple[int, str]] = set()
        self.taken: set[str] = set()
        self.groups: dict[int, str] = {}
        self.counts: Counter[int] = Counter()

    def write(self, scene: Any) -> None:
        from ...._internal._flat._text_runs import TextRun

        sources = [entry[0] if isinstance(entry, tuple) else entry.source for entry in scene.painted_with_text()]
        drawn = drawn_ids(sources)
        labels = connector_labels(sources)
        runs = Counter(id(run.source) for run in scene.texts)
        self.counts = Counter(id(group) for source in sources for group in _groups(source))
        shaded = 0
        last: dict[str, Any] | None = None
        for entry in scene.painted_with_text():
            if isinstance(entry, tuple):
                last = self.add(self.image(*entry), entry[0])
                continue
            if isinstance(entry, TextRun):
                single = runs[id(entry.source)] == 1
                owner = self.arrows.get(id(labels.get(id(entry.source))))
                if owner is not None and single and not _bound_text(owner):
                    self.bind(owner, self.add(self.text(entry, owner), entry.source))
                elif single and last is not None and _labels(last, entry):
                    self.bind(last, self.add(self.text(entry, last), entry.source))
                    last = None
                else:
                    self.add(self.text(entry), entry.source)
                continue
            marked = wire_of(entry)
            if marked is not None and id(marked[0]) in self.arrows:
                self.arrowhead(self.arrows[id(marked[0])], marked[1], marked[2])
                continue
            shaded += entry.shading is not None
            if is_wire(entry.source, drawn) or _marked(entry):
                arrow = self.add(self.arrow(entry, wire=is_wire(entry.source, drawn)), entry.source)
                self.arrows[id(entry.source)] = arrow
                last = None
                continue
            last = None
            for element in self.outline(entry):
                last = self.add(element, entry.source)
        lost("gradient drawn as its average color", "gradients drawn as their average colors", shaded)
        for arrow in self.arrows.values():
            for key in ("startBinding", "endBinding"):
                bound = arrow[key] and self.shapes.get(arrow[key]["elementId"])
                if bound:
                    arrow[key]["elementId"] = bound["id"]
                    bound["boundElements"] = [*(bound["boundElements"] or []), {"id": arrow["id"], "type": "arrow"}]
                else:
                    arrow[key] = None

    def add(self, element: dict[str, Any], source: Element | None) -> dict[str, Any]:
        """Give *element* its id, groups, layer and lock from *source*, and add it to the scene."""
        own = None if source is None else source.attributes.get("id")
        name = str(own) if own is not None and str(own) not in self.taken else GENERATED_ID.format(number=len(self.elements))
        self.taken.add(name)
        element["id"] = name
        element["seed"] = self.rng.randrange(2 ** 31)
        element["versionNonce"] = self.rng.randrange(2 ** 31)
        if source is not None:
            element["groupIds"] = [self._group_id(group) for group in reversed(_groups(source))
                                   if self.counts[id(group)] >= 2]
            layer, locked = _layer(source)
            if layer:
                element["customData"] = {**element.get("customData", {}), CUSTOM_KEY: {
                    **element.get("customData", {}).get(CUSTOM_KEY, {}), "layer": layer}}
            element["locked"] = locked
            node = source
            while node is not None:
                if node.attributes.get("id") is not None:
                    self.shapes.setdefault(str(node.attributes["id"]), element)
                node = node.parent
        self.elements.append(element)
        return element

    def _group_id(self, group: Element) -> str:
        if id(group) not in self.groups:
            own = group.attributes.get("id")
            name = str(own) if own is not None and str(own) not in self.taken else f"{GENERATED_ID.format(number='g')}{len(self.groups)}"
            self.taken.add(name)
            self.groups[id(group)] = name
        return self.groups[id(group)]

    def outline(self, item: Item) -> list[dict[str, Any]]:
        """The elements drawing one painted outline: a native shape when it is one, else ``line`` elements."""
        from ...._internal._flat._flatten import polylines

        found = outline_of(item)
        if found.box is not None and found.kind in _SHAPES and _fits(found):
            x, y, w, h = found.box
            element = {**_common(item.link), **_paints(item), "type": _SHAPES[found.kind], "x": x, "y": y,
                       "width": w, "height": h}
            if found.radius:
                element["roundness"] = {"type": ROUNDNESS_ADAPTIVE, "value": found.radius}
            return [element]
        lines = polylines(item.data, EXPORT_TOLERANCE)
        filled = item.fill is not None and sum(closed for _, closed in lines) > 1 and _holed(lines)
        if filled:
            lost("shape with holes drawn filled whole", "shapes with holes drawn filled whole")
        return [self.line(item, points, closed) for points, closed in lines]

    def line(self, item: Item, points: list[Point], closed: bool, kind: str = "line") -> dict[str, Any]:
        x0, y0 = points[0]
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        paints = _paints(item)
        if not closed:
            paints["backgroundColor"] = TRANSPARENT
        return {**_common(item.link), **paints, "type": kind, "x": x0, "y": y0, "width": max(xs) - min(xs),
                "height": max(ys) - min(ys), "points": [[px - x0, py - y0] for px, py in points],
                "lastCommittedPoint": None, "startArrowhead": None, "endArrowhead": None}

    def arrow(self, item: Item, wire: bool) -> dict[str, Any]:
        """An arrow along *item*: bound to the shapes a connector joins, curved through points of a curved one."""
        from ...._internal._flat._flatten import polylines

        source = item.source
        kind = getattr(source, "kind", "straight") if wire else "straight"
        if wire and kind == "curved":
            points = [tuple(source.at(share / (CURVE_SAMPLES - 1))) for share in range(CURVE_SAMPLES)]  # type: ignore[union-attr]
        else:
            points = polylines(item.data, EXPORT_TOLERANCE)[0][0]
        element = self.line(item, points, closed=False, kind="arrow")  # type: ignore[arg-type]
        element.update(startBinding=None, endBinding=None, elbowed=False)
        if kind == "curved":
            element["roundness"] = {"type": ROUNDNESS_PROPORTIONAL}
        if wire and source is not None:
            start, end = wire_ends(source)
            element["startBinding"] = {"elementId": start, "focus": 0, "gap": 0}
            element["endBinding"] = {"elementId": end, "focus": 0, "gap": 0}
            own = {"connector": kind}
            for name in ("start", "end"):
                if getattr(source, name, None):
                    own[name] = getattr(source, name)
            element["customData"] = {CUSTOM_KEY: own}
        return element

    def arrowhead(self, arrow: dict[str, Any], name: str, marker: Element) -> None:
        if (id(arrow), name) in self.heads:
            return
        self.heads.add((id(arrow), name))
        if name not in _ENDS:
            lost("marker in the middle of a line dropped", "markers in the middle of lines dropped")
            return
        found = _head(marker, name)
        if found is None:
            lost("marker drawn as an Excalidraw arrowhead", "markers drawn as Excalidraw arrowheads")
        arrow[_ENDS[name]] = found or "arrow"
        size = marker_length(marker, "markerHeight", MARKER_DEFAULT_SIZE) * max(float(arrow["strokeWidth"]), 0.5)
        custom = arrow.setdefault("customData", {}).setdefault(CUSTOM_KEY, {})
        custom[f"{_ENDS[name]}Size"] = round(size, 4)

    def text(self, run: TextRun, container: dict[str, Any] | None = None) -> dict[str, Any]:
        """One text run as a ``text`` element, turned about its center like the run; bound to *container*."""
        matrix = run.matrix
        stretch = math.sqrt(abs(matrix.determinant))
        size, width = run.size * stretch, run.width * stretch
        height = size * LINE_HEIGHT
        angle = math.atan2(matrix.b, matrix.a)
        top = -size * ASCENT
        center_x = matrix.e + math.cos(angle) * width / 2 - math.sin(angle) * (top + height / 2)
        center_y = matrix.f + math.sin(angle) * width / 2 + math.cos(angle) * (top + height / 2)
        family = next((code for word, code in EXPORT_FAMILIES.items() if word in run.family.lower()), 2)
        if run.bold or run.italic:
            lost("bold or italic text drawn regular", "bold or italic texts drawn regular")
        element = {**_common(None), "type": "text", "x": center_x - width / 2, "y": center_y - height / 2,
                   "width": width, "height": height, "angle": angle % math.tau, "text": run.text, "originalText": run.text,
                   "fontSize": size, "fontFamily": family, "textAlign": "left", "verticalAlign": "top",
                   "lineHeight": LINE_HEIGHT, "containerId": None, "autoResize": True,
                   "strokeColor": run.fill.hex if run.fill is not None else TRANSPARENT,
                   "backgroundColor": TRANSPARENT, "fillStyle": "solid", "strokeWidth": 1, "strokeStyle": "solid",
                   "opacity": round(OPACITY_SCALE * run.opacity)}
        if container is not None:
            element.update(containerId=container["id"], textAlign="center", verticalAlign="middle")
        return element

    @staticmethod
    def bind(container: dict[str, Any], text: dict[str, Any]) -> None:
        """Record *text* as the label bound to *container*."""
        container["boundElements"] = [*(container["boundElements"] or []), {"id": text["id"], "type": "text"}]

    def image(self, image: Any, matrix: Any) -> dict[str, Any]:
        """One embedded image over its upright page box, its PNG stored in the files."""
        from ...._internal._render._layers import pixel_box

        box = pixel_box(image, matrix)
        key = f"{GENERATED_ID.format(number='-image')}{len(self.files)}"
        self.files[key] = {"mimeType": "image/png", "id": key, "created": 0,
                           "dataURL": "data:image/png;base64," + base64.b64encode(image.encode("png")).decode("ascii")}
        return {**_common(None), "type": "image", "x": box.x, "y": box.y, "width": box.width, "height": box.height,
                "fileId": key, "status": "saved", "scale": [1, 1], "strokeColor": TRANSPARENT,
                "backgroundColor": TRANSPARENT, "fillStyle": "solid", "strokeWidth": 0, "strokeStyle": "solid",
                "opacity": 100}


def _common(link: str | None) -> dict[str, Any]:
    """The bookkeeping fields every written element carries (its id and seeds come when it is added)."""
    return {"angle": 0, "groupIds": [], "frameId": None, "roundness": None, "version": 1, "isDeleted": False,
            "boundElements": None, "updated": 1, "locked": False, "link": link, "roughness": 0}


def _paints(item: Item) -> dict[str, Any]:
    stroked = item.stroke is not None and item.stroke_width > 0
    opacity = item.fill_opacity if item.fill is not None else item.stroke_opacity
    return {"strokeColor": item.stroke.hex if stroked and item.stroke is not None else TRANSPARENT,
            "backgroundColor": item.fill.hex if item.fill is not None else TRANSPARENT, "fillStyle": "solid",
            "strokeWidth": item.stroke_width if stroked else 0, "strokeStyle": _dash_style(item),
            "opacity": round(OPACITY_SCALE * opacity)}


def _dash_style(item: Item) -> str:
    """Excalidraw's dashed or dotted line nearest *item*'s dashes (reported unless it is one exactly)."""
    if not item.dashes:
        return "solid"
    width = item.stroke_width
    dashes = list(item.dashes) * (2 if len(item.dashes) % 2 else 1)
    style = "dotted" if dashes[0] <= max(2 * width, DOTTED[0] * 2) else "dashed"
    own = DOTTED if style == "dotted" else DASHED
    if any(abs(dashes[i] - (own[i % 2] + (width if i % 2 else 0))) > 1e-6 for i in range(len(dashes))):
        lost("dash pattern drawn as Excalidraw's own", "dash patterns drawn as Excalidraw's own")
    return style


def _fits(found: Outline) -> bool:
    """Whether Excalidraw draws the shape as it is: a rectangle's corner radius at most a quarter of its shorter side."""
    assert found.box is not None
    return found.kind != "rect" or found.radius <= ROUND_FRACTION * min(found.box[2], found.box[3]) + 1e-6


def _holed(lines: list[tuple[list[Point], bool]]) -> bool:
    """Whether a closed subpath lies inside another, so it was a hole Excalidraw fills."""
    boxes = [(min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p))
             for p, closed in lines if closed and p]
    return any(a is not b and a[0] >= b[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]
               for a in boxes for b in boxes)


def _marked(item: Item) -> bool:
    """Whether *item* is one open run of segments carrying a start or end marker, so it is an arrow."""
    source = item.source
    if source is None or not any(source.get(name) for name in _ENDS):
        return False
    from ...._internal._flat._flatten import polylines

    lines = polylines(item.data, EXPORT_TOLERANCE)
    return len(lines) == 1 and not lines[0][1]


def _head(marker: Element, name: str) -> str | None:
    """The Excalidraw arrowhead a marker draws, or None when it is none of them."""
    found = head_kind(marker, name)
    if found in ARROWHEADS:
        return ARROWHEADS[found]
    shapes = [child for child in marker if not isinstance(child, str)]
    tags = [shape.tag for shape in shapes]
    if tags == ["rect"]:
        return "bar"
    if len(shapes) == 2 and tags[1] == "path" and str(shapes[1].get("fill-rule")) == "evenodd":
        if tags[0] == "circle":
            return "circle_outline"
        corners = len(shapes[0].points.tolist()) if tags[0] == "polygon" else 0  # type: ignore[attr-defined]
        return {3: "triangle_outline", 4: "diamond_outline"}.get(corners)
    if tags == ["polygon"] * 3:
        return "crowfoot_many"
    if tags == ["polygon"] * 3 + ["rect"]:
        return "crowfoot_one_or_many"
    return None


def _labels(shape: dict[str, Any], run: TextRun) -> bool:
    """Whether *run* is centered on the native shape *shape* drawn just before it, so it is that shape's label."""
    if shape.get("type") not in _SHAPES.values() or _bound_text(shape):
        return False
    return centered_on(run, (shape["x"], shape["y"], shape["width"], shape["height"]), LABEL_TOLERANCE)


def _bound_text(element: dict[str, Any]) -> bool:
    return any(bound.get("type") == "text" for bound in element.get("boundElements") or [])


def _groups(source: Element | None) -> list[Element]:
    """The ``<g>`` elements around *source* that are not layers, outermost first."""
    found, node = [], source.parent if source is not None else None
    while node is not None and node.parent is not None:
        if node.tag == "g" and node.get("inkscape:groupmode") != "layer":
            found.append(node)
        node = node.parent
    return found[::-1]


def _layer(source: Element) -> tuple[str, bool]:
    """The full name (``"Outer/Inner"``) of the layers around *source*, and whether any of them is locked."""
    from ....model.elements.structure import Layer

    names, locked, node = [], False, source.parent
    while node is not None:
        if isinstance(node, Layer):
            names.append(node.label or str(node.get("id") or "Layer"))
            locked = locked or bool(node.locked)
        node = node.parent
    return "/".join(reversed(names)), locked
