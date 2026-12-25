"""
Constants for the PDF, EPS and TikZ exporters and readers.
"""

from __future__ import annotations

import math
import re
import struct
from typing import TYPE_CHECKING, Final

from ...._internal._constants import CM_PER_INCH, MM_PER_INCH, PX_PER_INCH, PX_PER_PT

if TYPE_CHECKING:
    from ....types import TextAnchor

__all__ = [
    "PDF_LAYER_VERSION",
    "PDF_HEADER_RE",
    "OC_PREFIX",
    "MASK_COVERAGE",
    "RUN_LENGTH_SPAN",
    "RUN_LENGTH_END",
    "MASKED_IMAGE",
    "A85_END",
    "ZLIB_LEVEL",
    "LINE_RESETS",
    "TEXT_DIGITS",
    "SPACE_FRACTION",
    "FONT_FILES",
    "GRADIENT_GEOMETRY",
    "FADE_TOLERANCE",
    "FADE_DIGITS",
    "TRANSFER_TOLERANCE",
    "LUMINANCE_TO_BLACK",
    "ALPHA_TO_WHITE",
    "ALPHA_TO_BLACK",
    "ANCHORS",
    "ANGLE_EPSILON",
    "AXIAL",
    "BASE_ANCHORS",
    "BASE_LEVEL",
    "BEZIER_ARC_FACTOR",
    "BF_CHAR_RE",
    "BF_RANGE_RE",
    "BLACK",
    "BOUNDS_RE",
    "DSC_TITLE_RE",
    "BRACKETS",
    "BRACKET_RE",
    "CAP_NAMES",
    "CHANNEL_MAX",
    "CLIP_TOLERANCE",
    "CMYK_CHANNELS",
    "COLORLET_RE",
    "COMMAND_PAINTS",
    "COMMENT_RE",
    "NODE_FAMILY_KEY",
    "NODE_FAMILY_RE",
    "COMPONENTS",
    "DASHES",
    "DASH_RE",
    "DEFAULT_FONT",
    "DEFAULT_LINE_WIDTH",
    "DEFAULT_MEDIABOX",
    "DEFAULT_MITER",
    "DEFAULT_TEXT_SIZE",
    "DEFAULT_UNIT",
    "DEFINECOLOR_RE",
    "DELIMITERS",
    "DIAGONAL",
    "DIMENSION_RE",
    "DOS_EPS_HEADER",
    "DOS_EPS_MAGIC",
    "ENCRYPT_RE",
    "ENDSTREAM_RE",
    "EPS_CAPS",
    "EPS_CHANNEL_MAX",
    "EPS_JOINS",
    "EPS_PRECISION",
    "ESCAPE_RE",
    "EVENT_RE",
    "EXPONENTIAL",
    "FLATE",
    "FONTSIZE_RE",
    "FOREACH_RE",
    "FULL_TURN",
    "GAP_TOLERANCE",
    "GRAY_CHANNELS",
    "GRID_EPSILON",
    "HAIRLINE",
    "HELP_LINES_COLOR",
    "HEADER_WINDOW",
    "HEX_DIGITS_RE",
    "HEX_END",
    "HEX_LINE",
    "HEX_RE",
    "IDENTITY_MATRIX",
    "IMAGE_OPERATORS",
    "INLINE_IMAGE_END_RE",
    "INLINE_LOOKBACK",
    "INNER_SEP",
    "JOIN_NAMES",
    "LATEX_SPECIALS",
    "LINE_SPREAD",
    "LINE_WIDTHS",
    "LINK_SLACK",
    "LITERALS",
    "MACRO_RE",
    "MARKUP_RE",
    "MATRIX_TOLERANCE",
    "MAX_ARC_SEGMENT",
    "MAX_IMAGE_CALLS",
    "MAX_LOOPS",
    "MAX_LOOP_ITEMS",
    "MAX_STEPS",
    "MAX_STYLE_DEPTH",
    "MONOSPACE_WORDS",
    "NAME_ESCAPE_RE",
    "NODE_BASELINE",
    "NODE_COMMANDS",
    "NODE_FONT_SIZE",
    "NODE_POSITIONS",
    "NODE_SHAPES",
    "NODE_TEXT_HEIGHT",
    "OBJECT_RE",
    "PAINTS",
    "PATH_TOKEN_RE",
    "MEDIA_BOX_RE",
    "PDF_BOX_PRECISION",
    "PDF_ICC_COMPONENTS",
    "RGB_COLOR_OPERATORS",
    "SPACE_OPERATORS",
    "CMYK_PRECISION",
    "PROCESS_INKS",
    "GRADIENT_SEGMENTS",
    "JPEG_ADOBE",
    "JPEG_FRAMES",
    "ADOBE_INVERTED_DECODE",
    "PDF_OUTPUT_INTENTS",
    "PDF_STRING_ESCAPES",
    "PDF_STANDARDS",
    "PDF_STANDARD_TITLE",
    "PAGE_OBJECT_RE",
    "PAGE_BOX_RE",
    "MEDIA_BOX_ARRAY_RE",
    "CATALOG_METADATA_RE",
    "PDF_VERSION_RE",
    "PRODUCER_RE",
    "XMP_PACKET",
    "PDF_HEADER",
    "ROOT_RE",
    "STARTXREF_RE",
    "TRAILER_INFO_RE",
    "TRAILER_SIZE_RE",
    "XREF_ENTRY_RE",
    "PDF_DESTINATION_KEY",
    "PDF_JUMP_KEY",
    "PDF_LINK_KEY",
    "PDF_MAX_DEPTH",
    "PDF_TOKEN_RE",
    "PERCENT",
    "PICTURE_RE",
    "POSITIONS",
    "POSTSCRIPT_FONTS",
    "PS_ESCAPES",
    "PS_HEADER",
    "PS_MAX_DEPTH",
    "PS_TOKEN_RE",
    "RADIAL",
    "RANGE_RE",
    "REGULAR",
    "RGB_CHANNELS",
    "RGB_SCALE",
    "SAVE_OBJECT",
    "SERIF_WORDS",
    "SHADING_TOLERANCE",
    "SHADING",
    "SAMPLED",
    "SAMPLES_PER_UNIT",
    "SAMPLES_RANGE",
    "SAMPLED_GRID",
    "SAMPLED_BITS",
    "MASK_LUMA",
    "CALCULATOR",
    "CALCULATOR_TOKEN_RE",
    "DEVICE_SPACES",
    "SHADING_LEVEL",
    "SIMPLE_ESCAPES",
    "SPACE_RE",
    "STITCHING",
    "STREAM_RE",
    "STYLE_RE",
    "SUBSET_RE",
    "SUPPORTED_BITS",
    "TEX_FAMILIES",
    "TIKZ_FONT_COMMENT",
    "TEX_PT_PER_EM",
    "TEX_PT_PER_EX",
    "TEX_PT_PER_INCH",
    "TEX_PT_PER_PC",
    "TEX_LINE_WIDTH",
    "PRIVATE_USE",
    "PX_PER_BP",
    "PX_PER_TEX_PT",
    "TIKZSET_RE",
    "TIKZSTYLE_RE",
    "TIKZ_CAPS",
    "TIKZ_CAP_NAMES",
    "TIKZ_EMOJI_PIXELS",
    "TIKZ_FONT_PRECISION",
    "TIKZ_JOINS",
    "LATEX_TEXT",
    "TIKZ_PRECISION",
    "TIKZ_STANDALONE",
    "SIDE_SHADING_ANGLE",
    "TIKZ_GRID_STEP",
    "TILING",
    "UNITS",
    "WORD_RE",
    "XCOLOR",
    "PDF_FEATURE",
    "PDF_INSTEAD",
]

