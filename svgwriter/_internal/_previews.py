"""
Pictures of svgwriter's non-drawing objects (themes, easings, units, definitions, registries) for notebooks and ``doc.add``.

Each function returns a fresh element; :class:`~svgwriter._internal._pictured.Pictured` turns it into notebook
output and ``Document.add`` places it.
"""

from __future__ import annotations

import importlib
import math
import re
from typing import Any

from ._constants import (
    ACCENT,
    ARC_RADIUS,
    CARD_TEXT,
    CHIP,
    EASE_BOX,
    EASE_PLOT_SAMPLES,
    ELLIPSIS,
    GHOST,
    HEADING_SIZE,
    LABEL_SIZE,
    OUTLINE,
    PAGE_PREVIEW,
    PREVIEW_FONT,
    RENDERER_3D_LIBRARY,
    RULER_MAX,
    RULER_MIN,
    RULER_TICKS,
    SAMPLE_FRAME,
    SAMPLE_REACH,
    SAMPLE_SIZE,
    SHEET_CARD_KINDS,
    SHEET_CELL,
    SHEET_COLUMNS,
    SHEET_GAP,
    SHEET_LABEL_MIN,
    SHEET_LIMIT,
    SHEET_SAMPLE,
    SHEET_TEXT,
    SPECIMEN_FACES,
    SPECIMEN_TEXT,
    STROKE,
    STROKED_ROLES,
    SWATCH,
)
from ._pictured import matrix_picture, path_picture

__all__ = [
    "angle_picture",
    "center_arc_picture",
    "command_picture",
    "decomposition_picture",
    "definition_sample",
    "ease_picture",
    "face_picture",
    "fonts_picture",
    "length_picture",
    "matrix_picture",
    "page_picture",
    "palette_picture",
    "path_frame_picture",
    "path_node_picture",
    "path_picture",
    "point_picture",
    "registry_picture",
    "theme_picture",
    "typeface_picture",
    "viewbox_picture",
]

THEME_ROLES = ("box", "shape", "accent", "outline", "line", "dot", "success", "warning", "error")
ELEVATION_SAMPLES = ("card", "raised", "overlay")
TEXT_ROLES = ("title", "subtitle", "text", "caption", "code", "label")
STRIP = ("primary", "secondary", "accent", "success", "warning", "error")


def _group(**properties: Any) -> Any:
    from ..model.elements.structure import Group

    return Group(**properties)


def _label(parent: Any, text: str, x: float, y: float, size: float = LABEL_SIZE, **properties: Any) -> Any:
    properties.setdefault("fill", OUTLINE)
    return parent.text(text, x=x, y=y, font_family=PREVIEW_FONT, font_size=size, **properties)


def _number(value: float) -> str:
    return f"{value:.4g}"


def point_picture(point: Any) -> Any:
    """A dot at the point, labeled with its coordinates."""
    group = _group()
    x, y = float(point[0]), float(point[1])
    group.circle(x, y, STROKE * 2.5, fill=ACCENT)
    _label(group, f"({_number(x)}, {_number(y)})", x + STROKE * 5, y - STROKE * 4)
    return group


def path_node_picture(node: Any) -> Any:
    """The node's path thinly stroked, the node dotted, its handles dashed to small squares, and its number."""
    group = _group()
    group.add(path_picture(node.path.d))
    anchor = node.point
    for handle in (node.handle_in, node.handle_out):
        if handle is not None:
            group.line(anchor.x, anchor.y, handle.x, handle.y, stroke=GHOST, stroke_width=STROKE,
                       stroke_dasharray="3 2")
            group.rect(handle.x - STROKE * 1.5, handle.y - STROKE * 1.5, STROKE * 3, STROKE * 3, fill=OUTLINE)
    group.circle(anchor.x, anchor.y, STROKE * 3, fill=ACCENT)
    _label(group, f"node {node.index}", anchor.x + STROKE * 5, anchor.y - STROKE * 4)
    return group


