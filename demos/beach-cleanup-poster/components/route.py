"""The walk along the beach: a dashed route through the stops, a marker at every bend and an arrow at the end."""

from collections.abc import Sequence

import vecscript as vs

FLAG = "Lifeguard flag"
"""The stop where everyone meets, marked by a lifeguard flag."""


def lifeguard_flag(foot: vs.Point, *, height: float = 11) -> vs.Group:
    """A pole *height* mm tall standing at *foot*, flying a flag split into an upper and a lower half."""
    pole = vs.rect(0, 0, 0.7, height, rx=0.35).as_role("pole").place(foot, at="bottom_center")
    cloth = vs.rect(0, 0, height * 0.5, height * 0.34).place(pole.top_right, at="top_left")
    upper = vs.rect(*cloth.top_left, cloth.width, cloth.height / 2)
    return vs.Group(pole, (cloth & upper).as_role("flag.top"), (cloth - upper).as_role("flag.bottom"))


def route(stops: Sequence[tuple[str, float, float]], *, area: vs.BBox, family: vs.Typeface) -> vs.Group:
    """The route through *stops* (name, share across, share down *area*), each named just above its marker."""
    points = [vs.Point(area.x + area.width * across, area.y + area.height * down) for _, across, down in stops]
    walk = vs.path(vs.ops.smooth(vs.polyline(points), tension=0.15),
                    marker_start=vs.markers.dot(2.4, role="route.marker"),
                    marker_mid=vs.markers.dot(2.4, role="route.marker"),
                    marker_end=vs.markers.arrow(3, role="route.marker")).as_role("route")
    group = vs.Group(walk)
    for (name, _, _), point in zip(stops, points, strict=True):
        label = vs.text(name, font_family=family).as_role("caption")
        anchor = point + (0, -3.5)
        if name == FLAG:
            flag = lifeguard_flag(point + (0, -1.6))
            group += flag
            anchor = flag.bbox.top_center + (0, -1.5)
        group += label.place(anchor, at="bottom_center")
    return group
