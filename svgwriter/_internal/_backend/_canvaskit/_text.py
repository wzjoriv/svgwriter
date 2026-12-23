"""
``skia.Typeface``, ``skia.Font``, ``skia.FontStyle``, ``skia.FontArguments`` and ``skia.FontMgr`` over CanvasKit.

A typeface is made from font bytes: CanvasKit gets a standalone file once, and its tables stay in Python. Glyph
ids, advances, bounds and metrics come from CanvasKit and are kept per face and size, so each glyph crosses once.
Glyph outlines are drawn by HarfBuzz from the same bytes. The browser has no installed fonts: the font manager
holds the families registered with ``svg.registry.font``, the bundled DejaVu Sans first, which also stands in
for generic and unknown names. A variable face is set to a position by instancing it with fontTools, since
CanvasKit cannot.
"""

from __future__ import annotations

import enum
import itertools
import weakref
from collections import OrderedDict
from collections.abc import Iterable, Iterator, Sequence
from typing import Any, Final

from ._adapter import FontSpec, Metrics
from ._path import Path
from ._pixels import Data
from ._support import Partial, adapter, unsupported
from ._tables import Axis, FaceTables, read_tables, tag_name, tag_number
from ._values import Rect

__all__ = ["NO_FONTS", "Font", "FontArguments", "FontHinting", "FontMetrics", "FontMgr", "FontStyle", "FontStyleSet", "Typeface"]

NO_FONTS: Final = ("no fonts are registered, and the browser has none installed: register a font file with "
                   "svg.registry.font(data) or fetch one with await svg.fonts.fetch(url)")
DEFAULT_SIZE: Final = 12.0
MEASURED_FONTS: Final = 256
"""How many font sizes keep their measured glyphs, least recently used dropped first."""
X_PROBE: Final = "x"
CAP_PROBE: Final = "H"
SLANT_STYLES: Final = ("normal", "italic", "oblique")
NORMAL_WEIGHT: Final = 400
NORMAL_WIDTH: Final = 5
BOLD_WEIGHT: Final = 700
COLLECTION_MAGIC: Final = b"ttcf"
FIRST_ID: Final = 1 << 40
"""Typeface ids start here, apart from skia's, as caches keyed by them may outlive a switch of backend."""

_ids = itertools.count(FIRST_ID)


class FontHinting(enum.IntEnum):
    """How much glyph outlines are fitted to the pixel grid; CanvasKit fonts here always draw unhinted."""

    kNone = 0
    kSlight = 1
    kNormal = 2
    kFull = 3


class FontStyle(Partial):
    """A weight, width and slant, as ``skia.FontStyle``."""

    __slots__ = ("_slant", "_weight", "_width")

    class Slant(enum.IntEnum):
        """Upright, italic or oblique."""

        kUpright_Slant = 0
        kItalic_Slant = 1
        kOblique_Slant = 2

    kUpright_Slant = Slant.kUpright_Slant
    kItalic_Slant = Slant.kItalic_Slant
    kOblique_Slant = Slant.kOblique_Slant

    def __init__(self, weight: int = NORMAL_WEIGHT, width: int = NORMAL_WIDTH, slant: Any = Slant.kUpright_Slant,
                 ) -> None:
        self._weight, self._width, self._slant = int(weight), int(width), FontStyle.Slant(int(slant))

    @classmethod
    def Normal(cls) -> FontStyle:
        """Weight 400, upright."""
        return cls()

    @classmethod
    def Bold(cls) -> FontStyle:
        """Weight 700, upright."""
        return cls(BOLD_WEIGHT)

    @classmethod
    def Italic(cls) -> FontStyle:
        """Weight 400, italic."""
        return cls(slant=cls.Slant.kItalic_Slant)

    @classmethod
    def BoldItalic(cls) -> FontStyle:
        """Weight 700, italic."""
        return cls(BOLD_WEIGHT, slant=cls.Slant.kItalic_Slant)

    def weight(self) -> int:
        """The weight, 100 to 900 for most fonts."""
        return self._weight

    def width(self) -> int:
        """The width class, 1 to 9 with 5 normal."""
        return self._width

    def slant(self) -> FontStyle.Slant:
        """The slant."""
        return self._slant

    def __eq__(self, other: object) -> bool:
        return isinstance(other, FontStyle) and (self._weight, self._width, self._slant) == (
            other._weight, other._width, other._slant)

    def __hash__(self) -> int:
        return hash((self._weight, self._width, self._slant))

    def __repr__(self) -> str:
        return f"FontStyle({self._weight}, {self._width}, {self._slant!s})"


