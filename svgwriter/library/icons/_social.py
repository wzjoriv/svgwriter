"""
The social icons: reacting to a post, commenting and sharing it again, tags and awards.
"""

from __future__ import annotations

from ...model.elements import Element
from ._draw import outline, shape
from ._geometry import box, path_data, transformed
from ._registry import ICONS

__all__: list[str] = []

THUMB = ("M7.5 10.5L10.75 3.75a2.25 2.25 0 0 1 2.25 2.6L12.5 9.5H18.4a2 2 0 0 1 1.96 2.4L18.95 18.9A2 2 0 0 1 17 20.5H7.5Z")
"""A hand giving a thumbs up, without its cuff."""
CUFF = path_data(box(3.5, 10.5, 4, 10, 1), closed=True)


@ICONS.register(name="social.like")
def like(*, filled: bool = False) -> dict[str, Element]:
    """A thumbs up."""
    return {"cuff": outline(CUFF), "hand": shape(THUMB, filled)}


@ICONS.register(name="social.dislike")
def dislike(*, filled: bool = False) -> dict[str, Element]:
    """A thumbs down."""
    flip = "matrix(1 0 0 -1 0 24)"
    return {"cuff": outline(transformed(CUFF, flip)), "hand": shape(transformed(THUMB, flip), filled)}


@ICONS.register(name="social.comment")
def comment(*, filled: bool = False) -> dict[str, Element]:
    """A round speech bubble."""
    return {"bubble": shape("M20.5 11.5a8.5 8.5 0 0 1-12.4 7.55L3.5 20.5L4.95 15.9A8.5 8.5 0 1 1 20.5 11.5Z", filled)}


@ICONS.register(name="social.repost")
def repost() -> dict[str, Element]:
    """Two arrows passing a post on: one up then right, one right then down."""
    return {"arrows": outline("M13 17.5H8.5a2 2 0 0 1-2-2V6.5M3.5 9.5L6.5 6.5L9.5 9.5"
                              "M11 6.5H15.5a2 2 0 0 1 2 2V17.5M14.5 14.5L17.5 17.5L20.5 14.5")}


@ICONS.register(name="social.hashtag")
def hashtag() -> dict[str, Element]:
    """The number sign used to tag a topic."""
    return {"sign": outline("M9.5 3.5L7.5 20.5M16.5 3.5L14.5 20.5M4 9H20.5M3.5 15H20")}


@ICONS.register(name="social.trophy")
def trophy(*, filled: bool = False) -> dict[str, Element]:
    """A trophy cup on a stand."""
    return {"cup": shape("M7.5 3.5H16.5V10a4.5 4.5 0 0 1-9 0Z", filled),
            "handles": outline("M7.5 5.5H4.5V7a3 3 0 0 0 3 3M16.5 5.5H19.5V7a3 3 0 0 1-3 3"),
            "stand": outline("M12 14.5V20.5M8.5 20.5H15.5")}


@ICONS.register(name="social.medal")
def medal(*, filled: bool = False) -> dict[str, Element]:
    """A medal hanging from a ribbon."""
    return {"ribbon": outline("M10.25 9.75L7.5 3H16.5L13.75 9.75"),
            "medal": shape("M17.5 15a5.5 5.5 0 1 1-11 0a5.5 5.5 0 1 1 11 0Z", filled)}


@ICONS.register(name="social.crown")
def crown(*, filled: bool = False) -> dict[str, Element]:
    """A crown with three points."""
    return {"crown": shape("M3.5 7.5L7.75 12L12 5L16.25 12L20.5 7.5L19 17.5H5Z", filled), "band": outline("M5 20.5H19")}


@ICONS.register(name="social.sparkles")
def sparkles(*, filled: bool = False) -> dict[str, Element]:
    """A large four-pointed sparkle with a small one beside it."""
    return {"sparkle": shape("M10.5 3Q11.25 9.75 18 10.5Q11.25 11.25 10.5 18Q9.75 11.25 3 10.5Q9.75 9.75 10.5 3Z", filled),
            "small": outline("M18.5 15.5V20.5M16 18H21")}