EPS_PRECISION: Final = 3
EPS_CAPS: Final = {"butt": 0, "round": 1, "square": 2}
EPS_JOINS: Final = {"miter": 0, "round": 1, "bevel": 2}
BASE_LEVEL: Final = 2
EPS_CHANNEL_MAX: Final = 255
HEX_LINE: Final = 120
SHADING_LEVEL: Final = 3
ZLIB_LEVEL: Final = 9
MASK_COVERAGE: Final = 0.5 / 255
TIKZ_EMOJI_PIXELS: Final = 24
AXIAL: Final = 2
RADIAL: Final = 3
POSTSCRIPT_FONTS: Final = {
    ("sans", False, False): "Helvetica", ("sans", True, False): "Helvetica-Bold",
    ("sans", False, True): "Helvetica-Oblique", ("sans", True, True): "Helvetica-BoldOblique",
    ("serif", False, False): "Times-Roman", ("serif", True, False): "Times-Bold",
    ("serif", False, True): "Times-Italic", ("serif", True, True): "Times-BoldItalic",
    ("mono", False, False): "Courier", ("mono", True, False): "Courier-Bold",
    ("mono", False, True): "Courier-Oblique", ("mono", True, True): "Courier-BoldOblique",
}
MONOSPACE_WORDS: Final = ("mono", "courier", "consolas", "menlo")
SERIF_WORDS: Final = ("times", "georgia", "garamond")
PS_ESCAPES: Final[dict[str, str]] = {"\\": "\\\\", "(": "\\(", ")": "\\)"}
PS_HEADER: Final = b"%!"
DOS_EPS_MAGIC: Final = b"\xc5\xd0\xd3\xc6"
DOS_EPS_HEADER: Final = struct.Struct("<4sII")
PS_MAX_DEPTH: Final = 64
MAX_STEPS: Final = 2_000_000
SAVE_OBJECT: Final = object()
CAP_NAMES: Final = ("butt", "round", "square")
JOIN_NAMES: Final = ("miter", "round", "bevel")
CHANNEL_MAX: Final = 255.0
GRAY_CHANNELS: Final = 1
RGB_CHANNELS: Final = 3
CMYK_CHANNELS: Final = 4
SUPPORTED_BITS: Final = 8
MAX_IMAGE_CALLS: Final = 100_000
IMAGE_OPERATORS: Final = (b"image", b"colorimage")
INLINE_LOOKBACK: Final = 8
HEX_END: Final = b">"
A85_END: Final = b"~>"
OC_PREFIX: Final = "OC"
PDF_HEADER_RE: Final = re.compile(rb"^%PDF-1\.[0-4]")
PDF_LAYER_VERSION: Final = b"%PDF-1.5"
MASKED_IMAGE: Final = 3
RUN_LENGTH_END: Final = 128
RUN_LENGTH_SPAN: Final = 257
DEFAULT_FONT: Final = "serif"
HEX_DIGITS_RE: Final = re.compile(rb"[^0-9A-Fa-f]")
ESCAPE_RE: Final = re.compile(rb"\\([0-7]{1,3}|\r\n|\n|\r|.)", re.S)
SIMPLE_ESCAPES: Final = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
DELIMITERS: Final = rb"\x00\t\n\x0c\r ()<>\[\]{}/%"
PS_TOKEN_RE: Final = re.compile(
    rb"(?P<skip>[\x00\t\n\x0c\r ]+|%[^\r\n]*)"
    rb"|(?P<radix>\d+#[0-9A-Za-z]+)(?![^" + DELIMITERS + rb"])"
    rb"|(?P<num>[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(?![^" + DELIMITERS + rb"])"
    rb"|(?P<literal>/[^" + DELIMITERS + rb"]*)"
    rb"|(?P<string>\()"
    rb"|(?P<a85><~.*?~>)"
    rb"|(?P<dict><<|>>)"
    rb"|(?P<hex><[^<>]*>)"
    rb"|(?P<open>\{)|(?P<close>\})"
    rb"|(?P<name>[\[\]]|[^" + DELIMITERS + rb"]+)"
    rb"|(?P<other>.)", re.S)
