"""
Constants for ``vecscript.library.scene3d``: camera defaults, the default light, seams, previews and layouts.
"""

from __future__ import annotations

from typing import Final

from ..._internal._constants import (
    CM_PER_INCH,
    MM_PER_INCH,
    PC_PER_INCH,
    PT_PER_INCH,
    PX_PER_INCH,
    Q_PER_INCH,
)

__all__ = [
    "ALIGNMENTS",
    "ALIGN_SHARE",
    "ANCHOR_AXES",
    "ARROW_HEAD_RADIUS",
    "ARROW_HEAD_SHARE",
    "ARROW_RADIUS",
    "ARROW_SEGMENTS",
    "ANCHOR_WORDS",
    "CENTER_WORDS",
    "CURVE_MAX_SEGMENTS",
    "CURVE_SEGMENTS",
    "EDGE_COLOR",
    "EDGE_MODES",
    "EDGE_WIDTH",
    "HIDDEN_EDGE_DASH",
    "HIDDEN_EDGE_MODES",
    "HIDDEN_EDGE_OPACITY",
    "VIEW_DIRECTIONS",
    "WELD_TOLERANCE",
    "WORLD_UNITS",
    "M_PER_INCH",
    "PROBE_SCALE",
    "PROBE_UNIT",
    "AMBIENT",
    "ARC_AXIS",
    "ARC_RADIUS",
    "AXES",
    "BSP_CACHE_SIZE",
    "FLAT_CACHE_SIZE",
    "BSP_CANDIDATES",
    "BSP_SPLIT_COST",
    "CENTER",
    "CREASE_TOLERANCE",
    "CREASE_ANGLE",
    "DEFAULT_COLOR",
    "LABEL_COLOR",
    "LABEL_ORDER",
    "LABEL_SIZE",
    "SHADOW_BLUR",
    "SHADOW_KINDS",
    "SHADOW_OPACITY",
    "SHADOW_SEGMENTS",
    "DEFAULT_DISTANCE",
    "DEFAULT_FAR",
    "DEFAULT_FOV",
    "DEFAULT_HEIGHT",
    "DEFAULT_NEAR",
    "DEFAULT_ORTHOGRAPHIC_HEIGHT",
    "DEFAULT_UNIT",
    "DEFAULT_UP",
    "DEFAULT_WIDTH",
    "END",
    "EPSILON",
    "FINISHES",
    "FIT_CENTERED",
    "FIT_MARGIN",
    "FIT_STEPS",
    "FULL_TURN",
    "GRID_PLANE",
    "GRID_PLANES",
    "HIDDEN_AREA",
    "HIDDEN_BLOCK",
    "HIDDEN_PIECES",
    "JOIN_CHECKS",
    "KEY_LIGHT",
    "LAYOUT_ALIGN",
    "NORMAL_TOLERANCE",
    "PLANE_TOLERANCE",
    "PREVIEW_AZIMUTH",
    "PREVIEW_ELEVATION",
    "PREVIEW_FOV",
    "PREVIEW_MARGIN",
    "PREVIEW_SIZE",
    "PRISM_SIDES",
    "MAX_VECTOR_FACES",
    "RASTER_CHUNK",
    "RASTER_DPI",
    "RASTER_LAYERS",
    "RASTER_SUPERSAMPLING",
    "ROUND_SEGMENTS",
    "SAVED_COMPRESSION_LEVEL",
    "SAVED_INLINE_VALUES",
    "SEAM_WIDTH",
    "SHADINGS",
    "SPHERE_RINGS",
    "SPHERE_SEGMENTS",
    "STACK_AXIS",
    "START",
    "UNTRACKED_FIELDS",
    "ORIGIN_POINT",
    "EDGE_NAMES",
]

