"""
Documents drawn onto matplotlib axes and figures as native artists (the ``matplotlib`` converter's ``draw_on``).
"""

from __future__ import annotations

import math
import sys
from typing import TYPE_CHECKING, Any, Literal

import numpy as np

from .._internal._platform import missing
from ._constants import (
    CLOSEPOLY,
    CURVE4,
    EFFECT_DPI,
    EFFECT_PIXELS,
    GRADIENT_PIXELS,
    LINETO,
    MATPLOTLIB_CAPS,
    MATPLOTLIB_JOINS,
    MOVETO,
    POINTS_PER_INCH,
)

if TYPE_CHECKING:
    from .._internal._flat._flatten import Item
    from .._internal._flat._paints import Shading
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


def _overlay(figure: Any) -> Any:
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


def _gradient(shading: Shading, box: Any, opacity: float) -> tuple[np.ndarray, tuple[float, float, float, float]]:
    """RGBA pixels of *shading* over the page box *box* and that box as ``(left, right, bottom, top)``."""
    columns = max(2, min(GRADIENT_PIXELS, math.ceil(GRADIENT_PIXELS * box.width / max(box.width, box.height, 1e-9))))
    rows = max(2, min(GRADIENT_PIXELS, math.ceil(GRADIENT_PIXELS * box.height / max(box.width, box.height, 1e-9))))
    xs = box.x + (np.arange(columns) + 0.5) * box.width / columns
    ys = box.y + (np.arange(rows) + 0.5) * box.height / rows
    grid = np.stack(np.meshgrid(xs, ys), axis=-1).reshape(-1, 2)
    local = shading.matrix.inverse().map(grid)
    gx, gy = local[:, 0], local[:, 1]
    if shading.kind == "axial":
        x1, y1, x2, y2 = shading.coords
        dx, dy = x2 - x1, y2 - y1
        t = ((gx - x1) * dx + (gy - y1) * dy) / ((dx * dx + dy * dy) or 1.0)
    else:
        _, _, _, cx, cy, r = shading.coords
        t = np.hypot(gx - cx, gy - cy) / (r or 1.0)
    t = np.clip(t, 0.0, 1.0)
    offsets = np.maximum.accumulate([offset for offset, _ in shading.stops])
    pixels = np.empty((len(t), 4))
    for channel in range(3):
        pixels[:, channel] = np.interp(t, offsets, [color.rgb[channel] for _, color in shading.stops])
    pixels[:, 3] = opacity
    return pixels.reshape(rows, columns, 4), (box.x, box.x + box.width, box.y + box.height, box.y)


def _patch(item: Item, path: Any, points: float, zorder: float, fill: bool) -> Any:
    from matplotlib.patches import PathPatch

    stroked = item.stroke is not None and item.stroke_width > 0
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


def _images(item: Item, to_data: Matrix, points: float, zorder: float, ax: Any) -> list[Any]:
    """A gradient fill as a small image clipped to the shape, then its stroke."""
    from matplotlib.image import AxesImage
    from matplotlib.patches import PathPatch

    artists: list[Any] = []
    box = item.data.bbox
    if box is not None and box.width > 0 and box.height > 0 and item.shading is not None:
        pixels, (left, right, bottom, top) = _gradient(item.shading, box, item.fill_opacity)
        (x0, y0), (x1, y1) = to_data.map((left, bottom)), to_data.map((right, top))
        image = AxesImage(ax, interpolation="bilinear", origin="upper", extent=(x0, x1, y0, y1), zorder=zorder)
        image.set_data(pixels)
        path = _mpl_path(item.data.transformed(to_data))
        if path is not None:
            image.set_clip_path(PathPatch(path, transform=ax.transData))
        artists.append(image)
    path = _mpl_path(item.data.transformed(to_data))
    if path is not None and item.stroke is not None and item.stroke_width > 0:
        artists.append(_patch(item, path, points, zorder, fill=False))
    return artists


def _picture(image: Image, matrix: Matrix, to_data: Matrix, zorder: float, ax: Any) -> Any:
    from matplotlib.image import AxesImage
    from matplotlib.transforms import Affine2D

    pixels = image.rgba()
    rows, columns = pixels.shape[:2]
    placed = to_data @ matrix
    artist = AxesImage(ax, interpolation="none", origin="upper", extent=(0, columns, rows, 0), zorder=zorder)
    artist.set_data(pixels)
    artist.set_transform(Affine2D(np.array([[placed.a, placed.c, placed.e], [placed.b, placed.d, placed.f],
                                            [0, 0, 1]])) + ax.transData)
    return artist