class _Coordinate(Partial):
    """One axis value of a variation position."""

    __slots__ = ("axis", "value")

    def __init__(self, axis: int, value: float) -> None:
        self.axis, self.value = int(axis), float(value)

    def __repr__(self) -> str:
        return f"Coordinate(axis={self.axis}, value={self.value:g})"


class _Coordinates(list[_Coordinate]):
    """The axis values of a variation position."""


class _VariationPosition(Partial):
    """Axis values to set a variable face to."""

    __slots__ = ("_coordinates",)
    Coordinate = _Coordinate
    Coordinates = _Coordinates

    def __init__(self, coordinates: Iterable[_Coordinate] = ()) -> None:
        self._coordinates = list(coordinates)

    def values(self) -> dict[str, float]:
        """The axis values by tag."""
        return {tag_name(coordinate.axis): coordinate.value for coordinate in self._coordinates}


class FontArguments(Partial):
    """What to open a face with: its variation position, as ``skia.FontArguments``."""

    __slots__ = ("_position",)
    VariationPosition = _VariationPosition

    def __init__(self) -> None:
        self._position = _VariationPosition()

    def setVariationDesignPosition(self, position: _VariationPosition) -> None:
        """Set the face's axis values."""
        self._position = position

    def getVariationDesignPosition(self) -> _VariationPosition:
        """The face's axis values."""
        return self._position


class _Axis(Partial):
    """One variation axis, as ``skia.FontParameters.Variation.Axis``; its default is ``getattr(axis, "def")``."""

    __slots__ = ("_hidden", "def", "max", "min", "tag")

    def __init__(self, axis: Axis) -> None:
        self.tag, self.min, self.max, self._hidden = tag_number(axis.tag), axis.minimum, axis.maximum, axis.hidden
        setattr(self, "def", axis.default)

    def isHidden(self) -> bool:
        """Whether the axis is kept from users."""
        return self._hidden

    def __repr__(self) -> str:
        return f"Axis(tag={tag_name(self.tag)}, min={self.min:g}, def={getattr(self, 'def'):g}, max={self.max:g})"