DEFAULT_COLOR: Final = "#5b8def"
"""Material color when none is given."""
AMBIENT: Final = 0.35
"""Share of a Lambert material's color that shows on faces turned away from the light."""
FINISHES: Final = {
    "clay": {"color": "#c47a5a", "ambient": 0.45},
    "plastic": {"color": "accent", "ambient": 0.2},
    "paper": {"color": "#f3eee2", "ambient": 0.7, "double_sided": True},
    "chalk": {"color": "#f4f3ee", "ambient": 0.55},
    "rubber": {"color": "#33353a", "ambient": 0.3},
    "slate": {"color": "#5d6874", "ambient": 0.4},
    "glass": {"color": "#bfe0f4", "ambient": 0.6, "opacity": 0.35, "double_sided": True},
    "ghost": {"color": "muted", "ambient": 0.5, "opacity": 0.25, "double_sided": True},
}
"""Color, ambient share and other defaults of each built-in Lambert finish (palette names follow the theme)."""
KEY_LIGHT: Final = (-0.45, 0.65, 0.6)
"""Direction towards the built-in key light in camera space (upper left, in front), until lights arrive."""

DEFAULT_FOV: Final = 50.0
"""Vertical field of view of a perspective camera, in degrees."""
DEFAULT_NEAR: Final = 0.1
"""Near plane distance; faces are cut off where they come nearer than this."""
DEFAULT_FAR: Final = 1000.0
"""Far plane distance; faces are cut off where they go farther than this."""
DEFAULT_DISTANCE: Final = 5.0
"""Camera distance from its target when none is given."""
DEFAULT_ORTHOGRAPHIC_HEIGHT: Final = 4.0
"""World units an orthographic camera shows from the bottom to the top of the view."""
DEFAULT_UP: Final = (0.0, 1.0, 0.0)
"""The world's up direction: y up."""

M_PER_INCH: Final = 0.0254
"""Metres in an inch: glTF files and architecture measure in metres, which CSS has no unit for."""
WORLD_UNITS: Final = {"px": PX_PER_INCH, "pt": PT_PER_INCH, "pc": PC_PER_INCH, "mm": MM_PER_INCH, "cm": CM_PER_INCH,
                      "in": 1.0, "Q": Q_PER_INCH, "m": M_PER_INCH}
"""The units a world's plain numbers can be in, as how many make an inch (96 user units, CSS pixels)."""
DEFAULT_UNIT: Final = "px"
"""A world's unit when none is given, and the one lengths read in outside any world."""
PROBE_UNIT: Final = "2px"
"""A second reading a move outside any world is worked out in (lengths count half), to tell its plain numbers
from its lengths; halving is exact in floating point, so a move made only of lengths keeps every digit."""
PROBE_SCALE: Final = 2.0
"""User units (CSS pixels) per unit of :data:`PROBE_UNIT`."""

FIT_MARGIN: Final = 0.05
"""Share of a view's width and height a framing camera keeps empty on each side."""
FIT_STEPS: Final = 4
"""Rounds a framing camera takes to center what it frames (perspective moves the middle a little each time)."""
FIT_CENTERED: Final = 1e-4
"""Offset of the framed picture's middle, in view units, small enough to count as centered."""

DEFAULT_WIDTH: Final = 400.0
"""View width in user units."""
DEFAULT_HEIGHT: Final = 300.0
"""View height in user units."""
SEAM_WIDTH: Final = 0.75
"""Width of the same-color stroke around each opaque face that hides hairline seams between neighbors."""
MAX_VECTOR_FACES: Final = 20_000
"""Faces a view draws as paths when no renderer is named; above it, the raster renderer draws them."""
RASTER_DPI: Final = 192.0
"""Pixels per inch of the raster renderer's picture (2 pixels per user unit), the resolution of export pictures."""
RASTER_SUPERSAMPLING: Final = 2
"""Samples per pixel along each axis the raster renderer takes (2 x 2), averaged for smooth edges; at the default
192 dpi a page pixel holds 16 samples."""
RASTER_CHUNK: Final = 1 << 22
"""Most candidate samples the raster renderer tests at once, bounding its memory (about 4 million)."""
RASTER_LAYERS: Final = 4
"""See-through layers the raster renderer blends per pixel, nearest first; farther ones are left out."""

