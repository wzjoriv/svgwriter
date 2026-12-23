"""
The file icons: pages, folders, storage in the cloud, and the marks of code and its history.
"""

from __future__ import annotations

from ...model.elements import Element
from ._constants import GAP, STROKE
from ._draw import group, outline, shape, solid
from ._geometry import Cloud, box, circle, near_polyline, path_data, polyline, trim
from ._registry import ICONS

__all__: list[str] = []

PAGE = "M6.5 3H14L19 8V19.5a1.5 1.5 0 0 1-1.5 1.5H6.5A1.5 1.5 0 0 1 5 19.5V4.5A1.5 1.5 0 0 1 6.5 3Z"
"""A page with its top right corner cut off for the fold."""
FOLD = "M14 3V8H19"
FOLDER = "M4.5 5H9.5L11.5 7.5H19.5a1.5 1.5 0 0 1 1.5 1.5V17.5a1.5 1.5 0 0 1-1.5 1.5H4.5A1.5 1.5 0 0 1 3 17.5V6.5A1.5 1.5 0 0 1 4.5 5Z"
"""A folder with a tab at its top left."""


def _page(mark: str, filled: bool) -> dict[str, Element]:
    """The folded page with the lines *mark* on it, carved out of the solid page when *filled*."""
    if filled:
        return {"page": solid(PAGE, FOLD + mark)}
    return {"page": outline(PAGE), "fold": outline(FOLD), "mark": outline(mark)}


@ICONS.register(name="files.file")
def file(*, filled: bool = False) -> dict[str, Element]:
    """A page with its top right corner folded."""
    return {"page": shape(PAGE, filled), "fold": outline(FOLD)}


@ICONS.register(name="files.file_text")
def file_text(*, filled: bool = False) -> dict[str, Element]:
    """A page with lines of text."""
    return _page("M8.5 12.5H15.5M8.5 16.5H13.5", filled)


@ICONS.register(name="files.file_plus")
def file_plus(*, filled: bool = False) -> dict[str, Element]:
    """A page with a plus sign: a new file."""
    return _page("M12 11.5V17.5M9 14.5H15", filled)


@ICONS.register(name="files.folder")
def folder(*, filled: bool = False) -> dict[str, Element]:
    """A folder with a tab."""
    return {"folder": shape(FOLDER, filled)}


@ICONS.register(name="files.folder_plus")
def folder_plus(*, filled: bool = False) -> dict[str, Element]:
    """A folder with a plus sign: a new folder."""
    mark = "M12 10.5V16M9.25 13.25H14.75"
    if filled:
        return {"folder": solid(FOLDER, mark)}
    return {"folder": outline(FOLDER), "mark": outline(mark)}


@ICONS.register(name="files.folder_open")
def folder_open(*, filled: bool = False) -> dict[str, Element]:
    """An open folder, its front leaning forward."""
    return {"back": outline("M3 18.5V6.5A1.5 1.5 0 0 1 4.5 5H9.5L11.5 7.5H17.5A1.5 1.5 0 0 1 19 9V10.5"),
            "front": shape("M3 19L6.1 11.6A1.5 1.5 0 0 1 7.5 10.5H20.6a1 1 0 0 1 .9 1.4L18.6 18.1A1.5 1.5 0 0 1 17.2 19Z", filled)}


@ICONS.register(name="files.archive")
def archive(*, filled: bool = False) -> dict[str, Element]:
    """A storage box with its lid and handle."""
    return {"lid": shape(box(3, 4, 18, 5, 1.5), filled),
            "box": outline("M4.5 9V18.5a2 2 0 0 0 2 2H17.5a2 2 0 0 0 2-2V9M10 13H14")}


@ICONS.register(name="files.clipboard")
def clipboard(*, filled: bool = False) -> dict[str, Element]:
    """A clipboard with its clip."""
    clip = box(8.5, 2.5, 7, 4, 1.5)
    if filled:
        return {"board": solid(box(5, 4.5, 14, 16.5, 2), path_data(clip, closed=True))}
    return {"board": outline("M8.5 4.5H7a2 2 0 0 0-2 2V19a2 2 0 0 0 2 2H17a2 2 0 0 0 2-2V6.5a2 2 0 0 0-2-2H15.5"),
            "clip": outline(clip)}


