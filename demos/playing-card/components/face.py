"""The card face: stock, glow, iridescence, dashed frame, middle panel and the two corner indices."""

import svgwriter as svg

from .corner_index import corner_index
from .court import court
from .pips import pips

MARGIN = 24       # felt around the card
INSET = 0.2       # share of the card width kept free for the corner indices
FRAME = 0.85      # the dashed frame, as a share of that inset


def face(doc: svg.Document, rank: str, suit: str, ink: svg.Color, accent: svg.Color, *, hue: float,
         iridescence: float, glow: bool, radius: float, width: float, height: float) -> svg.Group:
    """Draw the card into *doc* at the margin and return its group.

    Court ranks (``J``, ``Q``, ``K``) get a court panel, the others their pips; the corner indices sit
    top left and, turned half a turn, bottom right.
    """
    with doc.group() as group:
        stock = doc.rect(MARGIN, MARGIN, width, height, rx=radius, stroke=accent, stroke_width=2).as_role("surface")
        if glow:
            stock.filter = svg.filters.glow(8, color=accent)
        if iridescence:
            doc.rect(MARGIN, MARGIN, width, height, rx=radius, opacity=iridescence,
                     fill=svg.gradients.iridescent(hue, sweep=240, angle=35))
        inner = width * INSET
        frame = inner * FRAME
        doc.rect(MARGIN + frame, MARGIN + frame, width - 2 * frame, height - 2 * frame,
                 rx=max(radius - frame, 0), fill="none", stroke=accent, stroke_width=1, stroke_dasharray="4 3")

        middle_w, middle_h = width - 2 * inner, height - 2 * inner
        if rank in ("J", "Q", "K"):
            middle = court(rank, suit, ink, accent, width=middle_w, height=middle_h, radius=max(radius - inner, 2))
        else:
            middle = pips(rank, suit, ink, width=middle_w * 0.8, height=middle_h * 0.9, size=width * 0.15)
        holder = svg.HStack(middle, width=middle_w, height=middle_h, align="center", justify="center")
        holder.matrix = svg.Matrix.translate(MARGIN + inner, MARGIN + inner)
        doc += holder

        centre = (MARGIN + width / 2, MARGIN + height / 2)
        for turn in (0, 180):
            index = corner_index(rank, suit, ink)
            index.matrix = svg.Matrix.rotate(turn, about=centre) @ svg.Matrix.translate(MARGIN + inner * 0.12, MARGIN + inner * 0.15)
            doc += index
    return group