def _arrow(group: Any, x: float, y: float, dx: float, dy: float, color: str, name: str) -> None:
    """A line from (x, y) along the unit direction (dx, dy) with a head and a name at its tip."""
    length = ARC_RADIUS
    tip_x, tip_y = x + dx * length, y + dy * length
    group.line(x, y, tip_x, tip_y, stroke=color, stroke_width=STROKE * 2)
    head = STROKE * 7
    group.polyline([(tip_x - dx * head - dy * head / 2, tip_y - dy * head + dx * head / 2), (tip_x, tip_y),
                    (tip_x - dx * head + dy * head / 2, tip_y - dy * head - dx * head / 2)],
                   fill="none", stroke=color, stroke_width=STROKE * 2, stroke_linejoin="round")
    _label(group, name, tip_x + dx * LABEL_SIZE * 0.5 + (0 if dx >= 0 else -LABEL_SIZE * 2.4), tip_y + dy * LABEL_SIZE,
           fill=color)


def path_frame_picture(frame: Any) -> Any:
    """The point as a dot with the tangent (red) and the normal (dark) drawn as arrows from it."""
    group = _group()
    x, y = frame.point
    _arrow(group, x, y, frame.tangent.x, frame.tangent.y, ACCENT, "tangent")
    _arrow(group, x, y, frame.normal.x, frame.normal.y, OUTLINE, "normal")
    group.circle(x, y, STROKE * 3, fill=ACCENT)
    return group


def decomposition_picture(parts: Any) -> Any:
    """The recomposed transform's grid picture (see :func:`matrix_picture`)."""
    from ..model.transform.matrix import Matrix

    matrix = (Matrix.translate(parts.tx, parts.ty) @ Matrix.rotate(parts.angle) @ Matrix.skew_x(parts.skew_x)
              @ Matrix.scale(parts.sx, parts.sy))
    return matrix_picture(matrix)


def command_picture(command: Any) -> Any:
    """The command drawn from the origin, which is marked with a dot."""
    from ..model.pathdata.commands import MoveTo
    from ..model.pathdata.data import PathData

    group = _group()
    group.circle(0, 0, STROKE * 2, fill=ACCENT)
    if not isinstance(command, MoveTo):
        group.add(path_picture(PathData([MoveTo(0, 0), command])))
    else:
        group.add(point_picture((command.x, command.y)))
    return group


def center_arc_picture(arc: Any) -> Any:
    """The arc traced with a thin stroke, its center marked."""
    group = _group()
    group.polyline(arc.sample(EASE_PLOT_SAMPLES), fill="none", stroke=OUTLINE, stroke_width=STROKE)
    group.circle(arc.cx, arc.cy, STROKE * 2, fill=ACCENT)
    return group


def viewbox_picture(box: Any) -> Any:
    """The viewBox as a dashed rectangle with its origin marked and its numbers written above."""
    from ..model.pathdata.data import BBox
    from ._pictured import box_picture

    group = box_picture(BBox(box.min_x, box.min_y, box.width, box.height))
    _label(group, f"viewBox {box.svg_value()}", box.min_x, box.min_y - LABEL_SIZE / 2,
           size=max(LABEL_SIZE, box.width / 20))
    return group


def page_picture(size: Any) -> Any:
    """The page to scale (longer side 120 px), labeled with its size."""
    width, height = float(size.width), float(size.height)
    longest = max(width, height) or 1.0
    scale = PAGE_PREVIEW / longest
    group = _group()
    group.rect(0, 0, width * scale, height * scale, fill="white", stroke=OUTLINE, stroke_width=STROKE)
    _label(group, str(size), 0, height * scale + LABEL_SIZE * 1.5)
    return group


