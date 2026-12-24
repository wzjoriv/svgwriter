"""The turtle: a domed shell of plates over short legs, seen from the side."""

import svgwriter as svg

from ._colors import INK
from ._parts import arc, shade


def draw(doc: svg.Group) -> None:
    """Draw a turtle from the side: a domed shell with plates and a rim, a round head, short legs and a tail."""
    shell_green, rim_green, plate_green, skin = "#16a34a", "#15803d", "#4ade80", "#86efac"
    dome = svg.circle(54, 84, 44)
    shell = dome & svg.rect(*dome.bbox.top_left, dome.r * 2, dome.r)
    rim = svg.rect(0, 0, dome.r * 2.1, dome.r * 0.17, rx=dome.r * 0.085).place(shell.bbox.bottom_center, at="center")
    inside = shell.offset(-dome.r * 0.12)
    plates = svg.group(*(svg.path(svg.paths.regular_polygon(*(dome.center + offset), dome.r * 0.27, 6, corner_radius=3)
                                  & inside)
                         for offset in ((0, -dome.r * 0.6), (-dome.r * 0.5, -dome.r * 0.22), (dome.r * 0.5, -dome.r * 0.22))))
    leg = svg.rect(0, 0, dome.r * 0.32, dome.r * 0.45, rx=dome.r * 0.14)
    legs = svg.group(*(leg.copy().place(rim.bbox.center + (dx * dome.r, 0), at="top_center") for dx in (-0.55, 0.05, 0.6)))
    head = svg.circle(rim.bbox.center_right + (dome.r * 0.15, -dome.r * 0.42), dome.r * 0.3)
    neck = svg.rect(0, 0, dome.r * 0.55, dome.r * 0.34, rx=dome.r * 0.17).place(head.center + (0, head.r * 0.4), at="center_right")
    tail = svg.polygon([(0, 0), (dome.r * 0.32, -dome.r * 0.12), (dome.r * 0.32, dome.r * 0.12)]).round_corners(2).place(
        rim.bbox.center_left + (dome.r * 0.12, -dome.r * 0.02), at="center_right")
    eye = svg.circle(head.center + (head.r * 0.3, -head.r * 0.2), head.r * 0.2)
    smile = svg.circle(head.center + (head.r * 0.25, head.r * 0.05), head.r * 0.45)
    doc.add(legs.update(fill=skin), tail.update(fill=skin), svg.path(neck | head, fill=skin),
            svg.path(shell, fill=shell_green), shade(shell, fill=rim_green, fill_opacity=0.6),
            plates.update(fill=plate_green), rim.update(fill=rim_green), eye.update(fill=INK),
            arc(smile, 0.05, 0.2, INK, 1.6))
