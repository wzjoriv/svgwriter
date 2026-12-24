"""Faces the whole cast shares: eyes, mouths and blushing cheeks, each drawn from ellipses and arcs of them
and placed around a face's middle."""

from collections.abc import Mapping

import svgwriter as svg

Palette = Mapping[str, svg.Color]
"""A theme palette: colors by name."""

EYE = 5.2
"""Radius of an open eye; the other measures of a face follow it."""
LINE = EYE * 0.62
"""Width of the ink lines: closed eyes and mouths."""


def eyes(middle: svg.Point, *, apart: float, palette: Palette, look: str = "open") -> svg.Group:
    """Two eyes *apart* from each other, centered on *middle*: ``"open"`` with a shine, ``"happy"`` arcs, a
    ``"wink"`` (open left, arc right) or ``"sleepy"`` lids."""
    left, right = middle - (apart / 2, 0), middle + (apart / 2, 0)
    return svg.group(eye(left, look="open" if look == "wink" else look, palette=palette),
                     eye(right, look="happy" if look == "wink" else look, palette=palette))


def eye(at: svg.Point, *, look: str, palette: Palette, size: float = EYE) -> svg.Element:
    """One eye *size* in radius centered on *at*: ``"open"``, an upturned ``"happy"`` arc or a ``"sleepy"``
    lid, the bottom half of the same oval."""
    if look == "happy":
        return svg.paths.Arc(*at + (0, size * 0.5), size, size * 1.1, start=200, end=340, kind="arc", **_ink(palette))
    if look == "sleepy":
        return svg.paths.Arc(*at, size, size * 0.9, start=20, end=160, kind="arc", **_ink(palette))
    ball = svg.ellipse(*at, size, size * 1.2, fill=palette["ink"])
    shine = svg.circle(0, 0, size * 0.36, fill=palette["shine"]).place(ball.bbox.top_right, at="top_right")
    shine.translate(-size * 0.28, size * 0.3)
    return svg.group(ball, shine)


def mouth(middle: svg.Point, *, width: float, palette: Palette, look: str = "smile") -> svg.Element:
    """A mouth *width* wide hanging from *middle*: a ``"smile"``, a ``"grin"`` (open, with a tongue), an
    ``"o"`` or a cat's ``"w"``."""
    half = width / 2
    if look == "grin":
        lips = svg.paths.Arc(*middle, half, width * 0.62, start=0, end=180, kind="chord", fill=palette["ink"])
        tongue = svg.circle(*lips.bbox.bottom_center, half * 0.62) & lips
        return svg.group(lips, svg.path(tongue, fill=palette["blush"]))
    if look == "o":
        return svg.ellipse(*middle + (0, width * 0.3), half * 0.5, width * 0.32, fill=palette["ink"])
    if look == "w":
        return svg.group(*(svg.paths.Arc(*middle + (side * half / 2, 0), half / 2, width * 0.36, start=0, end=180,
                                         kind="arc", **_ink(palette)) for side in (-1, 1)))
    return svg.paths.Arc(*middle, half, width * 0.42, start=10, end=170, kind="arc", **_ink(palette))


def cheeks(middle: svg.Point, *, apart: float, palette: Palette) -> svg.Group:
    """Two soft pink cheeks *apart* from each other, centered on *middle*."""
    return svg.group(*(svg.ellipse(*middle + (side * apart / 2, 0), EYE * 1.25, EYE * 0.8, fill=palette["blush"],
                                   fill_opacity=0.75) for side in (-1, 1)))


def face(middle: svg.Point, *, size: float, palette: Palette, look: str = "open",
         smile: str = "smile") -> svg.Group:
    """A whole face *size* wide around *middle*: eyes above it, cheeks beside the mouth below it."""
    return svg.group(cheeks(middle + (0, size * 0.2), apart=size * 0.86, palette=palette),
                     eyes(middle - (0, size * 0.08), apart=size * 0.56, palette=palette, look=look),
                     mouth(middle + (0, size * 0.12), width=size * 0.3, palette=palette, look=smile))


def _ink(palette: Palette) -> dict[str, object]:
    """The look of an ink line: no fill and a round-capped stroke."""
    return {"fill": "none", "stroke": palette["ink"], "stroke_width": LINE, "stroke_linecap": "round"}