BSP_CACHE_SIZE: Final = 8
"""Partition trees kept for reuse while only the camera moves."""
FLAT_CACHE_SIZE: Final = 8
"""Pictures whose hidden faces and joined runs are kept, for a view drawn again with nothing moved."""
BSP_CANDIDATES: Final = 6
"""Face planes tried as the splitter of each partition node."""
BSP_SPLIT_COST: Final = 4
"""Cost of splitting one face, against one object of imbalance between the sides, when choosing a splitter."""
PLANE_TOLERANCE: Final = 1e-7
"""Distance, relative to the size of the scene, within which a point counts as on a plane."""
HIDDEN_AREA: Final = 1e-4
"""Area in square user units below which what is left of a face counts as hidden."""
HIDDEN_BLOCK: Final = 256
"""Faces tested together for hiding, bounding memory to this many times the face count."""
HIDDEN_PIECES: Final = 16
"""Visible pieces of one face beyond which it is kept without further testing (and a quarter of the cuts allowed)."""
JOIN_CHECKS: Final = 16
"""Overlap tests allowed when joining two runs of one face's pieces into one path; more keeps them apart."""

SPHERE_SEGMENTS: Final = 32
"""Segments around a sphere's equator."""
ROUND_SEGMENTS: Final = 4
"""Faces across each rounded edge of a box, a quarter turn."""
PRISM_SIDES: Final = 6
"""Sides of a prism: a hexagonal column."""
ARROW_RADIUS: Final = 0.04
"""Shaft radius of an :func:`arrow`, in world units."""
ARROW_HEAD_RADIUS: Final = 2.5
"""Radius of an arrow's head as a multiple of its shaft's."""
ARROW_HEAD_SHARE: Final = 0.25
"""Share of an arrow's length its head takes (at most four head radii)."""
ARROW_SEGMENTS: Final = 16
"""Sides around an arrow's shaft and head."""
CURVE_SEGMENTS: Final = 8
"""Straight pieces each curve of an extruded outline becomes when no ``tolerance=`` is given."""
CURVE_MAX_SEGMENTS: Final = 256
"""Most straight pieces one curve becomes to meet a ``tolerance=``."""

LABEL_SIZE: Final = 0.25
"""Font size of a :class:`Label3D` in world units."""
LABEL_COLOR: Final = "foreground"
"""Color of a :class:`Label3D`: the theme's text color."""
LABEL_ORDER: Final = 1
"""Material render order of labels, so a label laid on a face paints over it."""

SHADOW_KINDS: Final = ("planar", "contact")
"""Shadows a :class:`Ground` casts: each mesh's outline along the light, or a soft spot under each object."""
SHADOW_OPACITY: Final = 0.3
"""Opacity of ground shadows."""
SHADOW_BLUR: Final = 2.0
"""Blur of ground shadows: the standard deviation in user units of the view."""
SHADOW_SEGMENTS: Final = 32
"""Corners of the ellipse of a contact shadow."""
SPHERE_RINGS: Final = 16
"""Rings from a sphere's south pole to its north pole."""

PREVIEW_SIZE: Final = 200.0
"""Width and height of a preview picture."""
PREVIEW_AZIMUTH: Final = 35.0
"""Camera azimuth of preview pictures, in degrees."""
PREVIEW_ELEVATION: Final = 25.0
"""Camera elevation of preview pictures, in degrees."""
PREVIEW_FOV: Final = 35.0
"""Field of view of preview pictures, in degrees."""
PREVIEW_MARGIN: Final = 1.15
"""How much room a preview leaves around the bounding sphere of what it shows."""

START: Final = "start"
"""Layout alignment: the low end of an axis (left, bottom, back; the inside of an arc)."""
CENTER: Final = "center"
"""Layout alignment: the middle."""
END: Final = "end"
"""Layout alignment: the high end of an axis (right, top, front; the outside of an arc)."""
ALIGNMENTS: Final = (START, CENTER, END)
"""Valid ``align=`` values of the 3D layouts, the 2D layouts' names without ``"stretch"``."""
ALIGN_SHARE: Final = {START: 0.0, CENTER: 0.5, END: 1.0}
"""How far into the free room each alignment puts a child."""
LAYOUT_ALIGN: Final = CENTER
"""Default alignment of the 3D layouts: centered, as the primitives center on their origin."""
AXES: Final = ("x", "y", "z")
"""Axis names, in index order."""
STACK_AXIS: Final = "x"
"""Axis a :class:`Stack3D` lines its children up along: a row from left to right."""
ARC_AXIS: Final = "y"
"""Axis an :class:`Arc3D` turns about: a ring on the floor."""
ARC_RADIUS: Final = 1.0
"""Radius of an :class:`Arc3D`, in world units."""
FULL_TURN: Final = 360.0
"""A span of this many degrees or more closes the arc into a circle."""
GRID_PLANES: Final = ("xz", "xy")
"""Planes a :class:`Grid3D` fills: columns along the first axis, rows along the second."""
GRID_PLANE: Final = "xz"
"""Default plane of a :class:`Grid3D`: on the floor, rows from back to front."""

