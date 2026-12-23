"""
Excalidraw scenes in: shapes, arrows glued to them as connectors, labels, frames, groups and layers.
"""

from __future__ import annotations

import contextlib
import json
import math
from typing import TYPE_CHECKING, Any

from ...._internal._constants import LAYER_SEPARATOR
from ...._internal._losses import lost
from ._constants import (
    ANCHORS,
    ARROWHEAD_SIZE,
    ASCENT,
    CLIPBOARD_TYPE,
    CUSTOM_KEY,
    DASHED,
    DOTTED,
    FONTS,
    FRAME_TYPES,
    GENERATED_PREFIX,
    GROUP_PREFIX,
    LINE_HEIGHT,
    MARKERS,
    OPACITY_SCALE,
    PAGE_KEY,
    ROUND_FRACTION,
    ROUND_RADIUS,
    ROUNDNESS_ADAPTIVE,
    SCENE_TYPE,
    TRANSPARENT,
)

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.core import Element

__all__ = ["read_excalidraw"]

Point = tuple[float, float]


def read_excalidraw(text: str) -> Document:
    """An Excalidraw scene as a document (sloppiness and hachure fills are drawn clean and solid).

    Elements become native SVG: rectangles, ellipses, diamonds (polygons), lines and arrows (paths, curved
    where Excalidraw rounds them, with their arrowheads as markers), freedraw, text (one ``<text>`` per line)
    and embedded images. A straight or elbow arrow bound to two shapes becomes a connector glued to them,
    its bound text the connector's label. ``groupIds`` become nested ``<g>``, frames groups clipped to the
    frame, and the layers svgwriter wrote :class:`~svgwriter.Layer` again. A scene svgwriter wrote keeps its
    page (the top-level ``"page"`` entry); any other scene is fitted to its drawing. The elements Excalidraw
    copies to the clipboard (``"type": "excalidraw/clipboard"``) read the same way.

    Parameters
    ----------
    text : str
        The scene JSON.

    Returns
    -------
    Document
        The drawing as native SVG elements.

    Raises
    ------
    ValueError
        If the JSON is not an Excalidraw scene.

    See Also
    --------
    to_excalidraw : Write a scene.

    Examples
    --------
    >>> import json
    >>> from svgwriter.formats.export._scene._read import read_excalidraw
    >>> box = {"type": "rectangle", "id": "a", "x": 0, "y": 0, "width": 40, "height": 20}
    >>> other = {**box, "id": "b", "x": 100}
    >>> arrow = {"type": "arrow", "id": "w", "x": 40, "y": 10, "points": [[0, 0], [60, 0]], "endArrowhead": "arrow",
    ...          "startBinding": {"elementId": "a"}, "endBinding": {"elementId": "b"}}
    >>> doc = read_excalidraw(json.dumps({"type": "excalidraw", "elements": [box, other, arrow]}))
    >>> wire = doc.get_element_by_id("w")
    >>> type(wire).__name__, wire.source.id, wire.target.id
    ('Connector', 'a', 'b')
    """
    from ....document import Document

    scene = json.loads(text)
    if not isinstance(scene, dict) or scene.get("type") not in (SCENE_TYPE, CLIPBOARD_TYPE):
        raise ValueError("not an Excalidraw scene (missing type: excalidraw)")
    page = scene.get(PAGE_KEY)
    sized = isinstance(page, dict) and all(isinstance(page.get(k), (int, float)) and page[k] > 0
                                           for k in ("width", "height"))
    doc = Document(page["width"], page["height"]) if sized else Document()
    _Reader(doc, scene.get("files") or {}).read([item for item in scene.get("elements", []) if not item.get("isDeleted")])
    return doc if sized else doc.fit_to_content(padding=10)


