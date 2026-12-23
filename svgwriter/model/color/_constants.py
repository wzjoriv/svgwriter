"""
Constants for ``svgwriter.model.color``: defaults, tables and patterns.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "CATEGORICAL_COLORMAPS",
    "COLORMAPS",
    "COLORMAP_PREVIEW",
    "COLORMAP_SAMPLES",
    "COLORMAP_SPACE",
    "STOP_DECIMALS",
    "A98_GAMMA",
    "A98_TO_XYZ",
    "BRADFORD_D50_TO_D65",
    "BRADFORD_D65_TO_D50",
    "CHANNEL_MAX",
    "COLOR_CHANNELS",
    "BLACK_NAMES",
    "CMYK_CHANNELS",
    "INK_TOLERANCE",
    "COMPACT_LIMIT",
    "EQUAL_DECIMALS",
    "FLOAT32_TOLERANCE",
    "GAMUT_EPSILON",
    "GAMUT_JND",
    "GAMUT_STEPS",
    "COLOR_SPACES",
    "CONTRAST_OFFSET",
    "CONVERT_CACHE",
    "COORD_TOLERANCE",
    "CSS_FUNCTIONS",
    "CSS_SPACE_NAMES",
    "DE2000_L_MID",
    "DE2000_L_WIDTH",
    "DE2000_POW7",
    "DE2000_ROTATION_ANGLE",
    "DE2000_ROTATION_CENTER",
    "DE2000_ROTATION_WIDTH",
    "DE2000_SC",
    "DE2000_SH",
    "DE2000_SL",
    "DE2000_T",
    "D50_WHITE",
    "DARK_LUMINANCE",
    "DEGREES",
    "DEVICE_CMYK",
    "FUNCTION_RE",
    "HEX_LONG",
    "HEX_SHORT",
    "IDENTITY",
    "ICC_FUNCTION",
    "ICC_RE",
    "LAB_EPSILON",
    "LAB_KAPPA",
    "LMS_TO_OKLAB",
    "LMS_TO_XYZ",
    "LUMA_WEIGHTS",
    "MIN_POSTERIZE_STEPS",
    "NAMED_TABLE",
    "PARSE_ONLY_NAMES",
    "SYSTEM_COLORS",
    "OKLAB_TO_LMS",
    "P3_TO_XYZ",
    "PERCENT_MAX",
    "PERCENT_REFERENCE",
    "POLAR_SPACES",
    "HUE_METHODS",
    "COLOR_SPACE_NAMES",
    "BUILTIN_PROFILES",
    "CSS_FALLBACK_SPACE",
    "PROFILE_SPACE_INTENT",
    "SPACE_PREVIEW_CELL",
    "SPACE_PREVIEW_STEPS",
    "REC2020_ALPHA",
    "REC2020_BETA",
    "REC2020_GAMMA",
    "REC2020_TO_XYZ",
    "SEPIA",
    "SRGB_DECODE_THRESHOLD",
    "SRGB_ENCODE_THRESHOLD",
    "SRGB_GAMMA",
    "SRGB_LINEAR_SLOPE",
    "SRGB_OFFSET",
    "SRGB_THRESHOLD",
    "SRGB_TO_XYZ",
    "XYZ_TO_LMS",
    "WHITE_POINT_ROOT",
    "XYZ_TO_SRGB",
]

NAMED_TABLE: Final = """
f0f8ff aliceblue
faebd7 antiquewhite
00ffff aqua cyan
7fffd4 aquamarine
f0ffff azure
f5f5dc beige
ffe4c4 bisque
000000 black
ffebcd blanchedalmond
0000ff blue
8a2be2 blueviolet
a52a2a brown
deb887 burlywood
5f9ea0 cadetblue
7fff00 chartreuse
d2691e chocolate
ff7f50 coral
6495ed cornflowerblue
fff8dc cornsilk
dc143c crimson
00008b darkblue
008b8b darkcyan
b8860b darkgoldenrod
a9a9a9 darkgray darkgrey
006400 darkgreen
bdb76b darkkhaki
8b008b darkmagenta
556b2f darkolivegreen
ff8c00 darkorange
9932cc darkorchid
8b0000 darkred
e9967a darksalmon
8fbc8f darkseagreen
483d8b darkslateblue
2f4f4f darkslategray darkslategrey
00ced1 darkturquoise
9400d3 darkviolet
ff1493 deeppink
00bfff deepskyblue
696969 dimgray dimgrey
1e90ff dodgerblue
b22222 firebrick
fffaf0 floralwhite
228b22 forestgreen
ff00ff fuchsia magenta
dcdcdc gainsboro
f8f8ff ghostwhite
ffd700 gold
daa520 goldenrod
808080 gray grey
008000 green
adff2f greenyellow
f0fff0 honeydew
ff69b4 hotpink
cd5c5c indianred
4b0082 indigo
fffff0 ivory
f0e68c khaki
e6e6fa lavender
fff0f5 lavenderblush
7cfc00 lawngreen
fffacd lemonchiffon
add8e6 lightblue
f08080 lightcoral
e0ffff lightcyan
fafad2 lightgoldenrodyellow
d3d3d3 lightgray lightgrey
90ee90 lightgreen
ffb6c1 lightpink
ffa07a lightsalmon
20b2aa lightseagreen
87cefa lightskyblue
778899 lightslategray lightslategrey
b0c4de lightsteelblue
ffffe0 lightyellow
00ff00 lime
32cd32 limegreen
faf0e6 linen
800000 maroon
66cdaa mediumaquamarine
0000cd mediumblue
ba55d3 mediumorchid
9370db mediumpurple
3cb371 mediumseagreen
7b68ee mediumslateblue
00fa9a mediumspringgreen
48d1cc mediumturquoise
c71585 mediumvioletred
191970 midnightblue
f5fffa mintcream
ffe4e1 mistyrose
ffe4b5 moccasin
ffdead navajowhite
000080 navy
fdf5e6 oldlace
808000 olive
6b8e23 olivedrab
ffa500 orange
ff4500 orangered
da70d6 orchid
eee8aa palegoldenrod
98fb98 palegreen
afeeee paleturquoise
db7093 palevioletred
ffefd5 papayawhip
ffdab9 peachpuff
cd853f peru
ffc0cb pink
dda0dd plum
b0e0e6 powderblue
800080 purple
663399 rebeccapurple
ff0000 red
bc8f8f rosybrown
4169e1 royalblue
8b4513 saddlebrown
fa8072 salmon
f4a460 sandybrown
2e8b57 seagreen
fff5ee seashell
a0522d sienna
c0c0c0 silver
87ceeb skyblue
6a5acd slateblue
708090 slategray slategrey
fffafa snow
00ff7f springgreen
4682b4 steelblue
d2b48c tan
008080 teal
d8bfd8 thistle
ff6347 tomato
40e0d0 turquoise
ee82ee violet
f5deb3 wheat
ffffff white
f5f5f5 whitesmoke
ffff00 yellow
9acd32 yellowgreen
"""
"""Each named color: its hex value, then every name it goes by."""
PARSE_ONLY_NAMES: Final = {"masooma": "green", "rosy": "purple", "rosa": "#ff7f96"}
"""Names that parse as a named color but are never listed or written."""
SYSTEM_COLORS: Final = {name.lower(): value for name, value in {
    "ActiveBorder": (196, 196, 196), "ActiveCaption": (0, 0, 128), "AppWorkspace": (0, 92, 92),
    "Background": (0, 92, 92), "ButtonFace": (223, 223, 223), "ButtonHighlight": (255, 255, 255),
    "ButtonShadow": (148, 148, 148), "ButtonText": (0, 0, 0), "CaptionText": (0, 0, 0), "GrayText": (148, 148, 148),
    "Highlight": (0, 0, 128), "HighlightText": (255, 255, 255), "InactiveBorder": (196, 196, 196),
    "InactiveCaption": (148, 148, 148), "InactiveCaptionText": (196, 196, 196), "InfoBackground": (255, 255, 225),
    "InfoText": (0, 0, 0), "Menu": (196, 196, 196), "MenuText": (0, 0, 0), "Scrollbar": (196, 196, 196),
    "ThreeDDarkShadow": (74, 74, 74), "ThreeDFace": (223, 223, 223), "ThreeDHighlight": (255, 255, 255),
    "ThreeDLightShadow": (255, 255, 255), "ThreeDShadow": (148, 148, 148), "Window": (223, 223, 223),
    "WindowFrame": (196, 196, 196), "WindowText": (0, 0, 0),
}.items()}
"""The CSS2 system colors SVG 1.1 accepts (``fill="ButtonFace"``), which follow the viewer's interface; a still
picture has none, so they take one neutral light theme. Keys are lower case, as the names are case-insensitive."""

CHANNEL_MAX: Final = 255
COLOR_CHANNELS: Final = 3
CMYK_CHANNELS: Final = ("c", "m", "y", "k")
"""The channels of ``"cmyk"`` colors: cyan, magenta, yellow and black ink."""
BLACK_NAMES: Final = frozenset({"k", "black"})
"""Channel names (any case) that are black ink, kept alone on its plate by perceptual operations."""
INK_TOLERANCE: Final = 1e-6
"""Ink at or below which a channel counts as empty, so a color is black ink only."""
COMPACT_LIMIT: Final = 4096
"""Largest 1-D alpha array checked for being uniform (and then kept as one float) when a color array is made."""
EQUAL_DECIMALS: Final = 9
"""Decimals channels and alpha are rounded to for ``==`` and ``hash``, so float noise does not split equal colors."""
FLOAT32_TOLERANCE: Final = 1e-6
"""How far apart ``float32`` channels (image pixels) may be and still compare equal."""
"""Channels of a color in any CSS color space, before alpha."""
GAMUT_JND: Final = 0.02
"""Just noticeable OKLab distance below which CSS Color 4 gamut mapping accepts a clipped color."""
GAMUT_EPSILON: Final = 0.0001
"""Chroma precision at which CSS Color 4 gamut mapping stops its search."""
GAMUT_STEPS: Final = 24
"""Fixed number of halvings of the chroma search, enough to reach the precision for any chroma."""
PERCENT_MAX: Final = 100.0
HEX_SHORT: Final = frozenset({3, 4})
HEX_LONG: Final = frozenset({6, 8})
DEGREES: Final = 360.0
SRGB_THRESHOLD: Final = 0.03928
SRGB_LINEAR_SLOPE: Final = 12.92
SRGB_OFFSET: Final = 0.055
SRGB_GAMMA: Final = 2.4
LUMA_WEIGHTS: Final = (0.2126, 0.7152, 0.0722)
FUNCTION_RE: Final = re.compile(r"^(rgba?|hsla?|hsva?|hwb|lab|lch|oklab|oklch|color|device-cmyk)\(\s*(.*?)\s*\)$")
ICC_RE: Final = re.compile(r"\s+(icc-color\([^)]*\))\s*$")
ICC_FUNCTION: Final = "icc-color("
"""How color text that is only an ICC color starts."""
DEVICE_CMYK: Final = "device-cmyk("
"""How the ink part of color text starts, alone or after an sRGB fallback."""

SRGB_DECODE_THRESHOLD: Final = 0.04045
SRGB_ENCODE_THRESHOLD: Final = 0.0031308
CONTRAST_OFFSET: Final = 0.05
DARK_LUMINANCE: Final = 0.179
"""Relative luminance below which black text has less contrast than white text."""

PERCENT_REFERENCE: Final = {
    "lab": (100.0, 125.0, 125.0), "lch": (100.0, 150.0, 1.0),
    "oklab": (1.0, 0.4, 0.4), "oklch": (1.0, 0.4, 1.0),
}
"""The value that 100% means for each channel of the CSS Color 4 lab-like functions."""
COLOR_SPACES: Final = frozenset({"srgb", "srgb-linear", "display-p3", "a98-rgb", "rec2020", "xyz", "xyz-d65",
                                 "xyz-d50"})
CSS_SPACE_NAMES: Final = {"xyz": "xyz-d65"}
"""``color()`` spaces CSS names differently from the color space they mean."""
COLOR_SPACE_NAMES: Final = {"srgb": "srgb", "srgb-linear": "srgb-linear", "display-p3": "display-p3",
                            "a98-rgb": "a98-rgb", "rec2020": "rec2020", "lab": "lab", "oklab": "oklab",
                            "xyz": "xyz-d65", "xyz-d65": "xyz-d65", "xyz-d50": "xyz-d50", "hsl": "hsl", "hwb": "hwb",
                            "lch": "lch", "oklch": "oklch"}
"""Each CSS ``color-mix()`` space name and the color space it means."""
CSS_FALLBACK_SPACE: Final = "oklch"
"""Where ``to_css()`` writes a color of a registered space CSS cannot name: it has no gamut, so nothing is lost."""
PROFILE_SPACE_INTENT: Final = "relative"
"""The LittleCMS intent of a color space made from an ICC profile: colorimetric, so values round-trip."""
SPACE_PREVIEW_STEPS: Final = 16
"""Swatches per channel in a color space's preview."""
SPACE_PREVIEW_CELL: Final = 10
"""The side of one preview swatch, in px."""
BUILTIN_PROFILES: Final = {"srgb": "sRGB", "display-p3": "Display P3"}
"""The built-in ICC profiles named after a LittleCMS built-in (``"coated-cmyk"`` is built separately)."""
POLAR_SPACES: Final = frozenset({"lch", "oklch"})
"""The lab-like spaces whose third channel is a hue in degrees."""
HUE_METHODS: Final = frozenset({"shorter", "longer", "increasing", "decreasing"})
"""The CSS Color 4 hue interpolation methods."""
CSS_FUNCTIONS: Final = frozenset({"lab", "lch", "oklab", "oklch"})
"""Spaces written by ``to_css`` as their own function rather than ``color(...)``."""
CONVERT_CACHE: Final = 4096
COORD_TOLERANCE: Final = 1e-6
"""How far outside ``0..1`` an sRGB channel may stray from rounding and still count as in gamut."""
WHITE_POINT_ROOT: Final = "xyz-d65"
"""The space every conversion passes through when no closer common space exists."""