SAVED_INLINE_VALUES: Final = 64
"""Largest mesh array (in numbers) a saved view writes as a plain list; larger ones are compressed."""
SAVED_COMPRESSION_LEVEL: Final = 9
"""zlib level for the mesh arrays of a saved view."""

EPSILON: Final = 1e-12
"""Lengths below this count as zero; outlines scale it by their size."""
SHADINGS: Final = ("flat", "smooth")
"""How a mesh's faces may shade: each one tone, or smoothly by vertex normals."""
CREASE_ANGLE: Final = 30.0
"""Angle in degrees between two neighbouring faces above which their shared edge is a hard edge: smooth
shading keeps it sharp (``Mesh(crease=)``) and edge lines draw it as a fold (``View3D(crease=)``)."""
CREASE_TOLERANCE: Final = 1e-9
"""Radians past the crease angle that still count as within it, so faces turning by exactly the crease stay smooth."""
NORMAL_TOLERANCE: Final = 1e-12
"""How far from 1 the lengths of given vertex normals may be and still be kept as they are."""
WELD_TOLERANCE: Final = 1e-9
"""Distance, relative to a mesh's size, within which corners count as one point for measures, edges and sections."""

ANCHOR_WORDS: Final = {"left": (0, 0.0), "right": (0, 1.0), "bottom": (1, 0.0), "top": (1, 1.0),
                       "back": (2, 0.0), "front": (2, 1.0)}
"""Words of a 3D point name: the axis each one picks and where along it (0 the low end, 1 the high end)."""
ANCHOR_AXES: Final = ("horizontal", "vertical", "depth")
"""What each axis of a point name is called in messages."""
CENTER_WORDS: Final = frozenset({"center", "centre", "middle"})
"""Words of a point name that mean the middle of an axis."""
ORIGIN_POINT: Final = "origin"
"""The anchor name of a node's own origin, what :attr:`Node.anchor` is when not set."""
EDGE_NAMES: Final = ("left", "right", "bottom", "top", "back", "front")
"""The six sides of a box, low then high end of x, y and z: a node's edge attributes."""

VIEW_DIRECTIONS: Final = {"front": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), "back": ((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
                          "top": ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0)), "bottom": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
                          "right": ((0.0, 0.0, -1.0), (0.0, 1.0, 0.0)), "left": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0))}
"""For each side a flat drawing looks from: the world directions of the drawing's right and up."""

EDGE_MODES: Final = ("silhouette", "crease", "all")
"""Lines a view draws along edges: outlines only, outlines and sharp folds, or every edge."""
HIDDEN_EDGE_MODES: Final = ("dashed",)
"""How a view draws the hidden parts of its edge lines (None leaves them out)."""
EDGE_WIDTH: Final = 1.0
"""Stroke width of edge lines, in user units of the view."""
EDGE_COLOR: Final = "foreground"
"""Color of edge lines: the theme's text color."""
HIDDEN_EDGE_DASH: Final = (3.0, 2.0)
"""Dash and gap lengths of hidden edge lines, in user units of the view."""
HIDDEN_EDGE_OPACITY: Final = 0.45
"""Opacity of hidden edge lines."""

UNTRACKED_FIELDS: Final = frozenset({"parent", "children", "_source", "_pieces", "t", "_settled_in", "_remade", "_pinned"})
"""Node fields that are links, caches or bookkeeping, not what the node is: writing them is no change."""
