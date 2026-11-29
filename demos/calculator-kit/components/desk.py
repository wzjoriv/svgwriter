"""The desk the calculator stands on, with the blurred colour blobs behind a glass shell."""

import svgwriter as svg

DESK = 40          # desk margin around the calculator
GLASS_BLOBS = (("#f472b6", 0.15, 0.2, 0.45), ("#38bdf8", 0.85, 0.35, 0.5), ("#facc15", 0.4, 0.9, 0.4))
"""Colour, x, y (shares of the desk) and radius (share of the width) of the blobs behind a glass shell."""


def desk(doc: svg.Document, body: svg.Element, *, style: str, width: float) -> None:
    """Put *body* on the desk in *doc* and size the page to it.

    The desk is a rect with the ``desk`` role; the ``glass`` style adds blurred blobs behind the body so
    the translucent shell has something to show.
    """
    surface = doc.rect(0, 0, 1, 1).as_role("desk")
    blobs = doc.group() if style == "glass" else None
    doc += body
    body.matrix = svg.Matrix.translate(DESK, DESK)
    box = body.bbox
    surface.width, surface.height = box.width + 2 * DESK, box.height + 2 * DESK
    doc.fit()
    if blobs is not None:
        for color, x, y, r in GLASS_BLOBS:
            blobs += svg.circle(surface.width * x, surface.height * y, width * r, fill=color)
        blobs.filter = svg.filters.blur(width * 0.12)
