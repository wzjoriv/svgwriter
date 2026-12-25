"""
Pictures of handles and records that point at something drawable: character ranges, animation accessors,
references, aspect-ratio rules, font metrics, glyph boxes and outline corners.

Each function returns a fresh element; :class:`~vecscript._internal._pictured.Pictured` turns it into notebook
output and ``Document.add`` places it.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import Any

from ._boxes import measured_box
from ._constants import (
    ACCENT,
    ANIMATION_TAGS,
    ASPECT_CONTENT,
    ASPECT_VIEWPORT,
    CORNER_RAY,
    DEFAULT_FONT_SIZE,
    GHOST,
    GUIDE_STROKE,
    HIGHLIGHT,
    LABEL_SIZE,
    METRICS_EM,
    METRICS_SAMPLE,
    METRICS_WIDTH,
    OUTLINE,
    PICTURE_BOX,
    SAMPLE_SIZE,
    STROKE,
    TIMELINE_HORIZON,
    TIMELINE_ROW,
    TIMELINE_ROWS,
    TIMELINE_WIDTH,
)
from ._previews import _group, _label, _number, _place, definition_sample

__all__ = [
    "aspect_picture",
    "characters_picture",
    "corner_picture",
    "glyph_picture",
    "guide_picture",
    "metrics_picture",
    "motion_picture",
    "reference_picture",
]

SAMPLE_FILL = "steelblue"


def fit(parent: Any, picture: Any, x: float, y: float, width: float, height: float) -> float:
    """Add *picture* to *parent* scaled into the box at ``(x, y)``, centered across; return the bottom it reaches."""
    box = measured_box(getattr(picture, "visual_bbox", None))
    holder = parent.group()
    holder.add(picture)
    if box is None or box.width <= 0 and box.height <= 0:
        holder.matrix = _place(x, y)
        return y
    scale = min(width / box.width if box.width > 0 else math.inf, height / box.height if box.height > 0 else math.inf)
    holder.matrix = _place(x + (width - box.width * scale) / 2 - box.x * scale, y - box.y * scale, scale)
    return y + box.height * scale


def characters_picture(text: Any, spans: Iterable[tuple[int, int]], caption: str) -> Any:
    """The owning text with the characters ``[start, stop)`` of each span highlighted, captioned below."""
    boxes = text.glyph_boxes()
    outlined = [found for found in (box.placed_bbox() for box in boxes) if found is not None]
    size = DEFAULT_FONT_SIZE
    top = min((found.y for found in outlined), default=-size * 0.8)
    bottom = max((found.y + found.height for found in outlined), default=size * 0.2)
    pad = (bottom - top) * 0.12
    scene = _group()
    marks = scene.group(fill=HIGHLIGHT)
    matrix = text.matrix
    if not matrix.is_identity:
        marks.matrix = matrix
    for start, stop in spans:
        for box in boxes[start:stop]:
            if box.advance > 0:
                marks.rect(box.x, top - pad, box.advance, bottom - top + 2 * pad)
    scene.add(text.clone())
    group = _group()
    end = fit(group, scene, 0, 0, PICTURE_BOX * 2, PICTURE_BOX / 2)
    _label(group, caption, 0, end + LABEL_SIZE * 1.6)
    return group


def motion_picture(elements: Sequence[Any], caption: str) -> Any:
    """The animated element(s), which play in notebooks, over a timeline with a bar for each animation."""
    from ._animation._timing import _durations, intervals

    group = _group()
    scene = _group()
    for element in elements:
        scene.add(element.clone())
    bottom = fit(group, scene, 0, 0, TIMELINE_WIDTH, PICTURE_BOX / 2) if elements else 0.0
    rows: dict[str, list[tuple[float, float, bool]]] = {}
    animations = [node for element in elements for node in element.iter() if node.tag in ANIMATION_TAGS]
    owners = {key: index for index, key in enumerate(dict.fromkeys(id(node.parent) for node in animations))}
    for node in animations:
        name = str(node.get("attributeName") or ("transform" if node.tag == "animateMotion" else node.tag))
        if len(owners) > 1:
            name = f"{owners[id(node.parent)] + 1}. {name}"
        cycle = _durations(node)[0] or 1.0
        played = [(begin, end if math.isfinite(end) else begin + 2 * cycle, not math.isfinite(end))
                  for begin, end in intervals(node, TIMELINE_HORIZON)]
        rows.setdefault(name, []).extend(played)
    span = max((end for spans in rows.values() for _, end, _ in spans), default=1.0) or 1.0
    top = bottom + LABEL_SIZE * 1.5
    label_width = TIMELINE_WIDTH * 0.35
    track = TIMELINE_WIDTH - label_width
    shown = list(rows.items())[:TIMELINE_ROWS]
    for index, (name, spans) in enumerate(shown):
        y = top + index * TIMELINE_ROW
        _label(group, name if spans else f"{name} (on event)", 0, y + TIMELINE_ROW * 0.65, size=LABEL_SIZE * 0.9)
        group.line(label_width, y + TIMELINE_ROW / 2, TIMELINE_WIDTH, y + TIMELINE_ROW / 2, stroke=GHOST,
                   stroke_width=STROKE / 2)
        for begin, end, repeats in spans:
            stop = span if repeats else end
            width = max((stop - begin) / span * track, STROKE * 2)
            group.rect(label_width + begin / span * track, y + TIMELINE_ROW * 0.2, width, TIMELINE_ROW * 0.6,
                       rx=TIMELINE_ROW * 0.15, fill=ACCENT, opacity=0.8)
            if repeats:
                _label(group, "repeats", TIMELINE_WIDTH + LABEL_SIZE * 0.3, y + TIMELINE_ROW * 0.65,
                       size=LABEL_SIZE * 0.8, fill=GHOST)
    axis = top + max(len(shown), 1) * TIMELINE_ROW + LABEL_SIZE * 0.4
    group.line(label_width, axis, TIMELINE_WIDTH, axis, stroke=OUTLINE, stroke_width=STROKE / 2)
    _label(group, "0s", label_width, axis + LABEL_SIZE, size=LABEL_SIZE * 0.8, fill=GHOST)
    _label(group, f"{_number(span)}s", TIMELINE_WIDTH, axis + LABEL_SIZE, size=LABEL_SIZE * 0.8, fill=GHOST,
           text_anchor="end")
    if not rows:
        _label(group, "no animations yet", label_width, top + TIMELINE_ROW * 0.65, size=LABEL_SIZE * 0.9, fill=GHOST)
    if len(rows) > TIMELINE_ROWS:
        _label(group, f"... and {len(rows) - TIMELINE_ROWS} more", 0, axis + LABEL_SIZE, size=LABEL_SIZE * 0.8,
               fill=GHOST)
    _label(group, caption, 0, axis + LABEL_SIZE * 2.6)
    return group


def reference_picture(target: str, element: Any, fallback: Any = None) -> Any:
    """The referenced element (definitions as a sample using them), or a dashed placeholder; *target* above."""
    from ._pictured import color_swatch

    group = _group()
    _label(group, target, 0, 0)
    if element is not None:
        copy = element.clone()
        picture = definition_sample(copy) if hasattr(type(copy), "__vecscript__") else copy
        fit(group, picture, 0, LABEL_SIZE, PICTURE_BOX, PICTURE_BOX * 0.6)
        return group
    size = SAMPLE_SIZE * 0.6
    group.rect(0, LABEL_SIZE, size * 1.5, size, fill="none", stroke=GHOST, stroke_width=STROKE, stroke_dasharray="3 2")
    _label(group, "not resolved", size * 0.75, LABEL_SIZE + size / 2 + LABEL_SIZE * 0.35, fill=GHOST,
           text_anchor="middle")
    if fallback is not None and hasattr(fallback, "hex"):
        chip = color_swatch(fallback)
        chip.matrix = _place(size * 1.5 + LABEL_SIZE, LABEL_SIZE, size / chip.visual_bbox.height)
        group.add(chip)
        _label(group, "fallback", size * 2 + LABEL_SIZE, LABEL_SIZE + size + LABEL_SIZE * 1.2, text_anchor="middle",
               size=LABEL_SIZE * 0.8)
    return group


def _content(group: Any, x: float, y: float, scale_x: float, scale_y: float, **attributes: Any) -> Any:
    """The sample content (a square with a disc and a corner tab) placed at ``(x, y)``, scaled per axis."""
    from ..model.transform.matrix import Matrix

    sample = group.group(**attributes)
    sample.rect(0, 0, ASPECT_CONTENT, ASPECT_CONTENT, fill="#dbe7f3", stroke=SAMPLE_FILL, stroke_width=STROKE)
    sample.circle(ASPECT_CONTENT / 2, ASPECT_CONTENT / 2, ASPECT_CONTENT * 0.3, fill=SAMPLE_FILL)
    sample.rect(0, 0, ASPECT_CONTENT * 0.25, ASPECT_CONTENT * 0.25, fill=ACCENT)
    sample.matrix = Matrix.translate(x, y) @ Matrix.scale(scale_x, scale_y)
    return sample


def aspect_picture(rule: Any) -> Any:
    """A square fitted by the rule into a wide and a tall viewport (dashed); sliced parts show faded outside."""
    from ..model.elements.shapes import Rect

    align = str(rule.align.value)
    slicing = str(rule.meet_or_slice.value) == "slice"
    group = _group()
    wide, tall = ASPECT_VIEWPORT
    x = 0.0
    for width, height in ((wide, tall), (tall, wide)):
        y = (wide - height) / 2
        if align == "none":
            sx, sy = width / ASPECT_CONTENT, height / ASPECT_CONTENT
            left, top = x, y
        else:
            pick = max if slicing else min
            sx = sy = pick(width / ASPECT_CONTENT, height / ASPECT_CONTENT)
            free_x, free_y = width - ASPECT_CONTENT * sx, height - ASPECT_CONTENT * sy
            left = x + free_x * {"xMin": 0.0, "xMid": 0.5, "xMax": 1.0}[align[:4]]
            top = y + free_y * {"YMin": 0.0, "YMid": 0.5, "YMax": 1.0}[align[4:]]
        if slicing:
            _content(group, left, top, sx, sy, opacity=0.25)
        _content(group.group(), left, top, sx, sy).parent.clip(Rect(x, y, width, height))
        group.rect(x, y, width, height, fill="none", stroke=OUTLINE, stroke_width=STROKE, stroke_dasharray="3 2")
        x += width + LABEL_SIZE * 3
    _label(group, str(rule) or "xMidYMid meet", 0, group.visual_bbox.y - LABEL_SIZE * 0.8)
    return group


def metrics_picture(metrics: Any) -> Any:
    """The em scaled to 120 px with a labeled line at the ascent, cap height, x-height, baseline and descent.

    Metrics read from a face show sample letters in it, resting on the baseline; the descent is written
    negative, as it lies below the baseline.
    """
    scale = METRICS_EM / (metrics.units_per_em or 1)
    group = _group()
    lines = (("ascent", -metrics.ascent), ("cap height", -metrics.cap_height), ("x-height", -metrics.x_height),
             ("baseline", 0.0), ("descent", metrics.descent))
    top, bottom = -metrics.ascent * scale, metrics.descent * scale
    background = group.rect(0, top, METRICS_WIDTH, bottom - top, fill="#f3f3f3")
    width = METRICS_WIDTH
    face = metrics.face
    if face is not None:
        weight = face.weight[0] if isinstance(face.weight, tuple) else face.weight
        sample = group.text(METRICS_SAMPLE, x=LABEL_SIZE, y=0, font_family=face.family, font_size=METRICS_EM,
                            font_weight=f"{weight:g}", font_style=face.style, fill=OUTLINE, fill_opacity=0.85)
        box = sample.visual_bbox
        if not box.empty:
            width = max(width, box.x + box.width + LABEL_SIZE)
    background.set("width", width)
    for name, value in lines:
        y = value * scale
        strong = name == "baseline"
        group.line(0, y, width, y, stroke=OUTLINE if strong else GHOST,
                   stroke_width=STROKE * (1.5 if strong else 1), stroke_dasharray=None if strong else "3 2")
        _label(group, name, width + LABEL_SIZE / 2, y + LABEL_SIZE * 0.35)
        _label(group, _number(-value + 0.0), width + LABEL_SIZE * 6.5, y + LABEL_SIZE * 0.35, fill=GHOST,
               size=LABEL_SIZE * 0.9)
    _label(group, f"{_number(metrics.units_per_em)} units per em", 0, bottom + LABEL_SIZE * 1.6, fill=GHOST)
    return group


def glyph_picture(box: Any) -> Any:
    """The glyph outline enlarged, with its baseline, advance box and origin marked."""
    group = _group()
    outline = box.outline.bbox if len(box.outline) else None
    height = max(outline.height if outline is not None else 0.0, box.advance, 1.0)
    scale = PICTURE_BOX / 2 / height
    top = (outline.y if outline is not None else -height) * scale
    bottom = max((outline.y + outline.height) if outline is not None else 0.0, height * 0.25) * scale
    advance = box.advance * scale
    group.rect(0, top, advance, bottom - top, fill="#f3f3f3", stroke=GHOST, stroke_width=STROKE / 2)
    if outline is not None:
        drawn = group.path(box.outline, fill=OUTLINE, fill_opacity=0.85)
        drawn.matrix = _place(0, 0, scale)
    group.line(-LABEL_SIZE, 0, advance + LABEL_SIZE, 0, stroke=ACCENT, stroke_width=STROKE)
    group.circle(0, 0, STROKE * 2.5, fill=ACCENT)
    _label(group, f"{box.char!r}  advance {_number(box.advance)}  at ({_number(box.x)}, {_number(box.y)})", 0,
           bottom + LABEL_SIZE * 1.6)
    return group


def corner_picture(corner: Any) -> Any:
    """The vertex with the incoming edge along +x and the outgoing edge turned by the corner's angle."""
    turn = math.radians(float(corner.angle.degrees))
    group = _group()
    end = (CORNER_RAY * math.cos(turn), CORNER_RAY * math.sin(turn))
    radius = CORNER_RAY / 3
    if abs(turn) > 1e-9:
        large = 1 if abs(turn) > math.pi else 0
        sweep = 1 if turn > 0 else 0
        group.path(f"M{radius} 0A{radius} {radius} 0 {large} {sweep} {radius * math.cos(turn):.4g} "
                   f"{radius * math.sin(turn):.4g}", fill="none", stroke=ACCENT, stroke_width=STROKE)
    group.line(-CORNER_RAY, 0, 0, 0, stroke=OUTLINE, stroke_width=STROKE * 2)
    group.line(0, 0, CORNER_RAY, 0, stroke=GHOST, stroke_width=STROKE, stroke_dasharray="3 2")
    group.line(0, 0, *end, stroke=OUTLINE, stroke_width=STROKE * 2)
    group.circle(0, 0, STROKE * 3, fill=ACCENT)
    point = corner.point
    _label(group, f"corner {corner.index}: turns {corner.angle} at ({_number(point.x)}, {_number(point.y)})",
           -CORNER_RAY, CORNER_RAY + LABEL_SIZE * 1.6)
    return group


def guide_picture(guide: Any) -> Any:
    """The guide line through its point at its angle, the point marked and the guide described below."""
    turn = math.radians(float(guide.angle))
    reach = PICTURE_BOX / 2
    dx, dy = reach * math.cos(turn), reach * math.sin(turn)
    color = guide.color or GUIDE_STROKE
    group = _group()
    group.rect(-reach, -reach, 2 * reach, 2 * reach, fill="none", stroke=GHOST, stroke_width=STROKE / 2,
               stroke_dasharray="3 2")
    group.line(-dx, -dy, dx, dy, stroke=color, stroke_width=STROKE * 1.5)
    group.circle(0, 0, STROKE * 2.5, fill=color)
    name = f"{guide.label!r} " if guide.label else ""
    lock = ", locked" if guide.locked else ""
    _label(group, f"guide {name}at ({_number(guide.x)}, {_number(guide.y)}), {_number(guide.angle)}°{lock}", -reach,
           reach + LABEL_SIZE * 1.6)
    return group