DSC_TITLE_RE: Final = re.compile(rb"^%%Title:[ \t]*(.*?)[ \t]*\r?$", re.M)
"""The ``%%Title`` comment: plain ASCII, or a PostScript string of UTF-8 bytes in octal escapes."""
BOUNDS_RE: Final = {name: re.compile(rb"^%%" + name + rb":\s*([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)",
                                      re.M) for name in (b"HiResBoundingBox", b"BoundingBox")}
COMPONENTS: Final = {"DeviceRGB": 3, "DeviceGray": 1, "DeviceCMYK": 4, "CalRGB": 3, "CalGray": 1}
DEFAULT_TEXT_SIZE: Final = 12.0
MATRIX_TOLERANCE: Final = 1e-4
GAP_TOLERANCE: Final = 0.05
SPACE_FRACTION: Final = 0.5
LINE_RESETS: Final = {"font-weight": "normal", "font-style": "normal"}
TEXT_DIGITS: Final = 4
FONT_FILES: Final = ("FontFile2", "FontFile3", "FontFile")
SUBSET_RE: Final = re.compile(r"^[A-Z]{6}\+")
STYLE_RE: Final = re.compile(r"[-,]?(Bold|Italic|Oblique|BoldItalic|Regular|Roman|MT|PS)+$", re.I)
WORD_RE: Final = re.compile(r"(?<=[a-z])(?=[A-Z])")
HEX_RE: Final = re.compile(r"<([0-9A-Fa-f]+)>")
BF_CHAR_RE: Final = re.compile(r"beginbfchar(.*?)endbfchar", re.S)
BF_RANGE_RE: Final = re.compile(r"beginbfrange(.*?)endbfrange", re.S)
RANGE_RE: Final = re.compile(r"<([0-9A-Fa-f]+)>" + r"\s*<([0-9A-Fa-f]+)>" + r"\s*(<[0-9A-Fa-f]+>|\[[^\]]*\])")
TILING: Final = 1
SHADING: Final = 2
SAMPLED: Final = 0
SAMPLES_PER_UNIT: Final = 1024
"""Samples per unit of a function's domain when it is rebuilt in ink: one repeat of a repeating gradient."""
SAMPLES_RANGE: Final = (256, 32768)
"""The fewest and most samples along one input of a rebuilt function."""
SAMPLED_GRID: Final = 256
"""Samples along each input of a two-input function whose color depends on both."""
SAMPLED_BITS: Final = 16
MASK_LUMA: Final = (0.3, 0.59, 0.11)
"""The weights of red, green and blue in the luminosity of a soft mask (PDF's DeviceRGB to DeviceGray)."""
EXPONENTIAL: Final = 2
STITCHING: Final = 3
CALCULATOR: Final = 4
DEVICE_SPACES: Final = {"DeviceGray": 1, "G": 1, "DeviceRGB": 3, "RGB": 3, "DeviceCMYK": 4, "CMYK": 4}
CALCULATOR_TOKEN_RE: Final = re.compile(r"[{}]|[^\s{}]+")
IDENTITY_MATRIX: Final = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
ALPHA_TO_WHITE: Final = (0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
                         0.0, 0.0, 0.0, 1.0, 0.0)