def ease_picture(ease: Any) -> Any:
    """The curve over time in a unit box, with the identity diagonal for reference; overshoot leaves the box."""
    times = [index / EASE_PLOT_SAMPLES for index in range(EASE_PLOT_SAMPLES + 1)]
    samples = [(t, float(ease(t))) for t in times]
    low = min(0.0, *(value for _, value in samples))
    group = _group()
    group.rect(0, 0, EASE_BOX, EASE_BOX, fill="none", stroke=GHOST, stroke_width=STROKE)
    group.line(0, EASE_BOX, EASE_BOX, 0, stroke=GHOST, stroke_width=STROKE / 2, stroke_dasharray="3 2")
    points = [(t * EASE_BOX, (1 - value) * EASE_BOX) for t, value in samples]
    group.polyline(points, fill="none", stroke=ACCENT, stroke_width=STROKE * 2, stroke_linejoin="round")
    _label(group, repr(ease), 0, EASE_BOX * (1 - low) + LABEL_SIZE * 1.6)
    return group


def length_picture(length: Any) -> Any:
    """A ruler as long as the length (relative units and extreme lengths drawn at a stand-in size)."""
    from ..model.units.lengths import Unit

    unit = getattr(length, "unit", Unit.NONE)
    note = ""
    try:
        drawn = abs(float(length.to_user_units())) if unit in (Unit.NONE, Unit.PX) or length.absolute else None
    except (TypeError, ValueError):
        drawn = None
    if drawn is None:
        drawn, note = RULER_MAX / 4, " (relative, not to scale)"
    elif not RULER_MIN <= drawn <= RULER_MAX:
        drawn, note = min(max(drawn, RULER_MIN), RULER_MAX), " (not to scale)"
    group = _group()
    tick = LABEL_SIZE * 0.8
    group.line(0, 0, drawn, 0, stroke=OUTLINE, stroke_width=STROKE)
    for step in range(RULER_TICKS + 1):
        x = drawn * step / RULER_TICKS
        size = tick if step in (0, RULER_TICKS) else tick / 2
        group.line(x, 0, x, -size, stroke=OUTLINE, stroke_width=STROKE)
    _label(group, f"{length}{note}", 0, LABEL_SIZE * 1.4)
    return group


def angle_picture(angle: Any) -> Any:
    """An arc from the x axis through the angle (clockwise, as SVG's ``rotate``), with both rays."""
    degrees = float(angle.degrees)
    radius = ARC_RADIUS
    group = _group()
    group.circle(0, 0, radius, fill="none", stroke=GHOST, stroke_width=STROKE / 2)
    group.line(0, 0, radius, 0, stroke=GHOST, stroke_width=STROKE)
    end = math.radians(degrees)
    x, y = radius * math.cos(end), radius * math.sin(end)
    if abs(degrees) >= 360:
        group.circle(0, 0, radius, fill="none", stroke=ACCENT, stroke_width=STROKE * 2)
    elif degrees:
        large = 1 if abs(degrees) > 180 else 0
        sweep = 1 if degrees > 0 else 0
        group.path(f"M{radius} 0A{radius} {radius} 0 {large} {sweep} {x:.6g} {y:.6g}", fill="none", stroke=ACCENT,
                   stroke_width=STROKE * 2)
    group.line(0, 0, x, y, stroke=OUTLINE, stroke_width=STROKE)
    group.circle(0, 0, STROKE * 2, fill=OUTLINE)
    _label(group, str(angle), -radius, radius + LABEL_SIZE * 1.6)
    return group


def _swatches(group: Any, palette: Any, top: float, text_fill: str = OUTLINE, columns: int = 3) -> float:
    """Draw a chip and the name and hex of every palette color; return the bottom."""
    from ._pictured import color_swatch

    width = SHEET_CELL * 1.6
    row = 0
    for index, name in enumerate(palette):
        row, column = divmod(index, columns)
        x, y = column * width, top + row * (CHIP + LABEL_SIZE)
        chip = color_swatch(palette[name])
        chip.matrix = _place(x, y, CHIP / SWATCH)
        group.add(chip)
        _label(group, name, x + CHIP * 1.3, y + CHIP * 0.45, fill=text_fill)
        _label(group, palette[name].hex, x + CHIP * 1.3, y + CHIP * 0.45 + LABEL_SIZE, size=LABEL_SIZE * 0.8,
               fill=text_fill, opacity=0.7)
    return top + (row + 1) * (CHIP + LABEL_SIZE)