CLOUD = Cloud(7, 3, 12.5, 8.5, 4.75, 17.5, 3.5, 15)
"""The cloud an arrow goes in or out of."""


def _cloud_arrow(arrow: list[tuple[float, float]], head: list[tuple[float, float]]) -> dict[str, Element]:
    """The cloud broken where the arrow along *arrow* (its head through *head*) passes, with a clear gap."""
    near_shaft, near_head = near_polyline(arrow, GAP + STROKE), near_polyline(head, GAP + STROKE)
    kept = trim(CLOUD.segments(), lambda x, y: near_shaft(x, y) or near_head(x, y))
    return {"cloud": outline(kept), "arrow": outline(polyline(arrow) + polyline(head))}


@ICONS.register(name="files.cloud_upload")
def cloud_upload() -> dict[str, Element]:
    """An arrow rising out of a cloud."""
    return _cloud_arrow([(12, 21), (12, 11.5)], [(9, 14.5), (12, 11.5), (15, 14.5)])


@ICONS.register(name="files.cloud_download")
def cloud_download() -> dict[str, Element]:
    """An arrow coming down out of a cloud."""
    return _cloud_arrow([(12, 11.5), (12, 21)], [(9, 18), (12, 21), (15, 18)])


@ICONS.register(name="files.attachment")
def attachment() -> dict[str, Element]:
    """A paper clip."""
    return {"clip": outline("M19.5 11.5L12.25 18.75a4.6 4.6 0 0 1-6.5-6.5L13 5a3.07 3.07 0 0 1 4.34 4.34L10.1 16.6"
                            "a1.53 1.53 0 0 1-2.17-2.17L14.5 7.9")}


@ICONS.register(name="files.code")
def code() -> dict[str, Element]:
    """Angle brackets around a slash."""
    return {"brackets": outline("M8 7L3 12L8 17M16 7L21 12L16 17"), "slash": outline("M13.5 5L10.5 19")}


@ICONS.register(name="files.terminal")
def terminal() -> dict[str, Element]:
    """A prompt in a window: a chevron and a cursor line."""
    return {"window": outline("M5 4H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z"),
            "prompt": outline("M7 9L10 12L7 15M12 15H17")}


@ICONS.register(name="files.bug")
def bug(*, filled: bool = False) -> dict[str, Element]:
    """A beetle with six legs: a fault in a program."""
    body = box(7, 8, 10, 13, 5)
    parts: dict[str, Element] = {
        "head": outline("M9 8.5V7.5a3 3 0 0 1 6 0V8.5"),
        "legs": outline("M7 13H3.5M7 17.5L4 19.5M7.5 10L4.5 7.5M17 13H20.5M17 17.5L20 19.5M16.5 10L19.5 7.5")}
    if filled:
        parts["body"] = solid(body, "M12 12V21")
    else:
        parts["body"] = outline(body)
        parts["seam"] = outline("M12 12V20.5")
    return parts


@ICONS.register(name="files.branch")
def branch() -> dict[str, Element]:
    """A line splitting in two, the ends as rings: a branch of a history."""
    return {"lines": outline("M7 8.5V15.5M17 8.5C17 12.5 7 11.5 7 15.5"),
            "ends": group(*(outline(circle(x, y, 2.5)) for x, y in ((7, 6), (17, 6), (7, 18))))}


@ICONS.register(name="files.merge")
def merge() -> dict[str, Element]:
    """A side line joining a main one, the ends as rings: two histories merged."""
    return {"lines": outline("M7 8.5V15.5M7 8.5C7 12 10.5 13.5 14.5 13.5"),
            "ends": group(*(outline(circle(x, y, 2.5)) for x, y in ((7, 6), (7, 18), (17, 13.5))))}


@ICONS.register(name="files.commit")
def commit() -> dict[str, Element]:
    """A ring on a line: one saved change in a history."""
    return {"line": outline("M3 12H8.5M15.5 12H21"), "ring": outline(circle(12, 12, 3.5))}