ALPHA_TO_BLACK: Final = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                         0.0, 0.0, 0.0, 1.0, 0.0)
LUMINANCE_TO_BLACK: Final = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                             0.2126, 0.7152, 0.0722, 0.0, 0.0)
TRANSFER_TOLERANCE: Final = 1e-3
FADE_TOLERANCE: Final = 1e-3
FADE_DIGITS: Final = 4
GRADIENT_GEOMETRY: Final = ("x1", "y1", "x2", "y2", "cx", "cy", "r", "fx", "fy", "gradientUnits")
PDF_HEADER: Final = b"%PDF-"
HEADER_WINDOW: Final = 1024
DEFAULT_MEDIABOX: Final = (0.0, 0.0, 612.0, 792.0)
PDF_MAX_DEPTH: Final = 32
FLATE: Final = ("FlateDecode", "Fl")
REGULAR: Final = rb"[^\x00\t\n\x0c\r ()<>\[\]{}/%]"
PDF_TOKEN_RE: Final = re.compile(
    rb"(?P<skip>[\x00\t\n\x0c\r ]+|%[^\r\n]*)"
    rb"|(?P<num>[+-]?(?:\d+\.?\d*|\.\d+))(?!" + REGULAR + rb")"
    rb"|(?P<name>/" + REGULAR + rb"*)"
    rb"|(?P<dict><<|>>)"
    rb"|(?P<hex><[^<>]*>)"
    rb"|(?P<string>\()"
    rb"|(?P<word>" + REGULAR + rb"+|[\[\]{}])"
    rb"|(?P<other>.)", re.S)
