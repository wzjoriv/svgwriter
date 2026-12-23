"""
Emoji as editable shapes (``svg.fonts.emoji``) and the open-license emoji font (``svg.fonts.emoji_font``).
"""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING, Any

from ..._internal._component import COMPONENTS, recorded
from ..._internal._constants import EMOJI_PROBE
from ..._internal._typography._color_constants import EMOJI_FONT_FAMILY, EMOJI_SIZE

if TYPE_CHECKING:
    from ...model.elements import Element, Group
    from ...ops.typeface import Typeface
    from ...types import ColorLike

__all__ = ["emoji", "emoji_font"]

_VECTOR_KINDS = ("colr1", "colr0", "svg")


def emoji_font(*, download: bool = True) -> Typeface:
    """Noto Color Emoji, the open-license vector emoji font, downloaded once into svgwriter's cache.

    The font (COLRv1, about 5 MB, SIL Open Font License 1.1) is fetched from a pinned address the first
    time, checked against its SHA-256 and kept in the user cache folder; later calls read it from there.
    Once it is in the cache, text uses it for emoji when no installed font draws them in color, and
    :func:`emoji` uses it when the system's emoji font is a bitmap one (Apple Color Emoji, Noto Color
    Emoji's bitmap build) or missing.

    Parameters
    ----------
    download : bool, optional
        Download the font when it is not cached yet. Defaults to True.

    Returns
    -------
    Typeface
        The family ``"Noto Color Emoji"``, registered for text.

    Raises
    ------
    FileNotFoundError
        If the font is not cached and *download* is False.
    OSError
        If the download fails; the message says where to put a copy downloaded elsewhere.
    ValueError
        If the downloaded file is not the expected one.

    See Also
    --------
    emoji : Emoji as editable shapes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> # noto = svg.fonts.emoji_font()
    >>> # svg.text("Hi \\U0001f44b", x=0, y=40, font_size=32, font_family=["sans-serif", noto.name])
    >>> callable(svg.fonts.emoji_font)
    True
    """
    from ..._internal._typography._emoji_font import emoji_font_file
    from ...ops.typeface import Typeface

    return Typeface.from_files(emoji_font_file(download=download), name=EMOJI_FONT_FAMILY)


def _installed_vector() -> str | None:
    """The installed emoji font's family when it draws vector glyphs (COLR or SVG), else None."""
    from ..._internal._typography._color_tables import glyph_kind
    from ..._internal._typography._fonts import color_font, font_for

    probe = font_for(EMOJI_PROBE, "sans-serif", EMOJI_SIZE)
    typeface = probe.getTypeface()
    if color_font(typeface) and glyph_kind(typeface, probe.textToGlyphs(EMOJI_PROBE)[0]) in _VECTOR_KINDS:
        return str(typeface.getFamilyName())
    return None


def _default_family() -> str | Typeface:
    """The installed emoji font when it draws vector glyphs, else the open-license one, else a bitmap one."""
    from ..._internal._typography._fonts import color_font, font_for

    vector = _installed_vector()
    if vector is not None:
        return vector
    typeface = font_for(EMOJI_PROBE, "sans-serif", EMOJI_SIZE).getTypeface()
    try:
        return emoji_font()
    except (OSError, ValueError) as error:
        if not color_font(typeface):
            raise OSError(f"no color emoji font is installed and the open-license one could not be "
                          f"downloaded: {error}") from error
        warnings.warn(f"the installed emoji font {typeface.getFamilyName()!r} draws bitmaps, so emoji are images "
                      f"rather than shapes; the vector one could not be downloaded: {error}", stacklevel=3)
        return str(typeface.getFamilyName())


def _preview() -> Element:
    """A small sample for the swatch sheet that never downloads: the installed emoji font, else a star."""
    if _installed_vector():
        return emoji(EMOJI_PROBE, 48)
    return emoji("\u2605", 48, font="DejaVu Sans", color="orange")


