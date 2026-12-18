"""
A video in SVG markup: the address its footage plays from, and the live ``<video>`` written over its poster.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote, unquote, urlsplit
from urllib.request import url2pathname

from ..._internal._constants import MEDIA_DATA, XHTML_NS
from ...model.elements.core import UnknownElement
from ...model.elements.structure import Image
from ._constants import VIDEO_DIGITS, VIDEO_FIT, VIDEO_FLAGS, VIDEO_GEOMETRY, VIDEO_STYLE

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ._element import Video
    from ._footage import Footage

__all__ = ["address", "footage_at", "stand_in"]

_FRAGMENT = "#t="


def _seconds(value: float) -> str:
    return f"{round(value, VIDEO_DIGITS):g}"


def address(footage: Footage) -> str | None:
    """Where a browser finds *footage*: its file as a relative path or ``file:`` URI, with ``#t=start,end`` for a part."""
    if footage.path is None:
        return None
    path = footage.path
    base = path.as_uri() if path.is_absolute() else quote(path.as_posix())
    frames = footage._indices
    if frames is None or footage._whole_file() or not frames:
        return base
    fps = footage._source.fps
    return f"{base}{_FRAGMENT}{_seconds(frames.start / fps)},{_seconds((frames[-1] + 1) / fps)}"


def footage_at(src: str, root: Element | None) -> Footage:
    """The footage *src* names, a relative path read against the file *root* was opened from."""
    from ._footage import Footage

    base, _, fragment = src.partition("#")
    parts = urlsplit(base)
    if parts.scheme == "file":
        path = Path(url2pathname(unquote(parts.path)))
    elif parts.scheme and len(parts.scheme) > 1:
        raise FileNotFoundError(f"the video {src!r} is not a local file")
    else:
        path = Path(unquote(base))
    if not path.is_absolute():
        source = root.__dict__.get("_source_path") if root is not None else None
        path = Path(os.fspath(source)).parent / path if source else path
    footage = Footage(path)
    if fragment.startswith(_FRAGMENT[1:]):
        start, _, end = fragment[len(_FRAGMENT) - 1:].partition(",")
        footage = footage.trim(float(start or 0), float(end) if end else None)
    return footage


def _live(video: Video, src: str) -> Element:
    fit = str(video.get("preserveAspectRatio") or "")
    style = VIDEO_STYLE.format(fit=VIDEO_FIT.get(fit if fit == "none" else fit.rpartition(" ")[2], "contain"))
    played = src
    if video.start:
        head, _, fragment = src.partition(_FRAGMENT)
        first, _, end = fragment.partition(",")
        played = f"{head}{_FRAGMENT}{_seconds(float(first or 0) + video.start)}" + (f",{end}" if end else "")
    flags = {name: name for name in VIDEO_FLAGS if getattr(video, name)}
    live = UnknownElement("video", "", namespace=XHTML_NS)
    live.attributes.update({"src": played, **flags, "playsinline": "playsinline", "style": style})
    frame = UnknownElement("foreignObject", live)
    frame.attributes.update({key: video.attributes[key] for key in ("x", "y", "width", "height")
                             if key in video.attributes})
    return frame


def stand_in(video: Video) -> tuple[frozenset[str], dict[str, str], list[Element]] | None:
    """How *video* is written: its poster ``<image>`` under a ``<foreignObject>`` holding a live ``<video>``."""
    src = video.src
    if src is None:
        return None
    poster = Image.from_attributes({key: value for key, value in video.attributes.items() if key in VIDEO_GEOMETRY})
    data = {MEDIA_DATA: src}
    if video.start:
        data["start"] = _seconds(video.start)
    if video.time != video.start:
        data["time"] = _seconds(video.time)
    data["play"] = " ".join(name for name in VIDEO_FLAGS if getattr(video, name))
    return VIDEO_GEOMETRY, data, [poster, _live(video, src)]