OBJECT_RE: Final = re.compile(rb"(?<!\d)(\d+)\s+(\d+)\s+obj(?!" + REGULAR + rb")")
STREAM_RE: Final = re.compile(rb"\s*stream(?:\r\n|\n|\r)")
ENDSTREAM_RE: Final = re.compile(rb"\s*endstream")
INLINE_IMAGE_END_RE: Final = re.compile(rb"\sEI(?=\s|$)")
MEDIA_BOX_RE: Final = re.compile(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]")
XREF_ENTRY_RE: Final = re.compile(rb"(?m)^(\d{10})( \d{5} n)")
STARTXREF_RE: Final = re.compile(rb"(startxref\s+)(\d+)")
PDF_BOX_PRECISION: Final = 4
ROOT_RE: Final = re.compile(rb"/Root\s+(\d+)\s+0\s+R")
TRAILER_SIZE_RE: Final = re.compile(rb"/Size\s+(\d+)")
TRAILER_INFO_RE: Final = re.compile(rb"/Info\s+\d+\s+0\s+R")
PDF_OUTPUT_INTENTS: Final = {"RGB": (b"GTS_PDFA1", b"sRGB IEC61966-2.1"), "CMYK": (b"GTS_PDFX", b"Custom")}
"""Per profile color space: the output intent subtype and its output condition identifier."""
PDF_ICC_COMPONENTS: Final = {"RGB": 3, "CMYK": 4}
RGB_COLOR_OPERATORS: Final = frozenset({b"rg", b"RG"})
SPACE_OPERATORS: Final = frozenset({b"cs", b"CS"})
CMYK_PRECISION: Final = 4
PROCESS_INKS: Final = frozenset({"c", "m", "y", "k", "cyan", "magenta", "yellow", "black", "gray", "grey"})
"""Ink names (any case) of process plates; any other name in a profile's colorant table is a spot ink."""
"""Decimals of ink values written into page content: 1/10000 of full ink."""
GRADIENT_SEGMENTS: Final = 8
"""Pieces each gradient blend is split into for CMYK, so the ink follows the sRGB blend between stops."""
JPEG_ADOBE: Final = (0xEE, b"Adobe")
"""The ``APP14`` marker Adobe writes into CMYK JPEGs, whose ink values are then stored inverted."""
JPEG_FRAMES: Final = frozenset({0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF})
"""Start-of-frame markers, which hold the component count."""
ADOBE_INVERTED_DECODE: Final = (1, 0, 1, 0, 1, 0, 1, 0)
PDF_STRING_ESCAPES: Final = {ord("\\"): r"\\", ord("("): r"\(", ord(")"): r"\)"}
PDF_STANDARDS: Final = {"pdf/x-4": (b"PDF/X-4", b"1.6")}
"""Per print standard: its ``GTS_PDFXVersion`` and the PDF version its files declare."""
PDF_STANDARD_TITLE: Final = "Untitled"
"""The title of a print-standard file saved without one: PDF/X requires a title."""
PAGE_OBJECT_RE: Final = re.compile(rb"/Type\s*/Page(?![s\w])")
PAGE_BOX_RE: Final = re.compile(rb"/(?:TrimBox|BleedBox|ArtBox)\s*\[[^\]]*\]")
MEDIA_BOX_ARRAY_RE: Final = re.compile(rb"/MediaBox\s*(\[[^\]]*\])")
CATALOG_METADATA_RE: Final = re.compile(rb"/Metadata\s+\d+\s+0\s+R")
PDF_VERSION_RE: Final = re.compile(rb"^%PDF-\d\.\d")
PRODUCER_RE: Final = re.compile(rb"/Producer\s*\(((?:[^()\\]|\\.)*)\)")
XMP_PACKET: Final = """<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:xmp="http://ns.adobe.com/xap/1.0/"
 xmlns:pdf="http://ns.adobe.com/pdf/1.3/" xmlns:xmpMM="http://ns.adobe.com/xap/1.0/mm/"
 xmlns:pdfxid="http://www.npes.org/pdfx/ns/id/">
<dc:format>application/pdf</dc:format>
<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>{creator}
<xmp:CreateDate>{date}</xmp:CreateDate><xmp:ModifyDate>{date}</xmp:ModifyDate><xmp:MetadataDate>{date}</xmp:MetadataDate>
<pdf:Producer>{producer}</pdf:Producer><pdf:Trapped>False</pdf:Trapped>
<pdfxid:GTS_PDFXVersion>{version}</pdfxid:GTS_PDFXVersion>
<xmpMM:DocumentID>uuid:{uuid}</xmpMM:DocumentID><xmpMM:InstanceID>uuid:{uuid}</xmpMM:InstanceID>
<xmpMM:VersionID>1</xmpMM:VersionID><xmpMM:RenditionClass>default</xmpMM:RenditionClass>
</rdf:Description></rdf:RDF></x:xmpmeta>
<?xpacket end="r"?>"""
"""The XMP metadata of a print-standard PDF, which repeats the document information."""
ENCRYPT_RE: Final = re.compile(rb"/Encrypt\s*(?:\d+\s+\d+\s+R|<<)")
NAME_ESCAPE_RE: Final = re.compile(rb"#([0-9A-Fa-f]{2})")
LITERALS: Final = {b"true": True, b"false": False, b"null": None}
# fill, stroke, even-odd, close first
PAINTS: Final = {
    "S": (False, True, False, False), "s": (False, True, False, True),
    "f": (True, False, False, False), "F": (True, False, False, False), "f*": (True, False, True, False),
    "B": (True, True, False, False), "B*": (True, True, True, False),
    "b": (True, True, False, True), "b*": (True, True, True, True),
}
BLACK: Final = (0.0, 0.0, 0.0)
DEFAULT_MITER: Final = 4.0
HAIRLINE: Final = 0.25
MAX_ARC_SEGMENT: Final = math.pi / 2
BEZIER_ARC_FACTOR: Final = 4.0 / 3.0
TIKZ_FONT_PRECISION: Final = 5
TIKZ_PRECISION: Final = 3
SIDE_SHADING_ANGLE: Final = 90.0
TIKZ_GRID_STEP: Final = "1cm"
HELP_LINES_COLOR: Final = "gray!50"
GRID_EPSILON: Final = 1e-6
TIKZ_STANDALONE: Final = (
    "\\documentclass[tikz]{standalone}\n\\usepackage{iftex}\n\\ifPDFTeX\n\\usepackage[T1]{fontenc}\n\\usepackage{times}\n"
    "\\else\n\\usepackage{fontspec}\n\\setmainfont{TeX Gyre Termes}\n\\setsansfont{TeX Gyre Heros}\n"
    "\\setmonofont{TeX Gyre Cursor}\n\\fi\n")