@recorded("emoji", category="text", preview=_preview)
def emoji(text: str, size: float = EMOJI_SIZE, *, font: str | Typeface | None = None,
          color: ColorLike | None = None, **attributes: Any) -> Group:
    """Emoji as editable shapes: each color layer a path filled with its color or gradient.

    The text is shaped like any text, so a skin tone (👍🏽), a ZWJ family (👨‍👩‍👧), a flag (🇯🇵) or a keycap (1️⃣)
    becomes the single glyph the font draws for it. COLR fonts (version 0 and 1) give paths with solid,
    linear and radial gradient fills (sweep gradients become wedges of color); SVG fonts give their own
    elements; bitmap fonts (sbix, CBDT) give an ``<image>`` that looks right but is not vector-editable.
    Characters the font draws in one color become paths in *color*.

    The group's box is the emoji's em: the first glyph's origin is at the left edge, the top of the em
    at ``y=0`` and the baseline below it, so ``place()``, anchors and layouts position it like any shape.
    One emoji gives a group of its layers; several give one group per emoji, side by side.

    Parameters
    ----------
    text : str
        One or more emoji (any text works; plain characters become outline paths).
    size : float, optional
        The font size in user units. Defaults to 64.
    font : str or Typeface, optional
        The font family. Defaults to None: the installed emoji font when it draws vector glyphs (Segoe UI
        Emoji on Windows), else the open-license :func:`emoji_font` (downloaded once), else the installed
        bitmap font.
    color : color, optional
        The color of layers the font draws in the text color (palette index 0xFFFF) and of plain glyphs,
        set as the group's ``color``. Defaults to None, which inherits ``currentColor`` (black).
    **attributes
        Attributes of the group (``id``, ``opacity``, ``transform``, ...).

    Returns
    -------
    Group
        The emoji's layers.

    Raises
    ------
    ImportError
        If fontTools (the ``fonts`` extra) is not installed.
    OSError
        If *font* is None, no color emoji font is installed and the open-license one cannot be downloaded.

    See Also
    --------
    emoji_font : The open-license emoji font.
    svgwriter.Text.glyphs : Every character of a text as shapes, emoji as their layers.

    Notes
    -----
    The layers are plain elements: recolor a path, move it, or delete it. A saved file keeps the call, and
    reopens it as long as the layers are unchanged; edited layers are saved as plain SVG. See the color
    glyph notes of the text guide for how COLRv1 gradients, transforms and composite modes map to SVG.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(120, 80)
    >>> card = doc.rect(0, 0, 120, 80, rx=12, fill="#fef3c7")
    >>> star = doc.add(svg.fonts.emoji("\\u2605", size=48, font="DejaVu Sans", color="orange"))
    >>> _ = star.place(card.center, at="center")
    >>> star.get("color"), star[0].get("fill")
    ('orange', 'currentColor')
    """
    from ..._internal._typography._fonts import resolve_font
    from ...model.elements import Group, Text
    from ...model.transform.matrix import Matrix
    from ...ops._text_ops import color_group

    family = _default_family() if font is None else font
    name = family if isinstance(family, str) else family.name
    metrics = resolve_font(name, size, "normal", False).getMetrics()
    ascent, descent = -metrics.fAscent, metrics.fDescent
    baseline = size * ascent / (ascent + descent) if ascent + descent > 0 else size
    line = Text(text, x=0, y=baseline, font_size=size, font_family=family, xml_space="preserve")
    pieces: list[Element] = []
    for box in line.glyph_boxes():
        if box.color is not None:
            piece = color_group(box.color)
        elif len(box.outline):
            from ...model.elements import Path

            piece = Group(Path(box.outline, fill="currentColor"))
            piece.set("aria-label", box.char)
        else:
            continue
        piece.transform = Matrix.translate(box.x, box.y)
        pieces.append(piece)
    group = pieces[0] if len(pieces) == 1 and isinstance(pieces[0], Group) else Group(*pieces)
    if color is not None:
        group.set("color", color)
    group.update(**attributes)
    return group


COMPONENTS.seal()
