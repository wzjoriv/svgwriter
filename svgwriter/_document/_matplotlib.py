"""
Documents drawn onto matplotlib axes and figures as native artists (the ``matplotlib`` converter's ``draw_on``).
"""

from __future__ import annotations

import math
import sys
from typing import TYPE_CHECKING, Any

import numpy as np

from .._internal._platform import missing
from ._constants import (
    CLOSEPOLY,
    CURVE4,
    EFFECT_DPI,
    EFFECT_PIXELS,
    LINETO,
    MATPLOTLIB_CAPS,
    MATPLOTLIB_FONTS,
    MATPLOTLIB_JOINS,
    MOVETO,
    PAINTS,
    POINTS_PER_INCH,
)

if TYPE_CHECKING:
    from .._internal._flat._flatten import Item
    from ..document import Document
    from ..model.elements.core import Element
    from ..model.elements.structure import Image
    from ..model.pathdata.data import PathData
    from ..model.transform.matrix import Matrix

__all__ = ["draw_matplotlib", "is_target"]


def is_target(target: object) -> bool:
    """Whether *target* is matplotlib axes, a figure or a subfigure (without importing matplotlib)."""
    axes, figure = sys.modules.get("matplotlib.axes"), sys.modules.get("matplotlib.figure")
    return bool((axes is not None and isinstance(target, axes.Axes))
                or (figure is not None and isinstance(target, figure.FigureBase)))


def _codes(data: Any) -> tuple[np.ndarray, np.ndarray]:
    """Vertices and matplotlib path codes for path data (curves as cubic Béziers)."""
    from ..model.pathdata.commands import ClosePath, CurveTo, LineTo, MoveTo, QuadTo
    from ..ops import from_skia, to_skia

    vertices: list[tuple[float, float]] = []
    codes: list[int] = []
    start = here = (0.0, 0.0)
    for command in from_skia(to_skia(data)):
        if isinstance(command, MoveTo):
            start = here = (command.x, command.y)
            vertices.append(here)
            codes.append(MOVETO)
        elif isinstance(command, LineTo):
            here = (command.x, command.y)
            vertices.append(here)
            codes.append(LINETO)
        elif isinstance(command, QuadTo):
            q, end = (command.x1, command.y1), (command.x, command.y)
            vertices += [(here[0] + 2 / 3 * (q[0] - here[0]), here[1] + 2 / 3 * (q[1] - here[1])),
                         (end[0] + 2 / 3 * (q[0] - end[0]), end[1] + 2 / 3 * (q[1] - end[1])), end]
            codes += [CURVE4] * 3
            here = end
        elif isinstance(command, CurveTo):
            here = (command.x, command.y)
            vertices += [(command.x1, command.y1), (command.x2, command.y2), here]
            codes += [CURVE4] * 3
        elif isinstance(command, ClosePath):
            vertices.append(start)
            codes.append(CLOSEPOLY)
            here = start
    return np.array(vertices, dtype=float).reshape(-1, 2), np.array(codes, dtype=np.uint8)


def _mpl_path(data: PathData) -> Any:
    from matplotlib.path import Path as MplPath

    vertices, codes = _codes(data)
    return MplPath(vertices, codes) if len(codes) else None


def _box(figure: Any) -> Any:
    """Axes over the whole of *figure* whose data coordinates are figure fractions, never added to it.

    They only place the drawing; the artists end up on the figure itself.
    """
    from matplotlib.axes import Axes

    ax = Axes(figure, (0, 0, 1, 1))
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    return ax