SEPIA: Final = ((0.393, 0.769, 0.189), (0.349, 0.686, 0.168), (0.272, 0.534, 0.131))
"""The full-strength sepia matrix of the Filter Effects ``sepia()`` function."""
IDENTITY: Final = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
MIN_POSTERIZE_STEPS: Final = 2

DE2000_POW7: Final = 25.0 ** 7
DE2000_L_MID: Final = 50.0
DE2000_L_WIDTH: Final = 20.0
DE2000_SC: Final = 0.045
DE2000_SH: Final = 0.015
DE2000_SL: Final = 0.015
DE2000_T: Final = ((-0.17, 1.0, -30.0), (0.24, 2.0, 0.0), (0.32, 3.0, 6.0), (-0.20, 4.0, -63.0))
"""``(weight, multiple, offset)`` terms ``weight * cos(multiple * hue + offset)`` of the CIEDE2000 hue weighting ``T``."""
DE2000_ROTATION_CENTER: Final = 275.0
DE2000_ROTATION_WIDTH: Final = 25.0
DE2000_ROTATION_ANGLE: Final = 60.0

LAB_KAPPA: Final = 24389 / 27
LAB_EPSILON: Final = 216 / 24389
D50_WHITE: Final = (0.3457 / 0.3585, 1.0, (1.0 - 0.3457 - 0.3585) / 0.3585)
A98_GAMMA: Final = 563 / 256
REC2020_ALPHA: Final = 1.09929682680944
REC2020_BETA: Final = 0.018053968510807
REC2020_GAMMA: Final = 1 / 0.45

