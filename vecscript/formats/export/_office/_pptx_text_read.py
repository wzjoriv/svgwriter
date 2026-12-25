"""
PowerPoint text in: a DrawingML text body as a wrapping text box with its paragraphs and runs.
"""

from __future__ import annotations

from typing import Any

from ._constants import (
    ALPHA_SCALE,
    BODY_FONT,
    DEFAULT_TEXT_PT,
    EMU_PER_POINT,
    EMU_PER_UNIT,
    HEADING_FONT,
    KERN_NONE,
    LEVEL_INDENT,
    LINE_HEIGHT,
    NO_LINE_VALUES,
    POINTS_PER_UNIT,
    PPTX_SIZE_SCALE,
    TEXT_INSETS,
)
from ._drawingml import _a
from ._pptx_outline_read import local_name, solid_color


def read_text_body(body: Any, left: float, top: float, width: float, height: float,
                   scheme: dict[str, str] | None = None, fonts: dict[str, str] | None = None, *,
                   heading: bool = False) -> Any:
    """A DrawingML ``<p:txBody>`` as a :class:`PptxText` filling the box at *left*, *top*.

    Parameters
    ----------
    body : lxml element
        The ``<p:txBody>``.
    left, top, width, height : float
        The shape's box in user units.
    scheme : dict, optional
        Theme colors by slot, for ``<a:schemeClr>`` text.
    fonts : dict, optional
        Theme typefaces by reference (``+mj-lt``, ``+mn-lt``, ...), for text set in the theme's fonts. A run
        with no typeface of its own is set in the theme's body font (``+mn-lt``).
    heading : bool, optional
        The box is a title placeholder: runs with no typeface of their own take the theme's heading font
        (``+mj-lt``) instead. Defaults to False.

    Returns
    -------
    PptxText
        The text box, its PowerPoint settings on ``settings``.

    Examples
    --------
    >>> from lxml import etree
    >>> from vecscript.formats.export._office._pptx_text_read import read_text_body
    >>> body = etree.fromstring('<p:txBody xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
    ...     'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:bodyPr anchor="ctr"/>'
    ...     '<a:p><a:r><a:t>Hi</a:t></a:r></a:p></p:txBody>')
    >>> block = read_text_body(body, 0, 0, 200, 50)
    >>> block.settings.anchor, block.lines
    ('ctr', ['Hi'])
    """
    from ._pptx_paragraphs import BoxSettings
    from ._pptx_text import PptxText

    properties = body.find(_a("bodyPr"))
    attributes = properties.attrib if properties is not None else {}

    def inset(name: str, default: float) -> float:
        value = attributes.get(name)
        return default if value is None else int(value) / EMU_PER_UNIT

    autofit, font_scale, reduction = "none", None, None
    fit = properties.find(_a("normAutofit")) if properties is not None else None
    if fit is not None:
        autofit = "normal"
        if fit.get("fontScale") is not None:
            font_scale = int(fit.get("fontScale")) / ALPHA_SCALE
        if fit.get("lnSpcReduction") is not None:
            reduction = int(fit.get("lnSpcReduction")) / ALPHA_SCALE
    elif properties is not None and properties.find(_a("spAutoFit")) is not None:
        autofit = "shape"
    settings = BoxSettings((inset("lIns", TEXT_INSETS[0]), inset("tIns", TEXT_INSETS[1]),
                            inset("rIns", TEXT_INSETS[2]), inset("bIns", TEXT_INSETS[3])),
                           wrap=attributes.get("wrap", "square") != "none", anchor=attributes.get("anchor", "t"),
                           autofit=autofit, font_scale=font_scale, line_reduction=reduction)
    fonts = fonts or {}
    default = fonts.get(HEADING_FONT if heading else BODY_FONT)
    paragraphs = [_paragraph(node, scheme, fonts, default) for node in body.iter(_a("p"))]
    grows = autofit == "shape"
    block = PptxText(paragraphs, settings, width=None if grows and not settings.wrap else width,
                     height=None if grows else height)
    block.translate(left, top)
    block.settle()
    return block