def _place(x: float, y: float, scale: float = 1.0) -> Any:
    from ..model.transform.matrix import Matrix

    return Matrix.translate(x, y) @ Matrix.scale(scale)


def palette_picture(palette: Any) -> Any:
    """A chip for every color with its name and hex value."""
    group = _group()
    _swatches(group, palette, 0)
    return group


def _role(element: Any, theme: Any, role: str) -> Any:
    """Style *element* as *role* inline, with the role's effect and path effect, so it keeps the look in any document."""
    style = str(theme.style(role))
    if style:
        element.set("style", style)
    for name, value in theme.attributes(role).items():
        element.set(name, value)
    path_effect = theme._path_effects.get(role)
    if path_effect is not None and element.tag != "text":
        drawn = path_effect.apply(element, theme, f"roles.{role}.path-effect")
        element.parent.children = [drawn if child is element else child for child in element.parent.children]
        drawn.parent, element.parent, element = element.parent, None, drawn
    effect = theme._effects.get(role)
    if effect is not None:
        where = f"roles.{role}.effect"
        if effect.filter() is None:
            effect.apply(element, theme, where)
        else:
            element.filter = _inline_shadow(effect.build_filter(theme, where), theme)
    return element


def _inline_shadow(filter_: Any, theme: Any) -> Any:
    """*filter_* with its theme-shadow floods set to the theme's shadow color, so another document theme keeps it."""
    shadow = theme.style("filter.shadow")
    for node in filter_.iter():
        names = str(node.attributes.get("class", "")).split()
        if "role-filter-shadow" in names:
            rest = [name for name in names if name != "role-filter-shadow"]
            if rest:
                node.set("class", " ".join(rest))
            else:
                node.attributes.pop("class")
            node.set("flood-color", shadow["flood-color"])
            node.set("flood-opacity", float(shadow.get("flood-opacity", 1)) * float(node.get("flood-opacity") or 1))
    return filter_


def _font_size(theme: Any, role: str) -> float:
    match = re.match(r"\s*([\d.]+)", str(theme.style(role).get("font-size", "")))
    return float(match[1]) if match else HEADING_SIZE


def theme_picture(theme: Any) -> Any:
    """The theme on its own background: name, palette chips, a sample of each shape role and each text role."""
    palette = theme.palette
    group = _group()
    width = SHEET_CELL * 1.6 * 3 + LABEL_SIZE
    background = group.rect(-LABEL_SIZE, -HEADING_SIZE * 2, width, 0, fill=palette.background.hex,
                            stroke=palette.border.hex, stroke_width=STROKE)
    _role(group.text(theme.name, x=0, y=0), theme, "title")
    bottom = _swatches(group, palette, LABEL_SIZE, text_fill=palette.foreground.hex)
    top = bottom + LABEL_SIZE
    step = width / len(THEME_ROLES)
    for index, role in enumerate(THEME_ROLES):
        x = index * step
        if role in ("line", "outline"):
            sample = group.line(x, top + CHIP, x + CHIP, top) if role == "line" else group.rect(x, top, CHIP, CHIP)
        elif role == "dot":
            sample = group.circle(x + CHIP / 2, top + CHIP / 2, CHIP / 4)
        elif role == "shape":
            sample = group.circle(x + CHIP / 2, top + CHIP / 2, CHIP / 2)
        else:
            sample = group.rect(x, top, CHIP, CHIP)
        _role(sample, theme, role)
        _label(group, role, x, top + CHIP + LABEL_SIZE * 1.2, size=LABEL_SIZE * 0.8, fill=palette.muted.hex)
    y = top + CHIP + LABEL_SIZE * 2.6
    for index, role in enumerate(ELEVATION_SAMPLES):
        x = index * width / len(ELEVATION_SAMPLES)
        _role(group.rect(x, y, width / len(ELEVATION_SAMPLES) - CHIP, CHIP * 1.4), theme, role)
        _label(group, role, x + CHIP * 0.4, y + CHIP * 0.85, size=LABEL_SIZE * 0.8, fill=palette.foreground.hex)
    y += CHIP * 1.4 + LABEL_SIZE * 1.6
    for role in TEXT_ROLES:
        y += _font_size(theme, role) * 1.4
        _role(group.text(role.capitalize() if role != "code" else "code()", x=0, y=y), theme, role)
    background.set("height", y + HEADING_SIZE * 2.5)
    return group


