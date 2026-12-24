"""The walk along the beach: a dashed route through the stops, a marker at every bend and an arrow at the end."""

from collections.abc import Sequence

import svgwriter as svg

FLAG = "Lifeguard flag"
"""The stop where everyone meets, marked by a lifeguard flag."""


def lifeguard_flag(foot: svg.Point, *, height: float = 11) -> svg.Group:
    """A pole *height* mm tall standing at *foot*, flying a flag split into an upper and a lower half."""
    pole = svg.rect(0, 0, 0.7, height, rx=0.35).as_role("pole").place(foot, at="bottom_center")
    cloth = svg.rect(0, 0, height * 0.5, height * 0.34).place(pole.top_right, at="top_left")
    upper = svg.rect(*cloth.top_left, cloth.width, cloth.height / 2)
    return svg.Group(pole, (cloth & upper).as_role("flag.top"), (cloth - upper).as_role("flag.bottom"))


def route(stops: Sequence[tuple[str, float, float]], *, area: svg.BBox, family: svg.Typeface) -> svg.Group:
    """The route through *stops* (name, share across, share down *area*), each named just above its marker."""
    points = [svg.Point(area.x + area.width * across, area.y + area.height * down) for _, across, down in stops]
    walk = svg.path(svg.ops.smooth(svg.polyline(points), tension=0.15),
                    marker_start=svg.markers.dot(2.4, role="route.marker"),
                    marker_mid=svg.markers.dot(2.4, role="route.marker"),
                    marker_end=svg.markers.arrow(3, role="route.marker")).as_role("route")
    group = svg.Group(walk)
    for (name, _, _), point in zip(stops, points, strict=True):
        label = svg.text(name, font_family=family).as_role("caption")
        anchor = point + (0, -3.5)
        if name == FLAG:
            flag = lifeguard_flag(point + (0, -1.6))
            group += flag
            anchor = flag.bbox.top_center + (0, -1.5)
        group += label.place(anchor, at="bottom_center")
    return group