def _placement(ax: Any, width: float, height: float, extent: tuple[float, float, float, float] | None,
               keep_aspect: bool) -> tuple[Matrix, float]:
    """The matrix from the page to data coordinates and the points per page unit, for *extent* on *ax*."""
    from ..model.transform.matrix import Matrix

    (xlow, xhigh), (ylow, yhigh) = ax.get_xlim(), ax.get_ylim()
    left, right, bottom, top = extent if extent is not None else (xlow, xhigh, ylow, yhigh)
    x_points = ax.bbox.width / ax.figure.dpi * POINTS_PER_INCH / (abs(xhigh - xlow) or 1.0)
    aspect = ax.get_aspect()
    if isinstance(aspect, (int, float)):
        ratio = float(aspect)  # screen size of a y data unit over an x data unit
    else:
        ratio = (ax.bbox.height / (abs(yhigh - ylow) or 1.0)) / (ax.bbox.width / (abs(xhigh - xlow) or 1.0))
    across, up = right - left, top - bottom
    if keep_aspect and width and height and ratio:
        scale = min(abs(across) / width, abs(up) * ratio / height)  # x data units per page unit
        middle_x, middle_y = (left + right) / 2, (bottom + top) / 2
        across = math.copysign(scale * width, across or 1.0)
        up = math.copysign(scale * height / ratio, up or 1.0)
        left, top = middle_x - across / 2, middle_y + up / 2
    x_scale, y_scale = across / (width or 1.0), -up / (height or 1.0)
    return Matrix(x_scale, 0, 0, y_scale, left, top), abs(x_scale) * x_points


def _top(element: Element) -> Element:
    while element.parent is not None:
        element = element.parent
    return element


def _unclipped(item: Item, view: Matrix) -> Item:
    """*item* with its outline before its own clip (flattening bakes it in, which would stroke the clip's edge)."""
    from dataclasses import replace

    from .._internal._render._layers import ancestry

    source = item.source
    if source is None or source.attributes.get("clip-path") is None or not hasattr(source, "local_outline"):
        return item
    return replace(item, data=source.local_outline().transformed(view @ ancestry(source, _top(source))[0]))


def _clip(source: Element | None, page_to_data: Matrix) -> PathData | None:
    """The clip region of *source* and its ancestors, intersected, in data coordinates; None when unclipped.

    *page_to_data* maps the root ``<svg>``'s user space (``viewBox`` included) to data coordinates.
    """
    from .._internal._render._layers import ancestry
    from .._internal._tree import clip_outline
    from ..ops import intersection

    if source is None:
        return None
    top = _top(source)
    region = None
    node: Element | None = source
    while node is not None:
        try:
            outline = clip_outline(node) if node.attributes.get("clip-path") is not None else None
        except TypeError:
            outline = None
        if outline is not None:
            placed = outline.transformed(page_to_data @ ancestry(node, top)[0])
            region = placed if region is None else intersection(region, placed)
        node = node.parent
    return region


def _clipped(artist: Any, region: PathData | None, ax: Any) -> None:
    from matplotlib.patches import PathPatch

    if region is None:
        return
    path = _mpl_path(region)
    if path is None:  # clipped away entirely
        artist.set_visible(False)
        return
    artist.set_clip_path(PathPatch(path, transform=ax.transData))
    artist.set_clip_on(True)
    if type(artist).__name__ == "Text" and not artist.get_path_effects():
        from matplotlib import patheffects

        # raster backends clip glyph images to rectangles only; drawn as paths, text follows the clip path
        artist.set_path_effects([patheffects.Normal()])


def _patch(item: Item, path: Any, points: float, zorder: float, *, fill: bool = True, stroke: bool = True) -> Any:
    from matplotlib.patches import PathPatch

    stroked = stroke and item.stroke is not None and item.stroke_width > 0
    face = (*item.fill.rgb, item.fill_opacity) if fill and item.fill is not None else "none"
    edge = (*item.stroke.rgb, item.stroke_opacity) if stroked and item.stroke is not None else "none"
    patch = PathPatch(path, facecolor=face, edgecolor=edge, linewidth=item.stroke_width * points if stroked else 0,
                      capstyle=MATPLOTLIB_CAPS.get(item.linecap, "butt"),
                      joinstyle=MATPLOTLIB_JOINS.get(item.linejoin, "miter"), zorder=zorder)
    if stroked and item.dashes and any(item.dashes):
        dashes = item.dashes * (2 if len(item.dashes) % 2 else 1)
        width = item.stroke_width * points or 1.0
        # matplotlib scales dash patterns by the line width; hand it lengths in line widths
        patch.set_linestyle((item.dash_offset * points / width, [d * points / width for d in dashes]))
    return patch