SRGB_TO_XYZ: Final = ((0.41239079926595934, 0.357584339383878, 0.1804807884018343),
                      (0.21263900587151027, 0.715168678767756, 0.07219231536073371),
                      (0.01933081871559182, 0.11919477979462598, 0.9505321522496607))
XYZ_TO_SRGB: Final = ((3.2409699419045226, -1.537383177570094, -0.4986107602930034),
                      (-0.9692436362808796, 1.8759675015077202, 0.04155505740717559),
                      (0.05563007969699366, -0.20397695888897652, 1.0569715142428786))
P3_TO_XYZ: Final = ((0.4865709486482162, 0.26566769316909306, 0.1982172852343625),
                    (0.2289745640697488, 0.6917385218365064, 0.079286914093745),
                    (0.0, 0.04511338185890264, 1.043944368900976))
A98_TO_XYZ: Final = ((0.5766690429101305, 0.1855582379065463, 0.1882286462349947),
                     (0.29734497525053605, 0.6273635662554661, 0.0752914584939978),
                     (0.02703136138641234, 0.07068885253582723, 0.9913375368376388))
REC2020_TO_XYZ: Final = ((0.6369580483012914, 0.14461690358620832, 0.1688809751641721),
                         (0.2627002120112671, 0.6779980715188708, 0.05930171646986196),
                         (0.0, 0.028072693049087428, 1.060985057710791))
