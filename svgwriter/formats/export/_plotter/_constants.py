"""
Constants for the DXF, HPGL and G-code exporters and readers.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from ...._internal._constants import MM_PER_INCH, PX_PER_INCH

if TYPE_CHECKING:
    from ....types import TextAnchor

__all__ = [
    "DXF_IDENTITY",
    "DXF_SKIPPED",
    "DXF_TEXT_ANCHORS",
    "MTEXT_ANCHORS",
    "ACI_COLORS",
    "ARC_STEP_DEGREES",
    "CAP_HEIGHT",
    "DOT_LENGTH",
    "DXF_ACI",
    "DXF_VERSION",
    "LINETYPE_NAME",
    "DXF_BY_LAYER",
    "INSERT_DEPTH",
    "LINE_SPACING",
    "MTEXT_CODE_RE",
    "SPLINE_STEPS",
    "STROKE_WIDTH",
    "DEFAULT_TOLERANCE",
    "FCM_BLOCK",
    "FCM_CLOSED_SLOT",
    "FCM_CONTENT_ID",
    "FCM_CURVE_STEPS",
    "FCM_FILE_CUT",
    "FCM_FILE_PRINT_AND_CUT",
    "FCM_GENERATOR",
    "FCM_LABEL_SIZE",
    "FCM_MAGIC",
    "FCM_MAGICS",
    "FCM_MATS",
    "FCM_NAME_SIZE",
    "FCM_RESTRICTIONS",
    "FCM_SEAM_ALLOWANCE",
    "FCM_TEXT",
    "FCM_THUMB_ORIGIN",
    "FCM_THUMB_PPM",
    "FCM_THUMB_SIZE",
    "FCM_THUMB_UNITS",
    "FCM_TOOL_CUT",
    "FCM_TOOL_DRAW",
    "FCM_TOOL_OPEN",
    "FCM_UNITS_PER_MM",
    "FCM_VERSION",
    "DXF_BAD_NAME_RE",
    "DXF_DEFPOINTS",
    "DXF_FROZEN",
    "DXF_LAYER_SEPARATOR",
    "DXF_LOCKED",
    "DXF_TRUE_COLOR",
    "DXF_POINT_FIELDS",
    "DXF_VARIABLE",
    "DXF_X",
    "DXF_Y",
    "GCODE_LAYER_RE",
    "GCODE_PAGE_RE",
    "GCODE_WORD_RE",
    "HEX_RE",
    "HPGL_PENS",
    "HPGL_RE",
    "HPGL_UNITS_PER_MM",
    "MAX_PAGE_MM",
    "OUTSIDE_LAYERS",
    "MM_PER_USER_UNIT",
    "PRECISION",
]

MM_PER_USER_UNIT: Final = MM_PER_INCH / PX_PER_INCH
DEFAULT_TOLERANCE: Final = 0.05
HPGL_UNITS_PER_MM: Final = 40.0
PRECISION: Final = 4
HPGL_PENS: Final = {0: "none", 1: "black", 2: "red", 3: "green", 4: "yellow", 5: "blue", 6: "magenta", 7: "cyan"}
ARC_STEP_DEGREES: Final = 5.0
HEX_RE: Final = re.compile(r"^[0-9A-Fa-f]{6}$")
HPGL_RE: Final = re.compile(r'CO"([^"]*)"|([A-Za-z]{2})([^;A-Za-z"]*)')
DXF_VARIABLE: Final = 9
DXF_X: Final = 10
DXF_Y: Final = 20
DXF_POINT_FIELDS: Final = 4
MAX_PAGE_MM: Final = 1e7
GCODE_PAGE_RE: Final = re.compile(r"\(page ([\d.]+) x ([\d.]+) mm\)")
GCODE_WORD_RE: Final = re.compile(r"([A-Z])\s*([-+]?\d*\.?\d+)")
DXF_DEFPOINTS: Final = "defpoints"
DXF_FROZEN: Final = 1
DXF_LAYER_SEPARATOR: Final = "$"
DXF_LOCKED: Final = 4
DXF_TRUE_COLOR: Final = 420
DXF_BAD_NAME_RE: Final = re.compile(r'[<>\\":;?*|=,`]')
OUTSIDE_LAYERS: Final = "0"
GCODE_LAYER_RE: Final = re.compile(r"^\(layer (.*)\)$")
STROKE_WIDTH: Final = 0.5
"""The stroke width, in user units, of an outline read from a file that gives none."""
CAP_HEIGHT: Final = 0.7
"""A font's capital height as a share of its size: DXF text heights are capital heights."""
LINE_SPACING: Final = 1.4
"""Baseline to baseline, in font sizes, of the lines of a multi-line DXF text."""
DXF_ACI: Final = 62
DXF_BY_LAYER: Final = 256
"""The DXF group of an AutoCAD Color Index, and the index meaning "the layer's color"."""
INSERT_DEPTH: Final = 16
"""How deep block references inside blocks are followed."""
SPLINE_STEPS: Final = 16
"""Points per knot span a DXF spline is drawn through."""
MTEXT_CODE_RE: Final = re.compile(r"\\[A-Za-z][^;\\{}]*;|\\[A-Za-z]|[{}]")
"""MTEXT formatting codes (``\\fArial;``, ``\\L``, braces) left out of the text read."""
ACI_COLORS: Final = {1: "#ff0000", 2: "#ffff00", 3: "#00ff00", 4: "#00ffff", 5: "#0000ff", 6: "#ff00ff",
                     7: "#000000", 8: "#808080", 9: "#c0c0c0", 250: "#333333", 251: "#505050", 252: "#696969",
                     253: "#828282", 254: "#bebebe", 255: "#ffffff"}
