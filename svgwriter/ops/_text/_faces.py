"""
``Face`` and ``FaceMetrics``: one style of a typeface, its descriptors, metrics and file.
"""

from __future__ import annotations

import base64
import dataclasses
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..._internal._backend import lazy_backend
from ..._internal._pictured import Pictured
from ..._internal._typography._font_constants import (
    AXIS_WEIGHT,
    FONT_MIME,
    REGULAR_SUBFAMILY,
    STANDALONE_SUFFIXES,
)
from ..._internal._typography._font_match import FaceStyle, FontStyle, Range, axis_tag, layout_font
from ..._internal._typography._font_names import css_family, face_count
from ..._internal._typography._sfnt import font_format, font_subset, sfnt_bytes
from .._constants import DEFAULT_FONT_SIZE

if TYPE_CHECKING:
    from collections.abc import Mapping

    import skia as sk
else:
    sk = lazy_backend(globals(), "measuring text")

__all__ = ["Face", "FaceMetrics", "css_family"]


def _span(value: Range, unit: str = "") -> str:
    low, high = (f"{end:g}{unit}" for end in value)
    return low if value[0] == value[1] else f"{low} {high}"


@dataclass(frozen=True)
class FaceMetrics:
    """Vertical metrics of a face, in font units unless scaled with :meth:`at`.

    Parameters
    ----------
    units_per_em : int
        Font units per em.
    ascent : float
        Height above the baseline (positive).
    descent : float
        Depth below the baseline (positive).
    x_height : float
        Height of lowercase ``x``.
    cap_height : float
        Height of flat capitals.
    face : Face, optional
        The face measured, which the preview draws its sample letters in; ignored when comparing.
        Defaults to None.

    Examples
    --------
    >>> from svgwriter.ops import FaceMetrics
    >>> FaceMetrics(1000, 800, 200, 500, 700).at(16).ascent
    12.8
    """

    units_per_em: int
    ascent: float
    descent: float
    x_height: float
    cap_height: float
    face: Face | None = field(default=None, compare=False, repr=False)

    def __svgwriter__(self) -> Any:
        """Lines at the ascent, cap height, x-height, baseline and descent (``doc.add(metrics)``, notebook display)."""
        from ..._internal._handle_previews import metrics_picture

        return metrics_picture(self)

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    def at(self, size: float) -> FaceMetrics:
        """The same metrics in user units for a font size; ``units_per_em`` is kept.

        Parameters
        ----------
        size : float
            Font size in user units.

        Returns
        -------
        FaceMetrics
            Ascent, descent, x-height and cap height at that size.

        Examples
        --------
        >>> from svgwriter.ops import FaceMetrics
        >>> FaceMetrics(2048, 1024, 512, 1024, 1536).at(10).cap_height
        7.5
        """
        scale = size / self.units_per_em
        return FaceMetrics(self.units_per_em, self.ascent * scale, self.descent * scale,
                           self.x_height * scale, self.cap_height * scale, self.face)


def _font_of(typeface: Any, size: float) -> Any:
    """A skia font of *typeface*.

    skia-python cannot hand a typeface that the font manager shares (and that an earlier call returned as a plain
    reference, as text layout does) to ``skia.Font``; the same style looked up by name is held and works.
    """
    try:
        return layout_font(typeface, size)
    except RuntimeError:
        return layout_font(sk.Typeface(typeface.getFamilyName(), typeface.fontStyle()), size)