BRADFORD_D65_TO_D50: Final = ((1.0479298208405488, 0.022946793341019088, -0.05019222954313557),
                              (0.029627815688159344, 0.990434484573249, -0.01707382502938514),
                              (-0.009243058152591178, 0.015055144896577895, 0.7518742899580008))
BRADFORD_D50_TO_D65: Final = ((0.9554734527042182, -0.023098536874261423, 0.0632593086610217),
                              (-0.028369706963208136, 1.0099954580058226, 0.021041398966943008),
                              (0.012314001688319899, -0.020507696433477912, 1.3303659366080753))
XYZ_TO_LMS: Final = ((0.8190224379967030, 0.3619062600528904, -0.1288737815209879),
                     (0.0329836539323885, 0.9292868615863434, 0.0361446663506424),
                     (0.0481771893596242, 0.2642395317527308, 0.6335478284694309))
LMS_TO_XYZ: Final = ((1.2268798758459243, -0.5578149944602171, 0.2813910456659647),
                     (-0.0405757452148008, 1.1122868032803170, -0.0717110580655164),
                     (-0.0763729366746601, -0.4214933324022432, 1.5869240198367816))
LMS_TO_OKLAB: Final = ((0.2104542683093140, 0.7936177747023054, -0.0040720430116193),
                       (1.9779985324311684, -2.4285922420485799, 0.4505937096174110),
                       (0.0259040424655478, 0.7827717124575296, -0.8086757660377414))
