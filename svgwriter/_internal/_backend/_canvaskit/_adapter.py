"""
The few CanvasKit calls the wrapper makes, on plain Python data, so a stand-in can replace CanvasKit in tests.

Paths cross as CanvasKit's flat command lists (``[verb, x, y, ...]``, see :data:`VERB_SIZES`) plus a fill type,
0 for winding and 1 for even-odd. Everything else about paths lives on the Python side.

Drawing goes to CanvasKit as it happens, on handles the adapter makes (surfaces, canvases, recorders, pictures).
Paths, paints and images cross as the Python objects, so the adapter can keep what it made from each: a path by
its change counter, a paint by its :class:`PaintSpec`, an image for as long as it lives. Pixels cross as
``uint8`` RGBA arrays of shape ``(rows, columns, 4)``.

Text crosses as font bytes once per face (the adapter hands back a typeface handle), and as a :class:`FontSpec`
for the glyph ids, advances, bounds, metrics and glyph drawing CanvasKit computes; outlines and tables are read
in Python.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final, NamedTuple, Protocol

if TYPE_CHECKING:
    import numpy as np

__all__ = [
    "CLOSE",
    "CONIC",
    "CUBIC",
    "LINE",
    "MOVE",
    "QUAD",
    "VERB_SIZES",
    "Adapter",
    "Commands",
    "Contour",
    "FilterSpec",
    "FontSpec",
    "Metrics",
    "PaintSpec",
    "ShaderSpec",
    "Shape",
]

MOVE: Final = 0
LINE: Final = 1
QUAD: Final = 2
CONIC: Final = 3
CUBIC: Final = 4
CLOSE: Final = 5
VERB_SIZES: Final = {MOVE: 2, LINE: 2, QUAD: 4, CONIC: 5, CUBIC: 6, CLOSE: 0}
"""How many numbers follow each verb in a command list; a conic's weight comes last."""

Commands = list[float]
Shape = tuple[Commands, int]
"""A path's commands and its fill type."""
ShaderSpec = tuple[Any, ...]
"""``("linear", (x0, y0, x1, y1), colors, positions, tile, matrix)``, ``("radial", (cx, cy, r), ...)``,
``("conical", (x0, y0, r0, x1, y1, r1), ...)`` with colors as RGBA float tuples and matrix as 9 numbers or None,
``("image", image, tile_x, tile_y, nearest, matrix)``; tiles in ``TileMode`` order; or
``("noise", "turbulence" | "fractal", frequency_x, frequency_y, octaves, seed, tile_width, tile_height)``."""
FilterSpec = tuple[Any, ...]
"""``("matrix", 20 numbers)``, ``("srgb_to_linear",)``, ``("linear_to_srgb",)``, ``("luma",)``,
``("blend", rgba, mode)`` or ``("compose", outer, inner)``; modes in ``BlendMode`` order. ``("table", tables)`` and
``("transfer", functions)`` only run in image filter graphs, in numpy."""


class FontSpec(NamedTuple):
    """A font as plain values: its ``Typeface`` (whose ``_handle`` the adapter made), size, scale and skew."""

    typeface: Any
    size: float
    scale_x: float
    skew_x: float


class Metrics(NamedTuple):
    """A font's vertical metrics at its size, as CanvasKit reports them; absent lines are None."""

    ascent: float
    descent: float
    leading: float
    bounds: tuple[float, float, float, float] | None
    underline: tuple[float, float] | None
    strikeout: tuple[float, float] | None


class PaintSpec(NamedTuple):
    """Everything a paint sets, as plain values; styles, caps and joins in ``Paint`` order."""

    color: tuple[float, float, float, float]
    antialias: bool
    style: int
    width: float
    cap: int
    join: int
    miter: float
    blend: int
    shader: ShaderSpec | None
    color_filter: FilterSpec | None


class Contour(Protocol):
    """One measured contour of a path."""

    def length(self) -> float:
        """The contour's length."""
        ...

    def is_closed(self) -> bool:
        """Whether the contour ends with a close."""
        ...

    def pos_tan(self, distance: float) -> tuple[float, float, float, float]:
        """The point and unit tangent at *distance*, clamped to the contour."""
        ...

    def segment(self, start: float, stop: float) -> Commands:
        """The piece from *start* to *stop*, starting with a move."""
        ...