def resolved_role_picture(found: Any) -> Any:
    """A sample styled with the merged style, the chain (``arrow → arrow.head``) and a property, value, origin table."""
    group = _group()
    style = found.style
    _label(group, " → ".join(found.chain), 0, 0, size=HEADING_SIZE)
    top = LABEL_SIZE
    if "font-size" in style or "font-family" in style:
        sample = group.text("Sample", x=0, y=top + CHIP)
    elif str(style.get("fill", "")) == "none":
        sample = group.line(0, top + CHIP, CHIP * 3, top)
    else:
        sample = group.rect(0, top, CHIP * 3, CHIP)
    if str(style):
        sample.set("style", str(style))
    y = top + CHIP + LABEL_SIZE * 2
    columns = (0, SHEET_CELL * 1.4, SHEET_CELL * 3)
    for x, heading in zip(columns, ("property", "value", "from"), strict=True):
        _label(group, heading, x, y, font_weight="bold")
    for prop, value in style.items():
        y += LABEL_SIZE * 1.4
        text = value.svg_value() if hasattr(value, "svg_value") else str(value)
        for x, cell in zip(columns, (prop, text, found.origins.get(prop, found.role)), strict=True):
            _label(group, cell, x, y)
    return group


def face_picture(face: Any, size: float = HEADING_SIZE) -> Any:
    """A line of sample text in the face, labeled with its family, weight and style."""
    group = _group()
    weight = face.weight[0] if isinstance(face.weight, tuple) else face.weight
    label = f"{face.family} {face.subfamily or ''} {weight:g} {face.style}".replace("  ", " ")
    _label(group, label, 0, 0, size=LABEL_SIZE * 0.8, fill=GHOST)
    group.text(SPECIMEN_TEXT, x=0, y=size * 1.3, font_family=face.family, font_size=size, font_weight=f"{weight:g}",
               font_style=face.style, font_stretch=f"{face.stretch[0]:g}%", fill=OUTLINE)
    return group


def typeface_picture(typeface: Any) -> Any:
    """A specimen: the family name, then a line of sample text in each face (at most eight)."""
    group = _group()
    group.text(typeface.name, x=0, y=0, font_family=typeface.svg_value(), font_size=HEADING_SIZE * 1.5, fill=OUTLINE)
    faces = list(typeface.faces)[:SPECIMEN_FACES]
    if any(face.source is not None for face in faces):
        from ..model.elements.structure import StyleTag

        try:
            group.insert(0, StyleTag(typeface.to_css(faces)))
        except (OSError, TypeError, ValueError):
            pass
    for index, face in enumerate(faces):
        line = face_picture(face)
        line.matrix = _place(0, HEADING_SIZE + index * HEADING_SIZE * 2.6)
        group.add(line)
    if len(typeface.faces) > SPECIMEN_FACES:
        _label(group, f"... and {len(typeface.faces) - SPECIMEN_FACES} more faces", 0,
               HEADING_SIZE * (1 + SPECIMEN_FACES * 2.6), fill=GHOST)
    return group