def _paragraph(node: Any, scheme: dict[str, str] | None, fonts: dict[str, str], default: str | None) -> Any:
    """One ``<a:p>`` as a :class:`TextParagraph`."""
    from ._pptx_paragraphs import TextParagraph

    properties = node.find(_a("pPr"))
    attributes = properties.attrib if properties is not None else {}
    level = int(attributes.get("lvl", 0))
    runs = []
    for child in node:
        name = local_name(child)
        if name in ("r", "fld"):
            runs.append(_run(child, "".join(t.text or "" for t in child.iter(_a("t"))), scheme, fonts, default))
        elif name == "br":
            runs.append(_run(child, "\n", scheme, fonts, default))
    end = node.find(_a("endParaRPr"))
    size = runs[0].size if runs else _run(end, "", scheme, fonts, default).size if end is not None else DEFAULT_TEXT_PT / POINTS_PER_UNIT
    spacing, points = 1.0, None
    found = properties.find(_a("lnSpc")) if properties is not None else None
    if found is not None and found.find(_a("spcPct")) is not None:
        spacing = int(found.find(_a("spcPct")).get("val")) / ALPHA_SCALE
    elif found is not None and found.find(_a("spcPts")) is not None:
        points = int(found.find(_a("spcPts")).get("val")) / PPTX_SIZE_SCALE / POINTS_PER_UNIT
    bullet = numbering = None
    start = 1
    if properties is not None:
        character, automatic = properties.find(_a("buChar")), properties.find(_a("buAutoNum"))
        if character is not None:
            bullet = character.get("char")
        elif automatic is not None:
            numbering, start = automatic.get("type", "arabicPeriod"), int(automatic.get("startAt", 1))
    margin = attributes.get("marL")
    return TextParagraph(tuple(runs), align=attributes.get("algn", "l"), line_spacing=spacing, line_points=points,
                         space_before=_spacing(properties, "spcBef", size),
                         space_after=_spacing(properties, "spcAft", size), level=level,
                         margin=(int(margin) if margin is not None else level * LEVEL_INDENT) / EMU_PER_UNIT,
                         indent=int(attributes.get("indent", 0)) / EMU_PER_UNIT, bullet=bullet,
                         numbering=numbering, start_at=start, size=size)


def _spacing(properties: Any, name: str, size: float) -> float:
    """Space before or after a paragraph (``<a:spcBef>``/``<a:spcAft>``) in user units."""
    found = properties.find(_a(name)) if properties is not None else None
    if found is None:
        return 0.0
    points, share = found.find(_a("spcPts")), found.find(_a("spcPct"))
    if points is not None:
        return int(points.get("val")) / PPTX_SIZE_SCALE / POINTS_PER_UNIT
    if share is not None:
        return int(share.get("val")) / ALPHA_SCALE * size * LINE_HEIGHT
    return 0.0


def _run(node: Any, text: str, scheme: dict[str, str] | None, fonts: dict[str, str], default: str | None) -> Any:
    """A run's characters with the font of its ``<a:rPr>`` (or of an ``<a:endParaRPr>`` itself), theme fonts resolved.

    A run with no typeface takes *default*, the theme font of the box.
    """
    from ._pptx_paragraphs import TextRun

    properties = node if local_name(node) == "endParaRPr" else node.find(_a("rPr"))
    attributes = properties.attrib if properties is not None else {}
    size = int(attributes["sz"]) / PPTX_SIZE_SCALE if "sz" in attributes else DEFAULT_TEXT_PT
    latin = properties.find(_a("latin")) if properties is not None else None
    family = latin.get("typeface") if latin is not None else None
    if family is None:
        family = default
    elif family.startswith("+"):
        family = fonts.get(family)
    fill = solid_color(properties.find(_a("solidFill")), scheme) if properties is not None else None
    lines = {name for key, name in (("u", "underline"), ("strike", "line-through"))
             if attributes.get(key, "none") not in NO_LINE_VALUES}
    line = properties.find(_a("ln")) if properties is not None else None
    outline = solid_color(line.find(_a("solidFill")), scheme) if line is not None else None
    width = int(line.get("w", EMU_PER_POINT)) / EMU_PER_UNIT if line is not None and outline is not None else 0.0
    return TextRun(text, size / POINTS_PER_UNIT, family, attributes.get("b") in ("1", "true"),
                   attributes.get("i") in ("1", "true"), fill,
                   attributes.get("kern") != KERN_NONE, tuple(sorted(lines)), outline, width)