"""The preamble of a standalone picture: Times, Helvetica and Courier, as T1 fonts or, in LuaTeX and XeTeX,
their TeX Gyre OpenType versions."""
ANGLE_EPSILON: Final = 1e-6
TIKZ_CAPS: Final = {"butt": "butt", "round": "round", "square": "rect"}
TIKZ_JOINS: Final = {"miter": "miter", "round": "round", "bevel": "bevel"}
LATEX_TEXT: Final = ((0x20, 0x7E), (0xA0, 0x125), (0x128, 0x137), (0x139, 0x13E), (0x141, 0x148), (0x14A, 0x165),
                     (0x168, 0x17E), (0x2013, 0x2014), (0x2018, 0x201E), (0x2020, 0x2022),
                     (0x2026, 0x2026), (0x2030, 0x2030), (0x2039, 0x203A), (0x20AC, 0x20AC), (0x2122, 0x2122))
"""Code point ranges LaTeX typesets with its default UTF-8 input, T1 fonts and text symbols, in every engine."""
LATEX_SPECIALS: Final = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#", "$": r"\$", "%": r"\%", "&": r"\&",
    "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
}
LINE_SPREAD: Final = 1.2
PRIVATE_USE: Final = 0xE000
SHADING_TOLERANCE: Final = 1e-3
TEX_PT_PER_INCH: Final = 72.27
TEX_PT_PER_PC: Final = 12.0
TEX_PT_PER_EM: Final = 10.0
TEX_PT_PER_EX: Final = 4.3
PX_PER_TEX_PT: Final = PX_PER_INCH / TEX_PT_PER_INCH
PX_PER_BP: Final = PX_PER_PT
UNITS: Final = {"pt": PX_PER_TEX_PT, "bp": PX_PER_BP, "in": PX_PER_INCH, "cm": PX_PER_INCH / CM_PER_INCH,
                "mm": PX_PER_INCH / MM_PER_INCH, "pc": TEX_PT_PER_PC * PX_PER_TEX_PT,
                "em": TEX_PT_PER_EM * PX_PER_TEX_PT, "ex": TEX_PT_PER_EX * PX_PER_TEX_PT}