def fonts_picture(fonts: Any) -> Any:
    """Each named size as a line of text in the family, then the monospace family."""
    group = _group()
    y = 0.0
    for name, size in fonts.sizes.items():
        y += float(size) * 1.3
        group.text(f"{name} {float(size):g}px", x=0, y=y, font_family=fonts.family, font_size=size, fill=OUTLINE)
    for name, weight in fonts.weights.items():
        y += LABEL_SIZE * 2
        group.text(f"{name} {weight}", x=0, y=y, font_family=fonts.family, font_size=LABEL_SIZE * 1.4,
                   font_weight=str(weight), fill=OUTLINE)
    y += LABEL_SIZE * 2
    group.text("monospace()", x=0, y=y, font_family=fonts.monospace, font_size=LABEL_SIZE * 1.4, fill=OUTLINE)
    return group


def definition_sample(definition: Any) -> Any:
    """*definition* (a filter, gradient, pattern or marker) in a ``<g>`` with a shape that uses it."""
    group = _group()
    group.add(definition)
    tag = definition.tag
    size = SAMPLE_SIZE
    if tag == "filter":
        group.rect(0, 0, size, size, fill="none")  # room for blurs and shadows outside the disc
        group.circle(size / 2, size / 2, size * 0.25, fill="steelblue", filter=definition)
        group.text("Aa", x=size / 2, y=size * 0.59, text_anchor="middle", font_family=PREVIEW_FONT,
                   font_size=size * 0.25, font_weight="bold", fill="white", filter=definition)
    elif tag == "marker":
        group.polyline([(0, size * 0.7), (size / 2, size * 0.3), (size, size * 0.7)], fill="none", stroke=OUTLINE,
                       stroke_width=STROKE * 2, marker_start=definition, marker_mid=definition, marker_end=definition)
    else:
        group.rect(0, 0, size * 1.5, size, fill=definition, stroke=GHOST, stroke_width=STROKE)
    return group


def registry_picture(registry: Any, *, names: list[str] | None = None, title: str | None = None,
                     limit: int | None = SHEET_LIMIT) -> Any:
    """A catalog sheet: each entry's name under a small sample of it (at most *limit* entries; None: all).

    *names* limits the sheet to some entries and *title* replaces the heading's kind name.
    """
    shown = len(names if names is not None else registry.list()) if limit is None else limit
    group = _group()
    names = list(registry.list()) if names is None else names
    _sheet_label(group, f"{title or registry.kind} ({len(names)})", 0, 0, size=HEADING_SIZE)
    for index, name in enumerate(names[:shown]):
        row, column = divmod(index, SHEET_COLUMNS)
        x, y = column * SHEET_CELL, HEADING_SIZE + row * SHEET_CELL
        cell = group.group()
        try:
            sample = _registry_sample(registry, name)
        except Exception:  # noqa: BLE001 - a preset that needs arguments still gets its name on the sheet
            sample = None
        box = getattr(sample, "visual_bbox", None) if sample is not None else None
        if registry.kind == "component" and (box is None or box.width <= 0 or box.height <= 0):
            _placeholder(cell, x, y)
        elif sample is not None:
            if box is not None and box.width > 0 and box.height > 0:
                wide = SHEET_CELL - 2 * SHEET_GAP if registry.kind in SHEET_CARD_KINDS else SHEET_SAMPLE
                scale = min(wide / box.width, SHEET_SAMPLE / box.height)
                if registry.kind in SHEET_CARD_KINDS:
                    scale = min(scale, 1.0)
                holder = cell.group()
                holder.add(sample)
                holder.matrix = _place(x + (SHEET_CELL - box.width * scale) / 2 - box.x * scale,
                                       y + (SHEET_SAMPLE - box.height * scale) / 2 - box.y * scale, scale)
        lines, size = fitted_lines(name, LABEL_SIZE * 0.9, SHEET_CELL - SHEET_GAP)
        for row, line in enumerate(lines):
            _sheet_label(cell, line, x + SHEET_CELL / 2, y + SHEET_SAMPLE + LABEL_SIZE * 1.3 + row * size * 1.15,
                         size=size, text_anchor="middle")
    if len(names) > shown:
        rows = math.ceil(shown / SHEET_COLUMNS)
        _label(group, f"... and {len(names) - shown} more", 0, HEADING_SIZE + rows * SHEET_CELL + LABEL_SIZE,
               fill=GHOST)
    return group