class _Reader:
    """Places the elements of one scene in *doc*: holders for groups, frames and layers, connectors last."""

    def __init__(self, doc: Document, files: dict[str, Any]) -> None:
        self.doc = doc
        self.files = files
        self.made: dict[str, Element] = {}
        self.holders: dict[str, Any] = {}
        self.used: set[str] = set()
        self.pending: list[tuple[dict[str, Any], Any, Element]] = []

    def read(self, items: list[dict[str, Any]]) -> None:
        from ....model.elements.structure import A, Group

        by_id = {str(item.get("id")): item for item in items}
        labels = {str(item["containerId"]): item for item in items
                  if item.get("type") == "text" and item.get("containerId") in by_id}
        for item in items:
            kind = item.get("type")
            holder = self._holder(item)
            if kind in FRAME_TYPES:
                self._frame(item, holder)
                continue
            if kind in ("arrow", "line") and _bound(item, by_id) and _glued(item):
                self.pending.append((item, holder, holder.add(Group())))
                continue
            if kind == "text" and item.get("containerId") in labels and labels[item["containerId"]] is item and \
                    by_id[item["containerId"]].get("type") == "arrow" and _glued(by_id[item["containerId"]]) and \
                    _bound(by_id[item["containerId"]], by_id):
                continue
            element = _element(item, self.files)
            if element is None:
                continue
            self._keep_id(element, item.get("id"))
            self.made[str(item.get("id"))] = element
            holder.add(A(element, href=item["link"]) if item.get("link") else element)
        for item, holder, placeholder in self.pending:
            self._connector(item, holder, placeholder, labels.get(str(item.get("id"))))

    def _holder(self, item: dict[str, Any]) -> Any:
        """Where *item* goes: its innermost group, inside its frame, inside its layer, else the page."""
        from ....model.elements.structure import Group

        parent: Any = self._layer(item)
        frame = item.get("frameId")
        if frame and f"frame:{frame}" in self.holders:
            parent = self.holders[f"frame:{frame}"]
        for group_id in reversed(item.get("groupIds") or []):
            key = f"group:{group_id}"
            if key not in self.holders:
                group = parent.add(Group())
                self._keep_id(group, str(group_id), fallback=f"{GROUP_PREFIX}{group_id}")
                self.holders[key] = group
            parent = self.holders[key]
        return parent

    def _layer(self, item: dict[str, Any]) -> Any:
        from ....model.elements.structure import Layer

        custom = item.get("customData")
        name = custom.get(CUSTOM_KEY, {}).get("layer") if isinstance(custom, dict) else None
        if not isinstance(name, str) or not name:
            return self.doc.root
        parent: Any = self.doc.root
        path = []
        for part in name.split(LAYER_SEPARATOR):
            path.append(part)
            key = f"layer:{LAYER_SEPARATOR.join(path)}"
            if key not in self.holders:
                self.holders[key] = parent.add(Layer(label=part))
            parent = self.holders[key]
        if item.get("locked"):
            parent.locked = True
        return parent

    def _frame(self, item: dict[str, Any], holder: Any) -> None:
        """A frame as a group clipped to the frame's box, holding the elements placed in it."""
        from ....model.elements.paint import ClipPath
        from ....model.elements.shapes import Rect
        from ....model.elements.structure import Group

        x, y, w, h = (float(item.get(key, 0)) for key in ("x", "y", "width", "height"))
        clip = self.doc.define(ClipPath(Rect(x, y, w, h)))
        group = holder.add(Group(clip_path=clip))
        if item.get("name"):
            group.label = str(item["name"])
        self._keep_id(group, item.get("id"))
        self.holders[f"frame:{item.get('id')}"] = group

    def _connector(self, item: dict[str, Any], holder: Any, placeholder: Element,
                   label: dict[str, Any] | None) -> None:
        from ....model.elements.shapes import Connector
        from ....model.elements.structure import A

        index = holder.children.index(placeholder)
        holder.remove(placeholder)
        ends = [self.made.get(str((item.get(key) or {}).get("elementId"))) for key in ("startBinding", "endBinding")]
        if ends[0] is None or ends[1] is None:
            drawn = _element(item, self.files)
            if drawn is not None:
                holder.insert(index, A(drawn, href=item["link"]) if item.get("link") else drawn)
            return
        custom = item.get("customData") if isinstance(item.get("customData"), dict) else {}
        own = custom.get(CUSTOM_KEY, {}) if isinstance(custom, dict) else {}
        kind = own.get("connector") or ("elbow" if item.get("elbowed") else "straight")
        style = {**_style(item), "fill": "none", **_markers(item)}
        wire = Connector(ends[0], ends[1], kind=kind, start=own.get("start"), end=own.get("end"), **style)
        self._keep_id(wire, item.get("id"))
        self.made[str(item.get("id"))] = wire
        holder.insert(index, A(wire, href=item["link"]) if item.get("link") else wire)
        if label is not None:
            text = _element(label, self.files)
            if text is not None and text.tag == "text":
                wire.label = text  # type: ignore[assignment]
            elif text is not None:
                wire.parent.insert(wire.parent.children.index(wire) + 1, text)  # type: ignore[union-attr]

    def _keep_id(self, element: Element, name: Any, fallback: str | None = None) -> None:
        """Give *element* the Excalidraw id *name* when it is a valid, unused id svgwriter did not make up."""
        if not isinstance(name, str) or not name or name.startswith(GENERATED_PREFIX):
            return
        for candidate in (name, fallback):
            if candidate is None or candidate in self.used:
                continue
            with contextlib.suppress(ValueError):
                element.id = candidate
                self.used.add(candidate)
                return


