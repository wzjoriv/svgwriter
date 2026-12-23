"""
The nature icons: plants, landscape, fire, water and animals' traces.
"""

from __future__ import annotations

import math

from ...model.elements import Element, Path
from ._draw import group, outline, shape, solid
from ._geometry import circle, circle_points, path_data, trim
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="nature.leaf")
def leaf(*, filled: bool = False) -> dict[str, Element]:
    """A leaf with its middle vein."""
    blade, vein = "M4.5 19.5C4.5 10 10 4.5 19.5 4.5C19.5 14 14 19.5 4.5 19.5Z", "M4.5 19.5L13 11"
    if filled:
        return {"leaf": solid(blade, vein)}
    return {"leaf": outline(blade), "vein": outline(vein)}


@ICONS.register(name="nature.sprout")
def sprout(*, filled: bool = False) -> dict[str, Element]:
    """A seedling: a stem with two leaves."""
    return {"stem": outline("M12 21V11"),
            "leaves": group(shape("M12 13.5C12 9.5 9.5 7 4.5 7C4.5 11 7 13.5 12 13.5Z", filled),
                            shape("M12 11C12 7 14.5 4.5 19.5 4.5C19.5 8.5 17 11 12 11Z", filled))}


CROWN = ((12, 7.5, 4.5), (7.5, 11.5, 3.5), (16.5, 11.5, 3.5), (12, 12.5, 3.5))
"""The circles a tree's crown is made of."""


@ICONS.register(name="nature.tree")
def tree(*, filled: bool = False) -> dict[str, Element]:
    """A tree with a rounded crown on its trunk."""
    trunk = outline("M12 16V21.5")
    if filled:
        from ...ops import union

        crown = union(*(Path(path_data(circle(*puff), closed=True)) for puff in CROWN))
        return {"crown": shape(str(crown), True), "trunk": outline("M12 16V21.5")}
    edge = []
    for index, puff in enumerate(CROWN):
        others = [other for number, other in enumerate(CROWN) if number != index]
        edge.extend(trim(circle(*puff), lambda x, y, others=others: any(math.dist((x, y), other[:2]) < other[2] for other in others)))
    return {"crown": outline(edge), "trunk": trunk}


@ICONS.register(name="nature.pine")
def pine(*, filled: bool = False) -> dict[str, Element]:
    """A pine tree of three tiers."""
    return {"tree": shape("M12 2.5L17 9H14.5L18.5 14H15.5L20.5 18.5H3.5L8.5 14H5.5L9.5 9H7Z", filled), "trunk": outline("M12 18.5V21.5")}


@ICONS.register(name="nature.flower")
def flower(*, filled: bool = False) -> dict[str, Element]:
    """A flower of five petals on a stem with a leaf."""
    centers, radius = circle_points(12, 9, 3.75, 5), 2.75
    stem = outline("M12 15V21.5M12 19c0-2 1.5-3.5 4-3.5c0 2-1.5 3.5-4 3.5")
    if filled:
        from ...ops import union

        petals = union(*(Path(path_data(circle(cx, cy, radius), closed=True)) for cx, cy in centers))
        return {"petals": solid(str(petals), "M12 9h0"), "stem": stem}
    edge = []
    for index, (cx, cy) in enumerate(centers):
        others = [point for other, point in enumerate(centers) if other != index]
        edge.extend(trim(circle(cx, cy, radius), lambda x, y, others=others: any(math.dist((x, y), point) < radius for point in others)))
    return {"petals": outline(edge), "heart": outline(circle(12, 9, 1.5)), "stem": stem}


@ICONS.register(name="nature.mountain")
def mountain(*, filled: bool = False) -> dict[str, Element]:
    """Two mountain peaks, a tall one and a small one."""
    return {"mountain": shape("M2.5 19.5L9 7.5L13.25 15.25L15.75 11L21.5 19.5Z", filled)}


@ICONS.register(name="nature.flame")
def flame(*, filled: bool = False) -> dict[str, Element]:
    """A flame."""
    return {"flame": shape("M12 21.5c-3.75 0-6.5-2.6-6.5-6.25C5.5 11 9.5 8.5 10 3c3 2 4.5 4.5 4.5 7.5c.75-.5 1.5-1.5 1.75-2.75"
                           "C17.75 9.5 18.5 12 18.5 15.25c0 3.65-2.75 6.25-6.5 6.25Z", filled)}


@ICONS.register(name="nature.water")
def water() -> dict[str, Element]:
    """Three rows of waves."""
    rows = "".join(f"M3 {y:g}c1.5 0 1.5-1.5 3-1.5s1.5 1.5 3 1.5 1.5-1.5 3-1.5 1.5 1.5 3 1.5 1.5-1.5 3-1.5 1.5 1.5 3 1.5"
                   for y in (7.5, 12.75, 18))
    return {"waves": outline(rows)}


@ICONS.register(name="nature.feather")
def feather(*, filled: bool = False) -> dict[str, Element]:
    """A feather with its quill."""
    return {"vane": shape("M19.5 4.5C13 4.5 8 9 8 15.5V16H8.5C15 16 19.5 11 19.5 4.5Z", filled), "quill": outline("M4 20L15 9")}


@ICONS.register(name="nature.paw")
def paw(*, filled: bool = False) -> dict[str, Element]:
    """A paw print: a pad and four toes."""
    return {"pad": shape("M12 12.5c-2.5 0-5.5 3-5.5 5.5a2.5 2.5 0 0 0 2.5 2.5c1.25 0 2-.75 3-.75s1.75.75 3 .75A2.5 2.5 0 0 0 17.5 18"
                         "c0-2.5-3-5.5-5.5-5.5Z", filled),
            "toes": group(*(shape(circle(x, y, 1.9), filled) for x, y in ((5, 10.5), (9.25, 6), (14.75, 6), (19, 10.5))))}