def _families(family: str) -> list[str]:
    return [name.strip().strip("'\"") for name in family.split(",") if name.strip()] or ["sans-serif"]


def _text(run: Any, to_data: Matrix, points: float, zorder: float, ax: Any) -> Any:
    from matplotlib.text import Text

    from ..model.attributes.cascade import computed

    matrix = to_data @ run.matrix
    stretch = math.sqrt(abs(run.matrix.determinant))
    anchor = str(computed(run.source, "text-anchor", "start")) if run.source is not None else "start"
    shift = {"middle": 0.5, "end": 1.0}.get(anchor, 0.0)
    align: Literal["left", "center", "right"] = "center" if anchor == "middle" else "right" if anchor == "end" else "left"
    x, y = matrix.map((run.width * shift, 0.0))
    start, along = ax.transData.transform([matrix.map((0.0, 0.0)), matrix.map((1.0, 0.0))])
    angle = math.degrees(math.atan2(along[1] - start[1], along[0] - start[0]))
    color = (*run.fill.rgb, run.opacity)
    return Text(x, y, run.text, color=color, fontsize=run.size * stretch * points, family=_families(run.family),
                fontweight="bold" if run.bold else "normal", fontstyle="italic" if run.italic else "normal",
                horizontalalignment=align, verticalalignment="baseline", rotation=angle % 360,
                rotation_mode="anchor", zorder=zorder)


def figure_of(document: Document, **options: Any) -> Any:
    """A new figure sized to *document* with the drawing on the figure itself (no axes), made by :func:`draw_matplotlib`.

    A document with a physical size (``mm``, ``in``, ...) keeps it in inches; otherwise user units are 100 per inch.
    """
    try:
        from matplotlib.figure import Figure
    except ImportError as error:
        raise missing("matplotlib", "doc.to('matplotlib')") from error

    from ..model.units import Length, Unit
    from ..ops.render import page_size

    width, height = page_size(document)
    root = document.root
    units = [Length.parse(root.get(name)).unit if root.get(name) is not None else Unit.NONE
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
    from .._internal._losses import lost, reporting
    from .._internal._render._rendering import view_matrix
    from ..ops.render import page_size

    if fallback not in ("image", "drop"):
        raise ValueError(f"fallback is 'image' or 'drop', not {fallback!r}")
    if extent is not None and len(extent) != 4:
        raise TypeError(f"extent is (left, right, bottom, top), not {extent!r}")
    ax = target if isinstance(target, Axes) else _overlay(target)
    width, height = page_size(document)
    if extent is not None and target is ax:  # let autoscaling take the extent in first: sizes in points follow it
        ax.update_datalim([(extent[0], extent[2]), (extent[1], extent[3])])
        ax.autoscale_view()
    to_data, points = _placement(ax, width, height, extent, keep_aspect)
    with document._prepared():
        view = view_matrix(document, width, height)
    artists: list[Any] = []
    with reporting("drawing onto matplotlib"):
        scene = flatten(document, handled=frozenset({"image"}), text=True,
                        effect_scale=min(points * dpi / POINTS_PER_INCH, EFFECT_PIXELS / max(width, height, 1.0))
                        if fallback == "image" else None)
        for entry in scene.painted():
            if isinstance(entry, tuple):
                image, matrix = entry
                drawn = [_picture(image, matrix, to_data, zorder, ax)]
                source: Element | None = image
            else:
                source = entry.source
                entry = _unclipped(entry, view)
                if entry.shading is not None:
                    drawn = _images(entry, to_data, points, zorder, ax)
                else:
                    path = _mpl_path(entry.data.transformed(to_data))
                    drawn = [] if path is None else [_patch(entry, path, points, zorder, fill=True)]
            region = _clip(source, to_data @ view) if drawn else None
            for artist in drawn:
                _clipped(artist, region, ax)
            artists += drawn
        unfilled = 0
        for run in scene.texts:
            if run.fill is None:
                unfilled += 1
                continue
            text = _text(run, to_data, points, zorder, ax)
            _clipped(text, _clip(run.source, to_data @ view), ax)
            artists.append(text)
        lost("unfilled text skipped", "unfilled texts skipped", unfilled)
    for artist in artists:
        if type(artist).__name__ == "AxesImage":
            ax.add_image(artist)
        else:
            ax.add_artist(artist)
        artist.set_clip_box(ax.bbox)
        if ax is not target:  # a figure: the artists live on it directly
            artist.remove()
            target.add_artist(artist)
    return artists