def fitted_lines(text: str, size: float, width: float) -> tuple[list[str], float]:
    """*text* set to fit *width* in the preview font: shrunk a little, else on two lines, else shortened with an ellipsis.

    Returns the lines and their font size, which never drops below ``SHEET_LABEL_MIN`` of *size*.
    """
    from ..ops._text_ops import text_width

    def measure(line: str, at: float) -> float:
        return text_width(line, font_family=PREVIEW_FONT, font_size=at)

    smallest = size * SHEET_LABEL_MIN
    full = measure(text, size)
    if full <= width:
        return [text], size
    if full * SHEET_LABEL_MIN <= width:
        return [text], size * width / full
    cuts = [index + 1 for index, char in enumerate(text[:-1]) if char in "-_. /"]
    lines = [text]
    if cuts:
        middle = min(cuts, key=lambda index: abs(index - len(text) / 2))
        lines = [text[:middle], text[middle:]]
    widest = max(measure(line, size) for line in lines)
    fitted = max(smallest, min(size, size * width / widest))
    return [_shortened(line, fitted, width, measure) for line in lines], fitted


def _shortened(line: str, size: float, width: float, measure: Any) -> str:
    """*line* cut at the end with an ellipsis until it fits *width* at *size*."""
    if measure(line, size) <= width:
        return line
    while len(line) > 1 and measure(line + ELLIPSIS, size) > width:
        line = line[:-1]
    return line.rstrip("-_. /") + ELLIPSIS


def _sheet_label(parent: Any, text: str, x: float, y: float, size: float, **properties: Any) -> Any:
    """A label in the theme's text color (dark ink without a theme), its font kept."""
    from ._roles import with_role

    label = _label(parent, text, x, y, size, **properties)
    label.attributes.pop("fill", None)
    return with_role(label, SHEET_TEXT, ("font_family", "font_size", "text_anchor"), {"fill": OUTLINE})


def shape_sample(entry: Any, **paint: Any) -> Any:
    """The registered shape *entry* drawn with its sample arguments in the sample square, or as ``entry(50, 50, 40)``."""
    from ._presets._samples import sample_of

    sample = sample_of(entry)
    if sample is None:
        return entry(SAMPLE_FRAME / 2, SAMPLE_FRAME / 2, SAMPLE_FRAME * SAMPLE_REACH, **paint)
    return entry(**sample, **paint)


def _placeholder(cell: Any, x: float, y: float) -> None:
    """The tile of a component without a working preview: a dashed frame saying how to add one."""
    inset = SHEET_SAMPLE * 0.1
    cell.rect(x + (SHEET_CELL - SHEET_SAMPLE) / 2 + inset, y + inset, SHEET_SAMPLE - 2 * inset, SHEET_SAMPLE - 2 * inset,
              fill="none", stroke=GHOST, stroke_width=STROKE, stroke_dasharray="3 2")
    for row, words in enumerate(("no preview:", "add preview=")):
        _label(cell, words, x + SHEET_CELL / 2, y + SHEET_SAMPLE / 2 + (row - 0.3) * LABEL_SIZE, size=LABEL_SIZE * 0.8,
               text_anchor="middle", fill=GHOST)


