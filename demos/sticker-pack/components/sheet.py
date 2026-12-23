"""Sheets of stickers: the grid on the showcase, and the print sheet whose cut lines sit on a layer of their own
for the cutter."""

from collections.abc import Sequence

import svgwriter as svg

from .sticker import Sticker

CUT_INK = svg.Color([0, 1, 0, 0], space="cmyk")
"""The cut line's ink on the print sheet: pure magenta, the color cutters look for, on no other plate."""
CUT_WIDTH = 0.25
"""Width of the printed cut line, in millimeters."""


def grid(stickers: Sequence[Sticker], *, columns: int, size: float, gap: float, shadow: bool = True,
         cut_lines: bool = False) -> svg.Grid:
    """*stickers* in rows of *columns*, each drawn to fit a *size* square, with their shadows and dashed cut
    lines if asked."""
    cells = [_fitted(sticker.drawing(shadow=shadow, cut_line=cut_lines), size) for sticker in stickers]
    return svg.Grid(*cells, columns=columns, gap=gap, align="center", justify="center")


def print_sheet(doc: svg.Document, stickers: Sequence[Sticker], *, title: str, note: str, columns: int,
                margin: float, gap: float) -> svg.Document:
    """*doc*, a page in millimeters, filled with *stickers* under *title* and *note*: the art on an ``Art``
    layer and each sticker's cut line, in magenta ink, on a ``CutContour`` layer above it."""
    box = doc.root.get("viewBox")
    size = (box.width - 2 * margin - (columns - 1) * gap) / columns
    drawings = [sticker.drawing(shadow=False) for sticker in stickers]
    sheet = svg.Grid(*(_fitted(drawing, size) for drawing in drawings), columns=columns, gap=gap, align="center",
                     justify="center")
    heading = svg.VStack(svg.text(title, font_size=7, font_weight="bold").as_role("sheet.title"),
                         svg.text(note, font_size=3.2).as_role("sheet.note"), gap=1.5)
    page = svg.VStack(heading, sheet, gap=gap, padding=margin)
    doc.add(svg.Layer(page, label="Art"))
    cuts = doc.add(svg.Layer(label="CutContour"))
    for sticker, drawing in zip(stickers, drawings, strict=True):
        cuts.add(svg.path(sticker.cut.transformed(drawing.page_matrix), fill="none", stroke=CUT_INK,
                          stroke_width=CUT_WIDTH, stroke_linejoin="round"))
    return doc


def _fitted(drawing: svg.Group, size: float) -> svg.Group:
    """*drawing* in a group scaled so its larger side is *size*."""
    box = drawing.bbox
    return svg.Group(drawing.translate(-box.x, -box.y)).scale(size / max(box.width, box.height))