"""The fixed AutoCAD Color Index colors (7 is black or white by background: black on a white page)."""
DXF_VERSION: Final = "AC1009"
"""The ``$ACADVER`` of written DXF files: Release 12, which every CAD program reads."""
LINETYPE_NAME: Final = "SVGDASH{number}"
"""The name of a line type written for a dash pattern."""
DOT_LENGTH: Final = 0.1
"""How long, in mm, a dot (a zero-length dash) of a DXF line type is drawn."""

DXF_IDENTITY: Final = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
"""The ``(a, b, c, d, e, f)`` matrix of an entity outside every block."""
DXF_SKIPPED: Final = frozenset({"VIEWPORT", "ATTDEF", "SEQEND", "VERTEX", "XLINE", "RAY"})
"""DXF entities that draw nothing on paper (or are read with their polyline), skipped without a report."""
DXF_TEXT_ANCHORS: Final[dict[int, TextAnchor]] = {0: "start", 1: "middle", 2: "end", 4: "middle"}
"""The anchor of each ``TEXT`` horizontal justification (group 72)."""
MTEXT_ANCHORS: Final[dict[int, TextAnchor]] = {1: "start", 2: "middle", 3: "end"}
"""The anchor of each ``MTEXT`` attachment column (group 71, counted from the left)."""

FCM_MAGIC: Final = b"#FCM"
"""The first four bytes of an FCM file."""
FCM_MAGICS: Final = (b"#FCM", b"#VCM")
"""The magic of cut files and of print-and-cut files, which share the layout."""
FCM_VERSION: Final = b"0100"
"""The format version written after the magic."""
FCM_CONTENT_ID: Final = 400000002
"""The content id Brother's desktop software writes."""
FCM_NAME_SIZE: Final = 8
"""Bytes of the NUL-padded short name, left empty."""
FCM_TEXT: Final = (" ", " ", " ")
"""The long name, author and copyright, one space each as Brother's software writes them."""
FCM_BLOCK: Final = (3, 3)
"""The thumbnail block size written before the thumbnail."""
FCM_GENERATOR: Final = (b"1PLG", 0)
"""The generator tag and version: those of Brother's Illustrator plug-in, whose files the machine cuts."""
FCM_FILE_CUT: Final = 0x10
"""The file type of a cut file."""
FCM_FILE_PRINT_AND_CUT: Final = 0x38
"""The file type of a print-and-cut file, followed by its registration marks."""
FCM_SEAM_ALLOWANCE: Final = 2000
"""The seam allowance current Brother software writes, in 0.01 mm."""
FCM_MATS: Final = {"12x12": (29667, 29880), "12x24": (29667, 60360)}
"""Each mat's cut area in 0.01 mm, as CanvasWorkspace writes it; a mat's id is its place here."""
FCM_UNITS_PER_MM: Final = 100
"""FCM lengths are hundredths of a millimeter."""
FCM_RESTRICTIONS: Final = 0x4
"""The restriction flags of an ordinary piece: no seam allowance."""
FCM_LABEL_SIZE: Final = 4
"""Bytes of a piece's label, all zero for no label."""
FCM_TOOL_OPEN: Final = 0x1
"""Path flag: the path is open."""
FCM_TOOL_CUT: Final = 0x2
"""Path flag: cut along the path."""
FCM_TOOL_DRAW: Final = 0x4
"""Path flag: draw the path with a pen."""
FCM_CLOSED_SLOT: Final = 0x3F000000
"""What closed paths hold in the rhinestone-diameter slot (the bits of the float 0.5); open paths hold 0."""
FCM_THUMB_SIZE: Final = 88
"""Width and height of the thumbnail in pixels."""
FCM_THUMB_UNITS: Final = 357
"""Hundredths of a millimeter per thumbnail pixel: the thumbnail shows the whole mat."""
FCM_THUMB_ORIGIN: Final = (2, 3)
"""The thumbnail pixel of the mat's top-left corner."""
FCM_THUMB_PPM: Final = 3780
"""Pixels per meter written in the thumbnail's header."""
FCM_CURVE_STEPS: Final = 12
"""Straight steps a curve is drawn with in the thumbnail."""