class Typeface(Partial):
    """One face of a font, as ``skia.Typeface``; ``Typeface(family, style)`` picks a registered one."""

    __slots__ = ("__weakref__", "_clones", "_data", "_face", "_family", "_glyphs", "_handle", "_id", "_kept",
                 "_origin", "_outlines", "_position")

    def __new__(cls, familyName: str | None = None, fontStyle: FontStyle | None = None) -> Typeface:  # noqa: N803
        found = FontMgr.RefDefault().legacyMakeTypeface(familyName or "", fontStyle or FontStyle())
        if found is None:
            raise LookupError(NO_FONTS)
        return found

    @classmethod
    def _made(cls, data: bytes, face: FaceTables, handle: Any, owned: bool = True) -> Typeface:
        made = object.__new__(cls)
        made._data, made._face, made._handle, made._id = data, face, handle, next(_ids)
        made._family = None
        made._glyphs = {}
        made._outlines = None
        made._origin, made._position, made._kept = None, {}, None
        made._clones = {}
        if owned:
            weakref.finalize(made, adapter().release, handle)
        return made

    @classmethod
    def MakeFromData(cls, data: Data | bytes, index: int = 0) -> Typeface | None:
        """Face *index* of a font file's bytes, or None when they are not a font CanvasKit reads.

        Parameters
        ----------
        data : Data or bytes
            A TrueType or OpenType font, or a collection of them.
        index : int, optional
            The face of a collection. Defaults to 0.

        Returns
        -------
        Typeface or None
            The face.
        """
        blob = bytes(data)
        face = read_tables(blob, index)
        if face is None:
            return None
        if blob[:len(COLLECTION_MAGIC)] == COLLECTION_MAGIC:
            from ..._typography._sfnt import collection_member

            blob = collection_member(blob, index)
        handle = adapter().make_typeface(blob)
        return None if handle is None else cls._made(blob, face, handle)

    @classmethod
    def MakeDefault(cls) -> Typeface:
        """The face text falls back to: the regular face of the bundled family (the first registered)."""
        return cls()

    def uniqueID(self) -> int:
        """A number no other face has in this session."""
        return self._id

    def getFamilyName(self) -> str:
        """The family name, as CanvasKit reads it."""
        if self._family is None:
            self._family = adapter().family_name(self._handle)
        return self._family

    def fontStyle(self) -> FontStyle:
        """The weight, width and slant the OS/2 table gives."""
        face = self._face
        return FontStyle(face.weight, face.width, face.slant)

    def isBold(self) -> bool:
        """Whether the weight is 600 or more."""
        return self._face.weight >= BOLD_WEIGHT - 100

    def isItalic(self) -> bool:
        """Whether the face slants."""
        return self._face.slant != FontStyle.Slant.kUpright_Slant

    def getUnitsPerEm(self) -> int:
        """The font units in one em."""
        return self._face.units_per_em

    def countGlyphs(self) -> int:
        """How many glyphs the face has."""
        return self._face.glyph_count

    def countTables(self) -> int:
        """How many tables the face has."""
        return len(self._face.tables)

    def getTableTags(self) -> list[int]:
        """The tags of the face's tables, as numbers."""
        return [tag_number(tag) for tag in self._face.tables]

    def getTableData(self, tag: int) -> bytes:
        """The table *tag*, empty when the face has none."""
        return self._face.tables.get(tag_name(tag), b"")

    def copyTableData(self, tag: int) -> Data | None:
        """The table *tag*, or None when the face has none."""
        found = self._face.tables.get(tag_name(tag))
        return None if found is None else Data(found)

    def getVariationDesignParameters(self) -> list[_Axis]:
        """The variation axes; empty for a static face."""
        return [_Axis(axis) for axis in (self._origin or self)._face.axes]

    def getVariationDesignPosition(self) -> _Coordinates:
        """The value of each variation axis; empty for a static face."""
        axes = (self._origin or self)._face.axes
        return _Coordinates(_Coordinate(tag_number(axis.tag), self._position.get(axis.tag, axis.default))
                            for axis in axes)

    def makeClone(self, arguments: FontArguments) -> Typeface:
        """The face set to the variation position of *arguments*, made static with fontTools.

        CanvasKit cannot set a variable font's axes, so the position is instanced into a static font; a font
        fontTools cannot instance keeps its default position.

        Raises
        ------
        ImportError
            If fontTools is not installed.
        """
        origin = self._origin or self
        position = {axis.tag: axis.default for axis in origin._face.axes}
        position.update(self._position)
        position.update({tag: value for tag, value in arguments.getVariationDesignPosition().values().items()
                         if tag in position})
        if all(position[axis.tag] == axis.default for axis in origin._face.axes):
            return origin
        key = tuple(sorted(position.items()))
        if key not in origin._clones:
            try:
                import fontTools  # noqa: F401
            except ImportError:
                raise unsupported("setting a variable font's axes without fontTools (micropip.install('fonttools'))",
                                  None) from None
            from ..._typography._font_match import static_instance

            static = static_instance(origin, position)
            if static is None:
                return origin
            clone = Typeface._made(static._data, static._face, static._handle, owned=False)
            clone._origin, clone._position, clone._kept = origin, position, static
            origin._clones[key] = clone
        return origin._clones[key]

    def _glyph_ids(self, text: str) -> list[int]:
        """The glyph id of each code point, asking CanvasKit only for new ones."""
        known = self._glyphs
        fresh = "".join(dict.fromkeys(char for char in text if char not in known))
        if fresh:
            known.update(zip(fresh, adapter().glyph_ids(self._handle, fresh), strict=True))
        return [known[char] for char in text]

    def _outline_font(self) -> Any:
        """A HarfBuzz font over the face's bytes, for glyph outlines."""
        if self._outlines is None:
            from ..._typography._shaping import harfbuzz

            hb = harfbuzz()
            if hb is None:
                from ..._platform import missing

                raise missing("harfbuzz", "glyph outlines in the browser")
            self._outlines = hb.Font(hb.Face(self._data))
        return self._outlines

    def _color_glyph(self, glyph: int) -> bool:
        """Whether *glyph* is drawn in color (COLR layers or paint), so it has no plain outline, as in skia."""
        face = self._outline_font().face
        if not (face.has_color_layers or face.has_color_paint):
            return False
        return bool(face.get_glyph_color_layers(glyph)) or bool(face.glyph_has_color_paint(glyph))

    def __repr__(self) -> str:
        return f"Typeface({self.getFamilyName()!r}, {self.fontStyle()!r})"


