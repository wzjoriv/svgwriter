"""Faces the whole cast shares: eyes, mouths and blushing cheeks, placed around a face's middle."""

from collections.abc import Mapping

import svgwriter as svg

Palette = Mapping[str, svg.Color]
"""A theme palette: colors by name."""

EYE = 5.2
"""Radius of an open eye; the other measures of a face follow it."""


def eyes(middle: svg.Point, *, apart: float, palette: Palette, look: str = "open") -> svg.Group:
    """Two eyes *apart* from each other, centered on *middle*: ``"open"`` with a shine, ``"happy"`` arcs, a
    ``"wink"`` (open left, arc right) or ``"sleepy"`` lids."""
    left, right = middle - (apart / 2, 0), middle + (apart / 2, 0)
    shapes = (_eye(left, look if look != "wink" else "open", palette),
              _eye(right, look if look != "wink" else "happy", palette))
    return svg.group(*shapes)


def mouth(middle: svg.Point, *, width: float, palette: Palette, look: str = "smile") -> svg.Element:
    """A mouth *width* wide centered on *middle*: a ``"smile"``, a ``"grin"`` (open, with a tongue), an ``"o"``
    or a cat's ``"w"``."""
    half = width / 2
    stroke = {"fill": "none", "stroke": palette["ink"], "stroke_width": EYE * 0.62, "stroke_linecap": "round",
              "stroke_linejoin": "round"}
    if look == "grin":
        lips = svg.path(f"M{middle.x - half} {middle.y} Q{middle.x} {middle.y + width * 0.9} {middle.x + half} "
                        f"{middle.y} Z", fill=palette["ink"])
        tongue = svg.ellipse(middle.x, middle.y + width * 0.38, half * 0.5, width * 0.16, fill=palette["blush"])
        return svg.group(lips, tongue)
    if look == "o":
        return svg.ellipse(middle.x, middle.y + width * 0.15, half * 0.5, width * 0.32, fill=palette["ink"])
    if look == "w":
        return svg.path(f"M{middle.x - half} {middle.y} Q{middle.x - half / 2} {middle.y + width * 0.45} {middle.x} "
                        f"{middle.y} Q{middle.x + half / 2} {middle.y + width * 0.45} {middle.x + half} {middle.y}",
                        **stroke)
    return svg.path(f"M{middle.x - half} {middle.y} Q{middle.x} {middle.y + width * 0.6} {middle.x + half} {middle.y}",
                    **stroke)


def cheeks(middle: svg.Point, *, apart: float, palette: Palette) -> svg.Group:
    """Two soft pink cheeks *apart* from each other, centered on *middle*."""
    return svg.group(*(svg.ellipse(x, middle.y, EYE * 1.25, EYE * 0.8, fill=palette["blush"], fill_opacity=0.75)
                       for x in (middle.x - apart / 2, middle.x + apart / 2)))


def face(middle: svg.Point, *, size: float, palette: Palette, look: str = "open",
         smile: str = "smile") -> svg.Group:
    """A whole face *size* wide around *middle*: eyes above it, cheeks beside the mouth below it."""
    return svg.group(cheeks(middle + (0, size * 0.2), apart=size * 0.86, palette=palette),
                     eyes(middle - (0, size * 0.08), apart=size * 0.56, palette=palette, look=look),
                     mouth(middle + (0, size * 0.16), width=size * 0.3, palette=palette, look=smile))


def _eye(at: svg.Point, look: str, palette: Palette) -> svg.Element:
    line = {"fill": "none", "stroke": palette["ink"], "stroke_width": EYE * 0.62, "stroke_linecap": "round"}
    if look == "happy":
        return svg.path(f"M{at.x - EYE} {at.y + EYE * 0.4} Q{at.x} {at.y - EYE * 1.1} {at.x + EYE} {at.y + EYE * 0.4}",
                        **line)
    if look == "sleepy":
        return svg.path(f"M{at.x - EYE} {at.y} Q{at.x} {at.y + EYE * 1.1} {at.x + EYE} {at.y}", **line)
    shine = svg.circle(at.x + EYE * 0.38, at.y - EYE * 0.4, EYE * 0.36, fill=palette["shine"])
    return svg.group(svg.ellipse(at.x, at.y, EYE, EYE * 1.2, fill=palette["ink"]), shine)