def _served(source: Element | None) -> frozenset[str]:
    """Which of ``fill`` and ``stroke`` *source* paints with a gradient or pattern."""
    from ..model.attributes.cascade import computed

    if source is None:
        return frozenset()
    return frozenset(name for name in PAINTS
                     if "url(" in str(computed(source, name, "black" if name == "fill" else "none", [])))


def _pixels(pixels: np.ndarray, matrix: Matrix, to_data: Matrix, zorder: float, ax: Any, alpha: float = 1.0,
            interpolation: str = "antialiased") -> Any:
    """An image artist for *pixels* placed by *matrix* (pixel grid to page)."""
    from matplotlib.image import AxesImage
    from matplotlib.transforms import Affine2D

    rows, columns = pixels.shape[:2]
    placed = to_data @ matrix
    artist = AxesImage(ax, interpolation=interpolation, origin="upper", extent=(0, columns, rows, 0), zorder=zorder)
    artist.set_data(pixels)
    if alpha < 1:
        artist.set_alpha(alpha)
    artist.set_transform(Affine2D(np.array([[placed.a, placed.c, placed.e], [placed.b, placed.d, placed.f],
                                            [0, 0, 1]])) + ax.transData)
    return artist


def _paint_picture(source: Element, parts: frozenset[str], page: Matrix, resolution: float, to_data: Matrix,
                   zorder: float, ax: Any) -> Any | None:
    """The gradient or pattern *parts* (``fill``, ``stroke``) of *source* as the renderer paints them.

    *page* maps *source*'s parent coordinates to the page and *resolution* is pixels per page unit.
    """
    from .._internal._render._layers import ancestry
    from ..model.transform.matrix import Matrix

    hidden = {name: source.attributes.get(name) for name in PAINTS if name not in parts}
    for name in hidden:
        source.attributes[name] = "none"
    try:
        box = source.visual_bbox  # type: ignore[attr-defined]
        if box is None or box.width <= 0 or box.height <= 0:
            return None
        stretch = math.sqrt(abs(page.determinant)) or 1.0
        scale = min(resolution * stretch, EFFECT_PIXELS / max(box.width, box.height))
        pixels = source.rasterize(scale=scale)  # type: ignore[attr-defined]
    finally:
        for name, value in hidden.items():
            if value is None:
                source.attributes.pop(name, None)
            else:
                source.attributes[name] = value
    rows, columns = pixels.shape[:2]
    grid = Matrix.translate(box.x, box.y) @ Matrix.scale(box.width / columns, box.height / rows)
    alpha = ancestry(source.parent, _top(source))[1] if source.parent is not None else 1.0
    return _pixels(pixels, page @ grid, to_data, zorder, ax, alpha)


def _shape(item: Item, view: Matrix, resolution: float, to_data: Matrix, points: float, zorder: float,
           ax: Any) -> list[Any]:
    """Artists for one painted path: vector fill and stroke, with gradient and pattern parts as pictures."""
    from .._internal._render._layers import ancestry
    from ..model.transform.matrix import IDENTITY

    source = item.source
    parts = _served(source)
    path = _mpl_path(item.data.transformed(to_data))
    if not parts or source is None:
        return [] if path is None else [_patch(item, path, points, zorder)]
    parent = ancestry(source.parent, _top(source))[0] if source.parent is not None else IDENTITY
    picture = _paint_picture(source, parts, view @ parent, resolution, to_data, zorder, ax)
    pictured = [] if picture is None else [picture]
    if path is None or parts == frozenset(PAINTS):
        return pictured
    if "fill" in parts:  # SVG paints the fill first
        stroked = item.stroke is not None and item.stroke_width > 0
        return [*pictured, _patch(item, path, points, zorder, fill=False)] if stroked else pictured
    return ([_patch(item, path, points, zorder, stroke=False)] if item.fill is not None else []) + pictured