class Adapter(Protocol):
    """The CanvasKit operations the wrapper delegates."""

    def arc(self, start: tuple[float, float], rx: float, ry: float, rotation: float, large: bool, sweep: bool,
            end: tuple[float, float]) -> Commands:
        """The commands an SVG arc from *start* to *end* adds after the current point."""
        ...

    def combine(self, first: Shape, second: Shape, operation: int) -> Shape | None:
        """The boolean *operation* (in ``PathOp`` order) of two shapes, or None when it fails."""
        ...

    def simplify(self, shape: Shape) -> Shape | None:
        """The shape as non-overlapping contours, or None when it fails."""
        ...

    def as_winding(self, shape: Shape) -> Shape | None:
        """The shape rewritten to fill the same area with the winding rule, or None when it fails."""
        ...

    def tight_bounds(self, shape: Shape) -> tuple[float, float, float, float]:
        """The left, top, right and bottom of the curves themselves."""
        ...

    def contains(self, shape: Shape, x: float, y: float) -> bool:
        """Whether ``(x, y)`` is filled."""
        ...

    def stroke(self, shape: Shape, width: float, cap: int, join: int, miter: float,
               precision: float) -> Commands | None:
        """The outline a stroke paints (caps and joins in ``Paint`` order), or None when it fails."""
        ...

    def contours(self, shape: Shape, force_closed: bool, precision: float) -> list[Contour]:
        """The contours with a length, in order."""
        ...

    def make_surface(self, width: int, height: int) -> Any:
        """A transparent raster surface."""
        ...

    def surface_canvas(self, surface: Any) -> Any:
        """The canvas drawing onto *surface*."""
        ...

    def snapshot(self, surface: Any, width: int, height: int) -> np.ndarray:
        """The surface's premultiplied pixels."""
        ...

    def record(self, bounds: tuple[float, float, float, float]) -> tuple[Any, Any]:
        """A picture recorder and the canvas recording into it."""
        ...

    def finish(self, recorder: Any) -> Any:
        """The picture *recorder* holds, releasing the recorder."""
        ...

    def release(self, handle: Any) -> None:
        """Free a surface or picture."""
        ...

    def save(self, canvas: Any) -> None:
        """Push the matrix and clip."""
        ...

    def save_layer(self, canvas: Any, paint: PaintSpec | None, bounds: tuple[float, float, float, float] | None,
                   ) -> None:
        """Push a layer composited with *paint* on restore."""
        ...

    def restore(self, canvas: Any) -> None:
        """Pop the last save or layer."""
        ...

    def concat(self, canvas: Any, matrix: tuple[float, ...]) -> None:
        """Apply the 9 row-major numbers of *matrix* before the current matrix."""
        ...

    def clip_path(self, canvas: Any, path: Any, intersect: bool, antialias: bool) -> None:
        """Clip to (or away from, unless *intersect*) the area of the ``Path`` *path*."""
        ...

    def clip_rect(self, canvas: Any, rect: tuple[float, float, float, float], intersect: bool,
                  antialias: bool) -> None:
        """Clip to (or away from) the left, top, right and bottom of *rect*."""
        ...

    def clear(self, canvas: Any, color: tuple[float, float, float, float]) -> None:
        """Replace every pixel in the clip with the straight RGBA *color*."""
        ...

    def draw_paint(self, canvas: Any, paint: PaintSpec) -> None:
        """Fill the clip with *paint*."""
        ...

    def draw_path(self, canvas: Any, path: Any, paint: PaintSpec) -> None:
        """Draw the ``Path`` *path*."""
        ...

    def draw_rect(self, canvas: Any, rect: tuple[float, float, float, float], paint: PaintSpec) -> None:
        """Draw a rectangle given by its edges."""
        ...

    def draw_image(self, canvas: Any, image: Any, x: float, y: float, nearest: bool,
                   paint: PaintSpec | None) -> None:
        """Draw the ``Image`` *image* with its top left at ``(x, y)``."""
        ...

    def draw_picture(self, canvas: Any, picture: Any) -> None:
        """Play *picture* back."""
        ...

    def encode(self, pixels: np.ndarray, premultiplied: bool, format: str, quality: int) -> bytes | None:
        """*pixels* as ``"png"``, ``"jpeg"`` or ``"webp"`` bytes, or None when encoding fails."""
        ...

    def decode(self, data: bytes, srgb: bool) -> np.ndarray | None:
        """Straight RGBA pixels of an encoded image (converted to sRGB when *srgb*), or None when unreadable."""
        ...

    def make_typeface(self, data: bytes) -> Any:
        """A typeface handle for one standalone font file, or None when CanvasKit cannot read it."""
        ...

    def family_name(self, typeface: Any) -> str:
        """The family name the typeface reports."""
        ...

    def glyph_ids(self, typeface: Any, text: str) -> list[int]:
        """One glyph id per code point of *text*, 0 where the face has none."""
        ...

    def glyph_widths(self, font: FontSpec, glyphs: list[int]) -> list[float]:
        """The advance of each glyph."""
        ...

    def glyph_bounds(self, font: FontSpec, glyphs: list[int]) -> list[float]:
        """The left, top, right and bottom of each glyph, four numbers per glyph."""
        ...

    def font_metrics(self, font: FontSpec) -> Metrics:
        """The font's vertical metrics."""
        ...

    def draw_glyphs(self, canvas: Any, font: FontSpec, glyphs: list[int], transforms: list[float],
                    paint: PaintSpec) -> None:
        """Draw glyphs, each placed by four numbers: scaled cosine, scaled sine, x and y."""
        ...