class _Pen:
    """Collects a HarfBuzz outline into a path, scaled, skewed and flipped to y down."""

    def __init__(self, scale_x: float, scale_y: float, skew: float) -> None:
        self.path = Path()
        self._sx, self._sy, self._skew = scale_x, scale_y, skew

    def _at(self, point: tuple[float, float]) -> tuple[float, float]:
        y = -point[1] * self._sy
        return point[0] * self._sx + self._skew * y, y

    def moveTo(self, point: tuple[float, float]) -> None:  # noqa: N802
        self.path.moveTo(*self._at(point))

    def lineTo(self, point: tuple[float, float]) -> None:  # noqa: N802
        self.path.lineTo(*self._at(point))

    def qCurveTo(self, *points: tuple[float, float]) -> None:  # noqa: N802
        self.path.quadTo(*self._at(points[0]), *self._at(points[1]))

    def curveTo(self, *points: tuple[float, float]) -> None:  # noqa: N802
        self.path.cubicTo(*self._at(points[0]), *self._at(points[1]), *self._at(points[2]))

    def closePath(self) -> None:  # noqa: N802
        self.path.close()


class FontMetrics(Partial):
    """A font's vertical metrics at its size, as ``skia.FontMetrics``; negative is above the baseline."""

    __slots__ = ("fAscent", "fAvgCharWidth", "fBottom", "fCapHeight", "fDescent", "fFlags", "fLeading",
                 "fMaxCharWidth", "fStrikeoutPosition", "fStrikeoutThickness", "fTop", "fUnderlinePosition",
                 "fUnderlineThickness", "fXHeight", "fXMax", "fXMin")

    def __init__(self, font: Font, measured: Metrics) -> None:
        face = font.getTypeface()._face
        size = font.getSize()
        scale = size / face.units_per_em
        left, top, right, bottom = measured.bounds or (0.0, measured.ascent, 0.0, measured.descent)
        self.fFlags = 0
        self.fTop, self.fAscent, self.fDescent, self.fBottom = top, measured.ascent, measured.descent, bottom
        self.fLeading = measured.leading
        self.fAvgCharWidth = face.average_width * scale
        self.fMaxCharWidth = right - left
        self.fXMin, self.fXMax = left, right
        self.fXHeight = face.x_height * scale or font._probe_height(X_PROBE)
        self.fCapHeight = face.cap_height * scale or font._probe_height(CAP_PROBE)
        self.fUnderlineThickness, self.fUnderlinePosition = measured.underline or (0.0, 0.0)
        self.fStrikeoutThickness, self.fStrikeoutPosition = measured.strikeout or (0.0, 0.0)


class _Measured:
    """The advances, bounds and metrics CanvasKit gave for one font size."""

    __slots__ = ("bounds", "metrics", "widths")

    def __init__(self) -> None:
        self.widths: dict[int, float] = {}
        self.bounds: dict[int, tuple[float, float, float, float]] = {}
        self.metrics: Metrics | None = None


_MEASURED: OrderedDict[tuple[int, float, float, float], _Measured] = OrderedDict()