@dataclass(frozen=True)
class Face(Pictured):
    """One face of a :class:`~svgwriter.Typeface`: a font file and the styles it covers.

    Faces are made by :class:`~svgwriter.Typeface`; read them from
    :attr:`Typeface.faces` or pick one with :meth:`Typeface.face`. A
    variable face covers a weight (and stretch) range; :meth:`Typeface.face`
    returns it pinned to the requested weight.

    Attributes
    ----------
    family : str
        The family name text uses to reach this face.
    weight : (float, float)
        The weights covered; equal ends for a static face.
    style : {"normal", "italic", "oblique"}
        The style.
    stretch : (float, float)
        The widths covered, in percent of normal.
    axes : dict of str to (float, float, float)
        Variation axes by tag (``"wght"``, ``"wdth"``, ``"slnt"``, ...) as
        ``(minimum, default, maximum)``; empty for a static face.
    source : pathlib.Path or None
        The file the face came from; None for installed or in-memory fonts.
    subfamily : str
        The style name inside the font (typographic name first), such as ``"SemiBold Italic"``.
    variation : dict of str to float
        The axis values the face is set to beyond its weight (``{"GRAD": 50, "opsz": 12}``), as
        ``font_variation_settings`` sets them on text; empty for the font's defaults.

    Examples
    --------
    >>> import svgwriter as svg
    >>> face = svg.Typeface("sans-serif").face(weight=700)
    >>> face.measure("Hi", font_size=20) > 0
    True
    """

    family: str
    weight: Range
    style: FontStyle
    stretch: Range
    axes: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    source: Path | None = None
    subfamily: str = REGULAR_SUBFAMILY
    typeface: Any = field(default=None, repr=False, compare=False)
    blob: bytes | None = field(default=None, repr=False, compare=False)
    variation: dict[str, float] = field(default_factory=dict)

    def __svgwriter__(self) -> Any:
        """A sample line set in the face (``doc.add(face)``, notebook display)."""
        from ..._internal._previews import face_picture

        return face_picture(self)

    @classmethod
    def of(cls, family: str, typeface: Any, described: FaceStyle, source: Path | None = None,
           blob: bytes | None = None, subfamily: str = REGULAR_SUBFAMILY) -> Face:
        """A face from a skia typeface and its CSS descriptors.

        Parameters
        ----------
        family : str
            The family name.
        typeface : skia.Typeface
            The loaded font.
        described : FaceStyle
            Its weight, style, stretch and axes.
        source : pathlib.Path, optional
            The file it was read from. Defaults to None.
        blob : bytes, optional
            The file contents, when already read. Defaults to None.
        subfamily : str, optional
            The style name read from the font. Defaults to "Regular".

        Returns
        -------
        Face
            The face.

        Examples
        --------
        >>> import skia
        >>> from svgwriter._internal._typography._font_match import describe
        >>> from svgwriter.ops import Face
        >>> typeface = skia.Typeface("sans-serif")
        >>> Face.of("Sans", typeface, describe(typeface)).family
        'Sans'
        """
        return cls(family, described.weight, described.style, described.stretch, dict(described.axes),
                   source, subfamily, typeface, blob)

    @property
    def variable(self) -> bool:
        """Whether the face has variation axes.

        Examples
        --------
        >>> import svgwriter as svg
        >>> isinstance(svg.Typeface("serif").face().variable, bool)
        True
        """
        return bool(self.axes)

    @property
    def styles(self) -> frozenset[str]:
        """The styles the face can draw: its own, plus ``oblique`` when a ``slnt`` axis leans.

        Examples
        --------
        >>> import svgwriter as svg
        >>> "normal" in svg.Typeface("serif").face().styles
        True
        """
        return FaceStyle(self.weight, self.style, self.stretch, self.axes).styles

    @cached_property
    def data(self) -> bytes:
        """The font file, rebuilt from the loaded tables for installed fonts and collections.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Typeface("sans-serif").face().data[:4] in (b"\\0\\1\\0\\0", b"OTTO", b"true")
        True
        """
        standalone = self.source is None or self.source.suffix.lower() in STANDALONE_SUFFIXES
        if self.blob is not None and standalone and face_count(self.blob) == 1:
            return self.blob
        return sfnt_bytes(self.typeface)

    @property
    def format(self) -> str:
        """``"opentype"`` for CFF outlines, else ``"truetype"`` (the ``@font-face`` format hint).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Typeface("sans-serif").face().format in ("truetype", "opentype")
        True
        """
        return font_format([str(axis_tag(tag)) for tag in self.typeface.getTableTags()])

    @cached_property
    def metrics(self) -> FaceMetrics:
        """Units per em, ascent, descent, x-height and cap height, in font units.

        Examples
        --------
        >>> import svgwriter as svg
        >>> metrics = svg.Typeface("sans-serif").face().metrics
        >>> metrics.ascent > metrics.x_height > 0
        True
        """
        units = self.typeface.getUnitsPerEm()
        found = _font_of(self.typeface, units).getMetrics()
        return FaceMetrics(units, round(-found.fAscent), round(found.fDescent), round(found.fXHeight),
                           round(found.fCapHeight), self)

    def at(self, weight: float | None = None, *, axes: Mapping[str, float] | None = None) -> Face:
        """This face pinned to one weight of its range and to other axis values (a variable instance).

        Parameters
        ----------
        weight : float, optional
            The weight; clamped to the face's range. Defaults to the current weight range.
        axes : mapping of str to float, optional
            Values of other axes by tag (``{"GRAD": 50, "opsz": 12}``), clamped to their ranges and
            merged over the values already set; ``wght`` here sets the weight. Defaults to None.

        Returns
        -------
        Face
            The same file at the requested position.

        Raises
        ------
        ValueError
            If *axes* names an axis the face does not have.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Typeface("sans-serif").face().at(400).weight[0] > 0
        True
        """
        values = dict(axes or {})
        unknown = sorted(set(values) - set(self.axes))
        if unknown:
            known = sorted(self.axes) or "none (a static face)"
            raise ValueError(f"{self.family!r} has no {', '.join(map(repr, unknown))} axis; its axes are {known}")
        if AXIS_WEIGHT in values:
            weight = values.pop(AXIS_WEIGHT)
        variation = dict(self.variation)
        variation.update({tag: min(max(float(value), self.axes[tag][0]), self.axes[tag][2])
                          for tag, value in values.items()})
        if weight is None:
            pinned = self.weight
        else:
            value = min(max(float(weight), self.weight[0]), self.weight[1])
            pinned = (value, value)
        return dataclasses.replace(self, weight=pinned, variation=variation)

    def measure(self, text: str, *, font_size: float = DEFAULT_FONT_SIZE) -> float:
        """Shaped advance width of *text* set in this face.

        Parameters
        ----------
        text : str
            The characters.
        font_size : float, optional
            Font size in user units. Defaults to 16.0.

        Returns
        -------
        float
            The width in user units (font fallback and complex-script shaping included).

        Examples
        --------
        >>> import svgwriter as svg
        >>> face = svg.Typeface("sans-serif").face()
        >>> face.measure("WW", font_size=20) > face.measure("ii", font_size=20)
        True
        """
        from .._text_ops import text_width

        weight = self.axes[AXIS_WEIGHT][1] if AXIS_WEIGHT in self.axes and self.weight[0] != self.weight[1] \
            else self.weight[0]
        return text_width(text, font_family=css_family(self.family), font_size=font_size, font_weight=round(weight),
                          font_style="normal" if self.style == "normal" else "italic",
                          font_variation_settings=self.variation or None)

    def subset(self, text: str) -> bytes:
        """The font file cut down to the glyphs *text* needs, for embedding.

        A system font of a megabyte or more shrinks to a few kilobytes for a title. Both cases of every
        character stay (CSS ``text-transform`` still finds its glyphs), and so do the glyphs the font's
        substitutions reach from them (ligatures, small caps), the variation axes and the names.

        Parameters
        ----------
        text : str
            Every character the font has to draw; order and repeats do not matter.

        Returns
        -------
        bytes
            A standalone font file, in the face's own format; the whole file when it cannot be cut.

        See Also
        --------
        data : The whole file.
        svgwriter.Document.embed_fonts : Embeds subsets of the faces a document uses.

        Examples
        --------
        >>> import svgwriter as svg
        >>> face = svg.Typeface("sans-serif").face()
        >>> len(face.subset("Hello")) < len(face.data)
        True
        """
        return font_subset(self.data, text)

    def to_css(self, *, embed: bool = True, text: str | None = None) -> str:
        """An ``@font-face`` rule for this face.

        Parameters
        ----------
        embed : bool, optional
            Carry the font file as a data URI. Defaults to True; False writes
            ``local('Family Style')`` for an installed face and ``url(path)``
            for a file face (in-memory faces are always embedded).
        text : str, optional
            Embed only the glyphs these characters need (see :meth:`subset`). Defaults to None, the
            whole file.

        Returns
        -------
        str
            The rule, with weight, style and stretch descriptors (ranges for variable faces).

        Examples
        --------
        >>> import svgwriter as svg
        >>> face = svg.Typeface("sans-serif").face()
        >>> face.to_css(embed=False).count("local(")
        1
        >>> len(face.to_css(text="Hi")) < len(face.to_css())
        True
        """
        family = self.family.replace("\\", "\\\\").replace('"', '\\"')
        return (f'@font-face {{ font-family: "{family}"; src: {self._src(embed, text)}; '
                f"font-weight: {_span(self.weight)}; font-style: {self.style}; "
                f"font-stretch: {_span(self.stretch, '%')}; }}")

    def _src(self, embed: bool, text: str | None = None) -> str:
        """The ``src`` descriptor: a data URI (of the subset *text* needs, when given), a local name or the file's URL."""
        if not embed and self.source is not None:
            return f'url("{self.source.as_posix()}") format("{self.format}")'
        if not embed and self.blob is None:
            local = f"{self.family} {self.subfamily}".replace("'", "\\'")
            return f"local('{local}')"
        encoded = base64.b64encode(self.data if text is None else self.subset(text)).decode("ascii")
        return f'url(data:{FONT_MIME[self.format]};base64,{encoded}) format("{self.format}")'