def _registry_sample(registry: Any, name: str) -> Any:
    """A small picture of one registry entry, or None when the kind has no picture."""
    from ..model.elements.shapes import Circle, Rect
    from ._presets._samples import sample_of

    kind = registry.kind
    entry = registry.get(name)
    if kind == "theme":
        return _theme_chip(entry)
    if kind in ("filter", "gradient", "pattern", "marker"):
        return definition_sample(entry())
    if kind == "effect":
        disc = Circle(SAMPLE_SIZE / 2, SAMPLE_SIZE / 2, SAMPLE_SIZE * 0.35, fill="steelblue")
        entry(disc)
        group = _group()
        group.add(disc)
        return group
    if kind == "shape":
        paint = ({"fill": "none", "stroke": OUTLINE, "stroke_width": STROKE * 2}
                 if getattr(entry, "__svgwriter_role__", None) in STROKED_ROLES else {"fill": "steelblue"})
        return shape_sample(entry, **paint)
    if kind == "animation":
        square = Rect(0, 0, SAMPLE_SIZE / 2, SAMPLE_SIZE / 2, fill="steelblue")
        square.animate.pipe(entry)
        group = _group()
        group.add(square)
        return group
    if kind == "path_effect":
        side = SAMPLE_SIZE * 0.7
        square = Rect((SAMPLE_SIZE - side) / 2, (SAMPLE_SIZE - side) / 2, side, side, fill="none", stroke=OUTLINE,
                      stroke_width=STROKE * 2)
        return square.path_effect(name, **(sample_of(entry) or {}))
    if kind == "size":
        return page_picture(entry)
    if kind == "colormap":
        return entry.__svgwriter__()
    if kind in ("shape3d", "material"):
        return entry().__svgwriter__()
    if kind == "renderer3d":
        return importlib.import_module(RENDERER_3D_LIBRARY)._preview(name)
    if kind == "component":
        return registry.preview(name)
    if kind == "icon":
        return registry.preview(name)
    if kind == "callout":
        from ..model.layout import Callout

        return Callout("Hi!", **{"shape": name, "stroke": OUTLINE, **(sample_of(entry) or {})})
    if kind == "profile":
        return _profile_card(entry)
    if kind == "font":
        group = _group()
        group.text("Aa", x=0, y=0, font_family=entry.svg_value(), font_size=HEADING_SIZE * 2, fill=OUTLINE)
        return group
    return None


def _profile_card(profile: Any) -> Any:
    """A card naming an ICC profile: its description, color space and class, and an RGB profile's gamma."""
    space = str(getattr(profile.color_space, "value", profile.color_space))
    kind = str(getattr(profile.device_class, "value", profile.device_class))
    width = SHEET_CELL - 2 * SHEET_GAP
    inner = width - CARD_TEXT
    from ..ops._text_ops import text_width

    def measure(line: str, at: float) -> float:
        return text_width(line, font_family=PREVIEW_FONT, font_size=at)

    lines = [_shortened(str(profile.description or space), CARD_TEXT, inner, measure), f"{space} {kind}"]
    if space == "RGB" and kind != "link":
        try:
            lines.append(f"gamma {profile.estimate_gamma():.2g}")
        except Exception:  # noqa: BLE001 - a profile without a single gamma just shows less
            pass
    group = _group()
    group.rect(0, 0, width, CARD_TEXT * (1.3 * len(lines) + 1), rx=CARD_TEXT / 2, fill="none", stroke=OUTLINE,
               stroke_width=STROKE)
    for row, text in enumerate(lines):
        _label(group, _shortened(text, CARD_TEXT, inner, measure), CARD_TEXT / 2, CARD_TEXT * (1.3 * row + 1.6),
               size=CARD_TEXT)
    return group


def _theme_chip(theme: Any) -> Any:
    """A small card in the theme's background with a dot of each accent color."""
    palette = theme.palette
    group = _group()
    group.rect(0, 0, CHIP * len(STRIP), CHIP * 2, rx=CHIP / 4, fill=palette.background.hex, stroke=palette.border.hex,
               stroke_width=STROKE)
    group.rect(CHIP / 2, CHIP / 4, CHIP * (len(STRIP) - 1), CHIP / 2, fill=palette.surface.hex)
    for index, name in enumerate(STRIP):
        group.circle(CHIP * (index + 0.5), CHIP * 1.4, CHIP * 0.35, fill=palette[name].hex)
    return group