class Font(Partial):
    """A typeface at a size, as ``skia.Font``."""

    __slots__ = ("_scale_x", "_size", "_skew_x", "_typeface")

    def __init__(self, typeface: Typeface | None = None, size: float = DEFAULT_SIZE, scaleX: float = 1.0,  # noqa: N803
                 skewX: float = 0.0) -> None:  # noqa: N803
        self._typeface, self._size = typeface, float(size)
        self._scale_x, self._skew_x = float(scaleX), float(skewX)

    def getTypeface(self) -> Typeface:
        """The face, the default one when none was given."""
        if self._typeface is None:
            self._typeface = Typeface()
        return self._typeface

    def setTypeface(self, typeface: Typeface | None) -> None:
        """Draw with *typeface*."""
        self._typeface = typeface

    def getSize(self) -> float:
        """The size."""
        return self._size

    def setSize(self, size: float) -> None:
        """Set the size."""
        self._size = float(size)

    def getScaleX(self) -> float:
        """The horizontal scale."""
        return self._scale_x

    def setScaleX(self, scale: float) -> None:
        """Set the horizontal scale."""
        self._scale_x = float(scale)

    def getSkewX(self) -> float:
        """The horizontal skew."""
        return self._skew_x

    def setSkewX(self, skew: float) -> None:
        """Set the horizontal skew."""
        self._skew_x = float(skew)

    def setLinearMetrics(self, linear: bool) -> None:
        """Accepted for skia's interface: CanvasKit fonts here always measure with linear (unhinted) advances."""

    def setHinting(self, hinting: object) -> None:
        """Accepted for skia's interface: CanvasKit fonts here always draw unhinted."""

    def isEmbolden(self) -> bool:
        """Always False: CanvasKit fonts here are never emboldened."""
        return False

    def makeWithSize(self, size: float) -> Font:
        """A copy at *size*."""
        return Font(self._typeface, size, self._scale_x, self._skew_x)

    def spec(self) -> FontSpec:
        """The font as plain values for the adapter."""
        return FontSpec(self.getTypeface(), self._size, self._scale_x, self._skew_x)

    def _measured(self) -> _Measured:
        key = (self.getTypeface()._id, self._size, self._scale_x, self._skew_x)
        found = _MEASURED.get(key)
        if found is None:
            found = _MEASURED[key] = _Measured()
            if len(_MEASURED) > MEASURED_FONTS:
                _MEASURED.popitem(last=False)
        else:
            _MEASURED.move_to_end(key)
        return found

    def textToGlyphs(self, text: str) -> list[int]:
        """The glyph id of each code point, 0 where the face has none."""
        return self.getTypeface()._glyph_ids(text)

    def unicharToGlyph(self, code: int) -> int:
        """The glyph id of one code point, 0 when the face has none."""
        return self.getTypeface()._glyph_ids(chr(code))[0]

    def countText(self, text: str) -> int:
        """How many glyphs *text* gives."""
        return len(text)

    def getWidths(self, glyphs: Sequence[int], paint: Any = None) -> list[float]:
        """The advance of each glyph."""
        widths = self._measured().widths
        fresh = list(dict.fromkeys(glyph for glyph in glyphs if glyph not in widths))
        if fresh:
            widths.update(zip(fresh, adapter().glyph_widths(self.spec(), fresh), strict=True))
        return [widths[glyph] for glyph in glyphs]

    def _edges(self, glyphs: Sequence[int]) -> list[tuple[float, float, float, float]]:
        bounds = self._measured().bounds
        fresh = list(dict.fromkeys(glyph for glyph in glyphs if glyph not in bounds))
        if fresh:
            values = adapter().glyph_bounds(self.spec(), fresh)
            bounds.update((glyph, (values[4 * index], values[4 * index + 1], values[4 * index + 2],
                                   values[4 * index + 3])) for index, glyph in enumerate(fresh))
        return [bounds[glyph] for glyph in glyphs]

    def getBounds(self, glyphs: Sequence[int], paint: Any = None) -> list[Rect]:
        """The ink bounds of each glyph, origin on the baseline."""
        return [Rect(*edges) for edges in self._edges(glyphs)]

    def measureText(self, text: str, encoding: Any = None, bounds: Rect | None = None, paint: Any = None) -> float:
        """The summed advances of *text*."""
        return float(sum(self.getWidths(self.textToGlyphs(text))))

    def getMetrics(self) -> FontMetrics:
        """The vertical metrics at this size."""
        measured = self._measured()
        if measured.metrics is None:
            measured.metrics = adapter().font_metrics(self.spec())
        return FontMetrics(self, measured.metrics)

    def getSpacing(self) -> float:
        """The recommended distance between baselines."""
        metrics = self.getMetrics()
        return metrics.fDescent - metrics.fAscent + metrics.fLeading

    def _probe_height(self, char: str) -> float:
        """How far the outline of *char* rises above the baseline; 0 without the glyph."""
        glyph = self.unicharToGlyph(ord(char))
        if not glyph:
            return 0.0
        typeface = self.getTypeface()
        extents = typeface._outline_font().get_glyph_extents(glyph)
        return 0.0 if extents is None else extents.y_bearing * self._size / typeface.getUnitsPerEm()

    def getPath(self, glyph: int) -> Path | None:
        """The outline of *glyph* at this size on the baseline; empty for a color glyph, None past the face's."""
        typeface = self.getTypeface()
        if not 0 <= glyph < max(typeface.countGlyphs(), 1):
            return None
        scale = self._size / typeface.getUnitsPerEm()
        pen = _Pen(scale * self._scale_x, scale, -self._skew_x)
        outlines = typeface._outline_font()
        if not typeface._color_glyph(glyph):
            outlines.draw_glyph_with_pen(glyph, pen)
        return pen.path

    def getPaths(self, glyphs: Sequence[int]) -> list[Path | None]:
        """The outline of each glyph."""
        return [self.getPath(glyph) for glyph in glyphs]

    def __repr__(self) -> str:
        return f"Font({self.getTypeface()!r}, {self._size:g})"