OKLAB_TO_LMS: Final = ((1.0, 0.3963377773761749, 0.2158037573099136),
                       (1.0, -0.1055613458156586, -0.0638541728258133),
                       (1.0, -0.0894841775298119, -1.2914855480194092))

COLORMAPS: Final[dict[str, tuple[str, ...]]] = {
    "viridis": ("#440154", "#482878", "#3e4989", "#31688e", "#26828e", "#1f9e89", "#35b779", "#6ece58",
                "#b5de2b", "#fde725"),
    "plasma": ("#0d0887", "#46039f", "#7201a8", "#9c179e", "#bd3786", "#d8576b", "#ed7953", "#fb9f3a",
               "#fdca26", "#f0f921"),
    "inferno": ("#000004", "#1b0c41", "#4a0c6b", "#781c6d", "#a52c60", "#cf4446", "#ed6925", "#fb9b06",
                "#f7d13d", "#fcffa4"),
    "magma": ("#000004", "#180f3d", "#440f76", "#721f81", "#9e2f7f", "#cd4071", "#f1605d", "#fd9668",
              "#feca8d", "#fcfdbf"),
    "cividis": ("#00224e", "#123570", "#3b496c", "#575d6d", "#707173", "#8a8678", "#a59c74", "#c3b369",
                "#e1cc55", "#fee838"),
    "turbo": ("#30123b", "#4662d7", "#36aaf9", "#1ae4b6", "#72fe5e", "#c8ef34", "#faba39", "#f66b19",
              "#ca2a04", "#7a0403"),
    "grays": ("#000000", "#ffffff"),
    "blues": ("#f5f5f5", "#c9dcf6", "#a0c2f4", "#7aa8ee", "#588ce3", "#3b71d3", "#2456bd", "#133ca2", "#092482"),
    "greens": ("#f5f5f5", "#c9e2cd", "#9fcea6", "#76b980", "#4ea35c", "#238c3b", "#007419", "#005c00", "#004400"),
    "reds": ("#f5f5f5", "#f9cfc8", "#f8a99e", "#f08277", "#e25c55", "#ce3336", "#b5001b", "#980001", "#780000"),
    "oranges": ("#f5f5f5", "#f4d8c4", "#f1bb95", "#eb9e69", "#e0813f", "#d26509", "#bf4a00", "#a83200", "#8e1e00"),
    "purples": ("#f5f5f5", "#ddd5f1", "#c5b6eb", "#ad98e2", "#947bd6", "#7c60c5", "#6446af", "#4d2e95", "#371778"),
    "red_blue": ("#800613", "#a43a37", "#c16761", "#d79690", "#e6c6c2", "#f5f5f5", "#bfd0e7", "#87acdb", "#5287c9",
                 "#1e62b1", "#003e8f"),
    "cool_warm": ("#305eb7", "#4b79cf", "#6c94dd", "#93afe3", "#bbcae4", "#e7e4e3", "#e2c0b9", "#dd9c8e", "#d37866",
                  "#c15643", "#a83825"),
    "brown_teal": ("#6d3800", "#8e5929", "#ab7d58", "#c5a48a", "#dcccc0", "#f5f5f5", "#bfd5d3", "#85b7b3", "#499893",
                   "#007873", "#005854"),
    "purple_green": ("#63287a", "#834c9a", "#a174b6", "#bd9ecc", "#d8c9df", "#f5f5f5", "#c1d6c4", "#8ab993", "#549b65",
                     "#177b3b", "#005b16"),
    "phase": ("#e68485", "#e08d5d", "#cc9c42", "#a9ab4a", "#7bb76e", "#43bd99", "#14bbc2", "#43b2e1", "#78a5ef",
              "#a497ea", "#c68bd3", "#dd84af", "#e68485"),
    "day_night": ("#e4e4e4", "#abbbdc", "#7993ce", "#506fb9", "#32519e", "#203a7f", "#192d5e", "#1b2640", "#242424",
                  "#3c1d1a", "#561817", "#721c1d", "#91312f", "#ae534e", "#c77e78", "#d9afab", "#e4e4e4"),
}
"""The built-in smooth colormaps, as evenly spaced colors blended in sRGB.

Perceptual (``viridis``, ``plasma``, ``inferno``, ``magma``, ``cividis``, ``turbo``) and ``grays``; single-hue
sequential (``blues``, ``greens``, ``reds``, ``oranges``, ``purples``: pale to deep); diverging around a pale middle
(``red_blue``, ``cool_warm``, ``brown_teal``, ``purple_green``); cyclic, ending where they start (``phase``: every
hue at one lightness, for angles; ``day_night``: pale, through blue to dark and back through red). The sequential,
diverging and cyclic colormaps are sampled from even steps of OKLCH lightness and chroma.
"""
CATEGORICAL_COLORMAPS: Final[dict[str, tuple[str, ...]]] = {
    "categories": ("#3a81d7", "#eb883b", "#25984d", "#bb8aef", "#ca5551", "#ca9d33", "#0099a3", "#e97ab2",
                   "#6f8d2a", "#808080"),
    "colorblind": ("#e69f00", "#56b4e9", "#009e73", "#f0e442", "#0072b2", "#d55e00", "#cc79a7", "#000000"),
    "pastel": ("#b6d7ff", "#f9c9a9", "#b4e2bc", "#dfc9fa", "#ffc3bd", "#e9d1a0", "#9de3e6", "#f9c2db", "#caddab",
               "#d4d4d4"),
}
"""The built-in categorical colormaps: distinct colors in equal hard-edged bands, so ``n`` categories numbered
``0 .. n - 1`` each take one color (``svg.batch.colormap("categories", codes)``)."""
COLORMAP_SPACE: Final = "oklch"
"""The color space colormaps blend in unless told otherwise."""
COLORMAP_SAMPLES: Final = 4
"""Extra gradient stops read between each pair of colormap colors."""
COLORMAP_PREVIEW: Final = (120.0, 16.0)
"""Width and height of a colormap's preview bar."""
STOP_DECIMALS: Final = 4
"""Decimals of gradient stop offsets and ends."""