DEFAULT_UNIT: Final = UNITS["cm"]
TEX_LINE_WIDTH: Final = 0.4
DEFAULT_LINE_WIDTH: Final = TEX_LINE_WIDTH * PX_PER_TEX_PT
LINE_WIDTHS: Final = {name: width * PX_PER_TEX_PT for name, width in {
    "ultra thin": 0.1, "very thin": 0.2, "thin": 0.4, "semithick": 0.6, "thick": 0.8, "very thick": 1.2,
    "ultra thick": 1.6}.items()}
DASHES: Final = {name: tuple(length * PX_PER_TEX_PT for length in lengths) for name, lengths in {
    "dashed": (3.0, 3.0), "densely dashed": (3.0, 2.0), "loosely dashed": (3.0, 6.0), "dotted": (TEX_LINE_WIDTH, 2.0),
    "densely dotted": (TEX_LINE_WIDTH, 1.0), "loosely dotted": (TEX_LINE_WIDTH, 4.0), "solid": ()}.items()}
TIKZ_CAP_NAMES: Final = {"butt": "butt", "round": "round", "rect": "square"}
XCOLOR: Final = {
    "red": (1.0, 0.0, 0.0), "green": (0.0, 1.0, 0.0), "blue": (0.0, 0.0, 1.0), "cyan": (0.0, 1.0, 1.0),
    "magenta": (1.0, 0.0, 1.0), "yellow": (1.0, 1.0, 0.0), "black": BLACK, "white": (1.0, 1.0, 1.0),
    "gray": (0.5, 0.5, 0.5), "darkgray": (0.25, 0.25, 0.25), "lightgray": (0.75, 0.75, 0.75),
    "brown": (0.75, 0.5, 0.25), "lime": (0.75, 1.0, 0.0), "olive": (0.5, 0.5, 0.0), "orange": (1.0, 0.5, 0.0),
    "pink": (1.0, 0.75, 0.75), "purple": (0.75, 0.0, 0.25), "teal": (0.0, 0.5, 0.5), "violet": (0.5, 0.0, 0.5),
}
COMMAND_PAINTS: Final = {"draw": (False, True), "fill": (True, False), "filldraw": (True, True),
                         "path": (False, False), "clip": (False, False), "useasboundingbox": (False, False)}
RGB_SCALE: Final = 255.0
PERCENT: Final = 100.0
FULL_TURN: Final = 2 * math.pi
COMMENT_RE: Final = re.compile(r"(?<!\\)%[^\n]*")
NODE_FAMILY_KEY: Final = "svg font family"
"""The option a font comment becomes on its node while reading, so the node keeps the named font."""
NODE_FAMILY_RE: Final = re.compile(r"^(\s*\\node\[)(.*\};)% font-family: ([^\n]+)$", re.MULTILINE)
"""A written text node with its trailing font comment: the opening, the rest of the line, the font name."""
NODE_FONT_SIZE: Final = TEX_PT_PER_EM * PX_PER_TEX_PT
NODE_BASELINE: Final = 0.35
NODE_TEXT_HEIGHT: Final = 0.8 * NODE_FONT_SIZE
INNER_SEP: Final = 3.333 * PX_PER_TEX_PT
MAX_STYLE_DEPTH: Final = 8
MAX_LOOPS: Final = 1000
MAX_LOOP_ITEMS: Final = 10000
DIAGONAL: Final = math.sqrt(0.5)
NODE_SHAPES: Final = ("circle", "rectangle", "ellipse")
ANCHORS: Final = {"center": (0, 0), "north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0),
                  "north east": (1, -1), "north west": (-1, -1), "south east": (1, 1), "south west": (-1, 1)}