def _picture(image: Image, matrix: Matrix, to_data: Matrix, zorder: float, ax: Any) -> Any:
    """An ``<image>`` as an artist, smoothed when enlarged unless its ``image-rendering`` keeps pixels sharp."""
    from ..model.attributes.cascade import computed
    from ..ops._constants import NEAREST_RENDERING

    sharp = str(computed(image, "image-rendering", "auto", [])) in NEAREST_RENDERING
    return _pixels(image.rgba(), matrix, to_data, zorder, ax, interpolation="nearest" if sharp else "bilinear")


def _drawable_text(text: Any) -> bool:
    """Whether matplotlib can draw *text* as real text that looks like the renderer's.

    It can when the renderer itself would write real glyphs (plain colours, no decoration or effect)
    and no character needs a shaper or is a colour glyph; other text is drawn as outlines.
    """
    from .._internal._render._rendering import native_text
    from .._internal._typography._shaping import needs_shaping

    if not native_text(text):
        return False
    boxes = text.layout()
    return not any(box.color is not None for box in boxes) and not needs_shaping("".join(box.char for box in boxes))


_FONT_FILES: dict[int, str] = {}


def _font_file(font: Any) -> str:
    """A font file holding the face of the skia *font* (variable faces instanced at their position), for matplotlib.

    Files are named by the face's content in the user cache, so each face is written once.
    """
    from .._internal._platform import cache_dir
    from .._internal._typography._font_match import axis_tag, font_digest, static_font, static_fonts
    from .._internal._typography._sfnt import font_format, sfnt_bytes

    key = font.getTypeface().uniqueID()
    if key not in _FONT_FILES:
        with static_fonts():
            typeface = static_font(font).getTypeface()
        tags = [str(axis_tag(tag)) for tag in typeface.getTableTags()]
        suffix = ".otf" if font_format(tags) == "opentype" else ".ttf"
        path = cache_dir() / MATPLOTLIB_FONTS / f"{font_digest(typeface)}{suffix}"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".part")
            temporary.write_bytes(sfnt_bytes(typeface))
            temporary.replace(path)
        _FONT_FILES[key] = str(path)
    return _FONT_FILES[key]


def _text(run: Any, to_data: Matrix, points: float, zorder: float, ax: Any) -> Any:
    """*run* as a matplotlib text in the renderer's font, started where the renderer starts it."""
    from matplotlib import patheffects
    from matplotlib.font_manager import FontProperties
    from matplotlib.text import Text

    matrix = to_data @ run.matrix
    stretch = math.sqrt(abs(run.matrix.determinant))
    x, y = matrix.map((0.0, 0.0))
    start, along = ax.transData.transform([matrix.map((0.0, 0.0)), matrix.map((1.0, 0.0))])
    angle = math.degrees(math.atan2(along[1] - start[1], along[0] - start[0]))
    size = run.size * stretch * points
    font = FontProperties(fname=_font_file(run.font), size=size) if run.font is not None else FontProperties(size=size)
    fill = (*run.fill.rgb, run.opacity) if run.fill is not None else (0.0, 0.0, 0.0, 0.0)
    text = Text(x, y, run.text, color=fill, fontproperties=font, horizontalalignment="left",
                verticalalignment="baseline", rotation=angle % 360, rotation_mode="anchor", zorder=zorder)
    if run.stroke is not None and run.stroke_width > 0:  # SVG paints the stroke over the fill
        text.set_path_effects([patheffects.Normal(), patheffects.Stroke(
            linewidth=run.stroke_width * stretch * points, foreground=(*run.stroke.rgb, run.stroke_opacity))])
    return text