def _bound(item: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> bool:
    """Whether a linear element's two ends are bound to shapes of the scene."""
    ends = [(item.get(key) or {}).get("elementId") for key in ("startBinding", "endBinding")]
    return all(end in by_id and by_id[end].get("type") not in ("arrow", "line", "text") for end in ends)


def _glued(item: dict[str, Any]) -> bool:
    """Whether an arrow is drawn as a connector draws it: straight, elbowed, or a connector svgwriter wrote."""
    custom = item.get("customData")
    written = isinstance(custom, dict) and isinstance(custom.get(CUSTOM_KEY), dict) and "connector" in custom[CUSTOM_KEY]
    return written or bool(item.get("elbowed")) or len(item.get("points") or []) == 2


def _paint(value: Any) -> str:
    """An Excalidraw color as an SVG paint (``transparent`` is ``none``)."""
    return "none" if value in (None, TRANSPARENT) else str(value)


def _style(item: dict[str, Any]) -> dict[str, Any]:
    stroke_width = float(item.get("strokeWidth", 2))
    style: dict[str, Any] = {
        "stroke": _paint(item.get("strokeColor", "#1e1e1e")),
        "stroke_width": stroke_width,
        "fill": _paint(item.get("backgroundColor", TRANSPARENT)),
        "stroke_linecap": "round",
        "stroke_linejoin": "round",
    }
    dashes = {"dashed": DASHED, "dotted": DOTTED}.get(item.get("strokeStyle", ""))
    if dashes:
        style["stroke_dasharray"] = f"{dashes[0]:g} {dashes[1] + stroke_width:g}"
    opacity = float(item.get("opacity", OPACITY_SCALE)) / OPACITY_SCALE
    if opacity < 1:
        style["opacity"] = opacity
    return style


def _markers(item: dict[str, Any]) -> dict[str, Any]:
    """The ``marker_start`` and ``marker_end`` drawing an arrow's arrowheads, sized and colored like Excalidraw's."""
    from ....library import markers

    found: dict[str, Any] = {}
    width = max(float(item.get("strokeWidth", 2)), 0.5)
    color = _paint(item.get("strokeColor", "#1e1e1e"))
    custom = item.get("customData")
    own = custom.get(CUSTOM_KEY, {}) if isinstance(custom, dict) else {}
    for key, attribute in (("startArrowhead", "marker_start"), ("endArrowhead", "marker_end")):
        head = item.get(key)
        if not head:
            continue
        name, options = MARKERS.get(head, ("arrow", {}))
        if head not in MARKERS:
            lost("Excalidraw arrowhead drawn as an arrow", "Excalidraw arrowheads drawn as arrows", details=[str(head)])
        size = float(own.get(f"{key}Size") or ARROWHEAD_SIZE) if isinstance(own, dict) else ARROWHEAD_SIZE
        found[attribute] = getattr(markers, name)(size / width, color=None if color == "none" else color, **options)
    return found


def _curve(points: list[Point]) -> str:
    """Path data of the smooth curve through *points* (a Catmull-Rom spline, as Excalidraw rounds lines)."""
    words = [f"M{points[0][0]:g} {points[0][1]:g}"]
    for index in range(len(points) - 1):
        p0 = points[max(index - 1, 0)]
        p1, p2 = points[index], points[index + 1]
        p3 = points[min(index + 2, len(points) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        words.append(f"C{c1[0]:g} {c1[1]:g} {c2[0]:g} {c2[1]:g} {p2[0]:g} {p2[1]:g}")
    return " ".join(words)


def _linear(item: dict[str, Any], style: dict[str, Any]) -> Element | None:
    from ....model.elements.shapes import Path

    x, y = float(item.get("x", 0)), float(item.get("y", 0))
    points = [(x + float(px), y + float(py)) for px, py in item.get("points", [])]
    if len(points) < 2:
        return None
    kind = item.get("type")
    closed = kind == "line" and points[0] == points[-1] and style["fill"] != "none"
    attributes = {**style, "fill": style["fill"] if closed else "none"}
    if kind == "arrow":
        attributes.update(_markers(item))
    if item.get("roundness") and kind in ("line", "arrow") and len(points) > 2 and not item.get("elbowed"):
        return Path(_curve(points) + (" Z" if closed else ""), **attributes)
    path = Path(**attributes).move_to(*points[0])
    for point in points[1:]:
        path.line_to(*point)
    if closed:
        path.close()
    return path


def _text(item: dict[str, Any], style: dict[str, Any]) -> Element:
    from ....model.elements.structure import Group
    from ....model.elements.text import Text

    x, y, w = float(item.get("x", 0)), float(item.get("y", 0)), float(item.get("width", 0))
    size = float(item.get("fontSize", 20))
    anchor = ANCHORS.get(item.get("textAlign", "left"), "start")
    ax = {"start": x, "middle": x + w / 2, "end": x + w}[anchor]
    line_height = float(item.get("lineHeight", LINE_HEIGHT)) * size
    lines = str(item.get("text", "")).split("\n")
    group = Group()
    for index, line in enumerate(lines):
        group.add(Text(line, x=ax, y=y + ASCENT * size + index * line_height, font_size=size,
                       font_family=FONTS.get(int(item.get("fontFamily", 1)), FONTS[1]), text_anchor=anchor,
                       fill=_paint(item.get("strokeColor", "#1e1e1e")), xml_space="preserve",
                       opacity=style.get("opacity")))
    return group if len(lines) > 1 else group[0].clone()


def _element(item: dict[str, Any], files: dict[str, Any]) -> Element | None:
    from ....model.elements.shapes import Ellipse, Polygon, Rect
    from ....model.elements.structure import Image

    kind = item.get("type")
    x, y = float(item.get("x", 0)), float(item.get("y", 0))
    w, h = float(item.get("width", 0)), float(item.get("height", 0))
    style = _style(item)
    element: Element | None
    if kind == "rectangle":
        element = Rect(x, y, w, h, rx=_radius(item.get("roundness"), min(w, h)), **style)
    elif kind == "ellipse":
        element = Ellipse(x + w / 2, y + h / 2, w / 2, h / 2, **style)
    elif kind == "diamond":
        element = Polygon([(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2)], **style)
    elif kind in ("line", "arrow", "freedraw"):
        element = _linear(item, style)
    elif kind == "text":
        element = _text(item, style)
    elif kind == "image":
        data_url = files.get(item.get("fileId", ""), {}).get("dataURL")
        if not data_url:
            lost("Excalidraw image without its file skipped", "Excalidraw images without their files skipped")
            return None
        element = Image(None, x, y, w, h, preserve_aspect_ratio="none", opacity=style.get("opacity"))
        element.set("xlink:href", data_url)
    elif kind in ("embeddable", "iframe"):
        lost("Excalidraw embed drawn as its box", "Excalidraw embeds drawn as their boxes")
        element = Rect(x, y, w, h, **style)
    else:
        lost("Excalidraw element of an unknown kind skipped", "Excalidraw elements of unknown kinds skipped",
             details=[str(kind)])
        return None
    angle = float(item.get("angle", 0.0))
    if angle and element is not None:
        element.rotate(math.degrees(angle), about=(x + w / 2, y + h / 2))  # type: ignore[attr-defined]
    return element


def _radius(roundness: Any, side: float) -> float | None:
    """The corner radius Excalidraw draws a rectangle of shorter side *side* with, or None for sharp corners."""
    if not roundness:
        return None
    if isinstance(roundness, dict) and roundness.get("type") == ROUNDNESS_ADAPTIVE:
        fixed = float(roundness.get("value") or ROUND_RADIUS)
        return side * ROUND_FRACTION if side <= fixed / ROUND_FRACTION else fixed
    return side * ROUND_FRACTION