POSITIONS: Final = {"above": "south", "below": "north", "left": "east", "right": "west",
                    "above left": "south east", "above right": "south west",
                    "below left": "north east", "below right": "north west"}
NODE_POSITIONS: Final = {"midway": 0.5, "near start": 0.25, "near end": 0.75, "very near start": 0.125,
                         "very near end": 0.875, "at start": 0.0, "at end": 1.0}
MARKUP_RE: Final = re.compile(r"\\[A-Za-z]+\*?\{([^{}]*)\}")
SPACE_RE: Final = re.compile(r"\s+")
EVENT_RE: Final = re.compile(r"\\(?:(begin|end)\s*\{scope\}|(filldraw|draw|fill|path|clip|useasboundingbox|node|coordinate)"
                              r"(?![A-Za-z]))")
NODE_COMMANDS: Final = ("node", "coordinate")
FOREACH_RE: Final = re.compile(r"\\foreach\s+(\\[A-Za-z]+(?:\s*/\s*\\[A-Za-z]+)*)\s+in\s*")
MACRO_RE: Final = re.compile(r"\\[A-Za-z]+")
TIKZSET_RE: Final = re.compile(r"\\tikzset\s*\{")
TIKZSTYLE_RE: Final = re.compile(r"\\tikzstyle\s*\{([^}]*)\}\s*=\s*\[")
DEFINECOLOR_RE: Final = re.compile(r"\\definecolor\s*\{([^}]*)\}\s*\{([^}]*)\}\s*\{([^}]*)\}")
COLORLET_RE: Final = re.compile(r"\\colorlet\s*\{([^}]*)\}\s*\{([^}]*)\}")
PICTURE_RE: Final = re.compile(r"\\begin\s*\{tikzpicture\}")
DIMENSION_RE: Final = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+))\s*([a-z]{2})?\s*$")
PATH_TOKEN_RE: Final = re.compile(r"\s*(\+\+|\+|--|\|-|-\||\.\.|[A-Za-z]+|.)", re.S)
DASH_RE: Final = re.compile(r"(?:on|off)\s+([+-]?(?:\d+\.?\d*|\.\d+)\s*(?:[a-z]{2}(?![a-z]))?)")
BRACKETS: Final = {"(": ")", "[": "]", "{": "}"}
BRACKET_RE: Final = re.compile(r"[{}\[\]()]")
"""Any bracket, so text without one is split at its commas directly."""
PDF_LINK_KEY: Final = "SkAnnotationKey_URL"
PDF_DESTINATION_KEY: Final = "SkAnnotationKey_Define_Named_Dest"
PDF_JUMP_KEY: Final = "SkAnnotationKey_Link_Named_Dest"
LINK_SLACK: Final = 1.0
"""User units an element may reach past a PDF link rectangle and still be read as inside the link."""
BASE_ANCHORS: Final[dict[str, TextAnchor]] = {"base west": "start", "base": "middle", "base east": "end"}
TIKZ_FONT_COMMENT: Final = "font-family: "
"""Opens the comment after a TikZ text node that names its font, which LaTeX picks only by kind."""
TEX_FAMILIES: Final = {r"\sffamily": "sans-serif", r"\rmfamily": "serif", r"\ttfamily": "monospace"}
FONTSIZE_RE: Final = re.compile(r"\\fontsize\{([\d.]+)\}")
CLIP_TOLERANCE: Final = 1e-3
PDF_FEATURE: Final = "pdf"
PDF_INSTEAD: Final = "save SVG, PNG or JPEG instead, which the browser writes"
"""What to do instead where the drawing backend writes no PDF (CanvasKit in the browser)."""
"""The backend feature (``Backend.features``) PDF export needs."""