def figure_of(document: Document, **options: Any) -> Any:
    """A new figure sized to *document* with the drawing on the figure itself (no axes), made by :func:`draw_matplotlib`.

    A document with a physical size (``mm``, ``in``, ...) keeps it in inches; otherwise user units are 100 per inch.
    """
    try:
        from matplotlib.figure import Figure
    except ImportError as error:
        raise missing("matplotlib", "doc.to('matplotlib')") from error

    from ..model.units import Length, Unit
    from ..ops._render import page_size

    width, height = page_size(document)
    root = document.root
    units = [Length.from_string(root.get(name)).unit if root.get(name) is not None else Unit.NONE
             for name in ("width", "height")]
    physical = all(unit not in (Unit.NONE, Unit.PX, Unit.PERCENT) for unit in units)
    per_inch = 96.0 if physical else 100.0
    figure = Figure(figsize=(width / per_inch, height / per_inch))
    draw_matplotlib(document, figure, extent=(0, 1, 0, 1), **options)
    return figure


def draw_matplotlib(document: Document, target: Any, *, extent: tuple[float, float, float, float] | None = None,
                    keep_aspect: bool = True, zorder: float = 3, fallback: str = "image",
                    dpi: float = EFFECT_DPI) -> list[Any]:
    """Draw *document* onto matplotlib axes or a figure as native artists (see :meth:`Document.draw_on`).

    Returns the artists in paint order.
    """
    try:
        from matplotlib.axes import Axes
    except ImportError as error:
        raise missing("matplotlib", "drawing into matplotlib") from error

    from .._internal._flat._flatten import flatten
    from .._internal._flat._text_runs import TextRun
    from .._internal._losses import reporting
    from .._internal._render._rendering import view_matrix
    from ..ops._render import page_size

    if fallback not in ("image", "drop"):
        raise ValueError(f"fallback is 'image' or 'drop', not {fallback!r}")
    if extent is not None and len(extent) != 4:
        raise TypeError(f"extent is (left, right, bottom, top), not {extent!r}")
    ax = target if isinstance(target, Axes) else _box(target)
    width, height = page_size(document)
    if extent is not None and target is ax:  # let autoscaling take the extent in first: sizes in points follow it
        ax.update_datalim([(extent[0], extent[2]), (extent[1], extent[3])])
        ax.autoscale_view()
    to_data, points = _placement(ax, width, height, extent, keep_aspect)
    with document._prepared():
        view = view_matrix(document, width, height)
    artists: list[Any] = []
    with reporting("drawing onto matplotlib"):
        resolution = min(points * dpi / POINTS_PER_INCH, EFFECT_PIXELS / max(width, height, 1.0))
        scene = flatten(document, handled=frozenset({"image"}), keep_text=_drawable_text, patterns=False,
                        effect_scale=resolution if fallback == "image" else None)
        for entry in scene.painted_with_text():
            if isinstance(entry, TextRun):
                drawn = [_text(entry, to_data, points, zorder, ax)]
                source = entry.source
            elif isinstance(entry, tuple):
                image, matrix = entry
                drawn = [_picture(image, matrix, to_data, zorder, ax)]
                source: Element | None = image
            else:
                source = entry.source
                drawn = _shape(_unclipped(entry, view), view, resolution, to_data, points, zorder, ax)
            region = _clip(source, to_data @ view) if drawn else None
            for artist in drawn:
                _clipped(artist, region, ax)
            artists += drawn
    for artist in artists:
        # one list for every kind: matplotlib draws equal zorders in list order, and images kept apart
        # (add_image) would all be drawn after the shapes
        ax.add_artist(artist)
        artist.set_clip_box(ax.bbox)
        if ax is not target:  # a figure: the artists live on it directly
            artist.remove()
            target.add_artist(artist)
    return artists
