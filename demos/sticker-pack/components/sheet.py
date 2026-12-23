"""Sheets of stickers: the grid on the showcase, and the print sheet whose cut lines sit on a cut layer of their
own for the cutter."""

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


def print_sheet(doc: svg.Document, stickers: Sequence[Sticker], *, title: str, note: str, margin: float,
                gap: float) -> svg.Document:
    """*doc*, a page in millimeters, filled with *stickers* under *title* and *note*: the art on an ``Art``
    layer and each sticker's cut line, in magenta ink, on a ``CutContour`` layer above it, marked as the layer a
    cutting machine cuts along (``operation="cut"``).

    The stickers fill the page's content box as tightly as they can, in justified rows: the stickers of a row
    share one height so the row spans the page. Of every way to split them into rows, in order, the one whose
    smallest row is tallest wins, so they all print large and alike; the larger printed area breaks ties.
    """
    heading = svg.VStack(svg.text(title, font_size=7, font_weight="bold").as_role("sheet.title"),
                         svg.text(note, font_size=3.2).as_role("sheet.note"), gap=1.5)
    box = doc.root.view_box
    if box is None:
        raise ValueError("the sheet needs a page with a size: svg.Document(width, height)")
    room = (box.width - 2 * margin, box.height - 2 * margin - heading.bbox.height - gap)
    drawings = [sticker.drawing(shadow=False) for sticker in stickers]
    aspects = [drawing.bbox.width / drawing.bbox.height for drawing in drawings]
    split = max(_splits(len(drawings)), key=lambda rows: _even(aspects, rows, room, gap))
    _, heights = _printed(aspects, split, room, gap)
    rows, start = [], 0
    for count, height in zip(split, heights, strict=True):
        rows.append(svg.HStack(*(svg.Group(drawing).fit((height * aspect, height)) for drawing, aspect in
                                 zip(drawings[start:start + count], aspects[start:start + count], strict=True)),
                               gap=gap, align="center"))
        start += count
    sheet = svg.VStack(*rows, gap=gap, align="center", width=room[0])
    page = svg.VStack(heading, sheet, gap=gap, padding=margin)
    doc.add(svg.Layer(page, label="Art"))
    cuts = doc.add(svg.Layer(label="CutContour", operation="cut"))
    for sticker, drawing in zip(stickers, drawings, strict=True):
        cuts.add(svg.path(sticker.cut.transformed(drawing.page_matrix), fill="none", stroke=CUT_INK,
                          stroke_width=CUT_WIDTH, stroke_linejoin="round"))
    return doc


def _fitted(drawing: svg.Group, size: float) -> svg.Group:
    """*drawing* in a group scaled so its larger side is *size*."""
    box = drawing.bbox
    return svg.Group(drawing.translate(-box.x, -box.y)).scale(size / max(box.width, box.height))



def _splits(count: int) -> list[tuple[int, ...]]:
    """Every way to split *count* stickers, in order, into rows: the size of each row."""
    if count == 0:
        return [()]
    return [(first, *rest) for first in range(1, count + 1) for rest in _splits(count - first)]


def _even(aspects: Sequence[float], rows: Sequence[int], room: tuple[float, float],
          gap: float) -> tuple[float, float]:
    """How well justified *rows* print: the smallest row's height first, then the area covered."""
    area, heights = _printed(aspects, rows, room, gap)
    return round(min(heights), 1), area


def _printed(aspects: Sequence[float], rows: Sequence[int], room: tuple[float, float],
             gap: float) -> tuple[float, list[float]]:
    """The area stickers of *aspects* cover in justified *rows* within *room*, and each row's height.

    A row's height makes it span the width; when the rows together are too tall, all shrink alike.
    """
    heights, start = [], 0
    for count in rows:
        heights.append((room[0] - (count - 1) * gap) / sum(aspects[start:start + count]))
        start += count
    shrink = min(1.0, (room[1] - (len(rows) - 1) * gap) / sum(heights))
    heights = [height * shrink for height in heights]
    area, start = 0.0, 0
    for count, height in zip(rows, heights, strict=True):
        area += sum(aspect * height ** 2 for aspect in aspects[start:start + count])
        start += count
    return area, heights