def _registered() -> Iterator[tuple[str, Typeface, Any]]:
    """``(family, typeface, CSS descriptors)`` of every registered face, in registration order."""
    from ..._presets import FONTS

    for family in FONTS.list():
        for typeface, style in FONTS.faces(family):
            if isinstance(typeface, Typeface):
                yield family, typeface, style


def _best(faces: list[tuple[Typeface, Any]], style: FontStyle) -> Typeface | None:
    """The face CSS font matching picks for *style*, or None without faces."""
    if not faces:
        return None
    from ..._typography._font_match import match_rank

    wanted = SLANT_STYLES[int(style.slant())]
    return min(faces, key=lambda entry: match_rank(entry[1], style.weight(), wanted))[0]


class FontStyleSet(Partial):
    """The faces of one family, as ``skia.FontStyleSet``."""

    __slots__ = ("_faces",)

    def __init__(self, faces: list[tuple[Typeface, Any]]) -> None:
        self._faces = faces

    def count(self) -> int:
        """How many faces."""
        return len(self._faces)

    def __len__(self) -> int:
        return len(self._faces)

    def getStyle(self, index: int) -> tuple[FontStyle, str]:
        """The style of face *index* and its style name."""
        from ..._typography._font_names import family_names

        typeface = self._faces[index][0]
        return typeface.fontStyle(), family_names(typeface)[1]

    def createTypeface(self, index: int) -> Typeface:
        """Face *index*."""
        return self._faces[index][0]

    def matchStyle(self, style: FontStyle) -> Typeface | None:
        """The face closest to *style*."""
        return _best(self._faces, style)


class FontMgr(Partial):
    """The fonts text can find, as ``skia.FontMgr``: in the browser, only the registered families.

    The built-in families come first, so the bundled DejaVu Sans is family 0: the face of generic names
    (``sans-serif``, ``serif``, ...), of families that are not registered, and the first fallback for
    characters a family lacks.
    """

    __slots__ = ()

    @classmethod
    def RefDefault(cls) -> FontMgr:
        """The font manager."""
        return _MANAGER

    def _faces(self, family: str) -> list[tuple[Typeface, Any]]:
        lowered = family.lower()
        return [(typeface, style) for name, typeface, style in _registered() if name.lower() == lowered]

    def countFamilies(self) -> int:
        """How many families are registered."""
        return len(self._families())

    def _families(self) -> list[str]:
        return list(dict.fromkeys(name for name, _, _ in _registered()))

    def getFamilyName(self, index: int) -> str:
        """The name of family *index*."""
        return self._families()[index]

    def matchFamily(self, family: str | None) -> FontStyleSet:
        """The faces of *family*, none when it is not registered."""
        return FontStyleSet(self._faces(family or ""))

    def matchFamilyStyle(self, family: str | None, style: FontStyle) -> Typeface | None:
        """The face of *family* closest to *style*, or None when the family is not registered."""
        return _best(self._faces(family or ""), style)

    def legacyMakeTypeface(self, family: str | None, style: FontStyle) -> Typeface | None:
        """The face of *family* closest to *style*, else the first family's (the bundled one); None without any."""
        found = self.matchFamilyStyle(family, style)
        if found is None:
            families = self._families()
            found = _best(self._faces(families[0]), style) if families else None
        return found

    def matchFamilyStyleCharacter(self, family: str | None, style: FontStyle, bcp47: Sequence[str],
                                  character: int) -> Typeface | None:
        """A registered face with a glyph for *character*, *family* first; None when none has one."""
        names: list[str] = [*([family] if family else []), *self._families()]
        for name in dict.fromkeys(names):
            faces = self._faces(name)
            best = _best(faces, style)
            for typeface in sorted((typeface for typeface, _ in faces), key=lambda typeface: typeface is not best):
                if typeface._glyph_ids(chr(character))[0]:
                    return typeface
        return None

    def makeFromData(self, data: Data | bytes, index: int = 0) -> Typeface | None:
        """Face *index* of a font file's bytes, as :meth:`Typeface.MakeFromData`."""
        return Typeface.MakeFromData(data, index)


_MANAGER: Final = FontMgr()
