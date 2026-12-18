"""
Constants for ``svgwriter.motion.video``: defaults, tables and patterns.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from ..._internal._typing import TransformKind

__all__ = [
    "BAKE_DIGITS",
    "GIF_SUFFIX",
    "BAKE_DISCRETE",
    "BAKE_DOCUMENTS",
    "BAKE_HIDDEN",
    "BAKE_INITIAL",
    "BAKE_PARTS",
    "BAKE_PLACEHOLDER",
    "BAKE_TOLERANCE",
    "BAKE_VISIBILITY",
    "BAKE_VISIBLE",
    "BOB_HEIGHT",
    "BOB_PERIOD",
    "BREATHE_AMOUNT",
    "BREATHE_PERIOD",
    "CACHE_ENTRIES",
    "CACHE_ENV",
    "CACHE_FOLDER",
    "CACHE_LIMIT",
    "CACHE_PARTIAL",
    "CHANNELS",
    "CHANNEL_MAX",
    "DEFAULT_SOURCE_FPS",
    "DEGREES_PER_TURN",
    "DURATION_RE",
    "EVEN_PAD",
    "FFMPEG",
    "FOOTAGE_EMBED_LIMIT",
    "FOOTAGE_MEDIA_TYPES",
    "FPS_RE",
    "FRAME_PATTERN",
    "FRAME_SUFFIX",
    "GIF_FILTER",
    "IMAGE_HREF",
    "VIDEO_FLAGS",
    "VIDEO_GEOMETRY",
    "VIDEO_FIT",
    "VIDEO_STYLE",
    "VIDEO_DIGITS",
    "LOOP_SLACK",
    "PARAMETER_FPS",
    "PARAMETER_RELEASE",
    "OUTPUTS",
    "PNG_SIGNATURE",
    "PNG_SIZE_OFFSET",
    "RGBA_CHANNELS",
    "RGBA_DTYPE",
    "SCENE_FORMAT",
    "SCENE_HEIGHT",
    "SCENE_RENDERER",
    "SCENE_RUN_NAME",
    "SCENE_SCRIPT",
    "SCENE_SVG",
    "SCENE_WIDTH",
    "SECONDS_PER_HOUR",
    "SECONDS_PER_MINUTE",
    "SEEK_LEAD",
    "PROBE_TIMEOUT",
    "STALL_TIMEOUT",
    "STDERR_TAIL",
    "STREAM_RE",
    "TIMECOUNT_RE",
    "TIME_SCALE",
    "VIDEO_FORMATS",
    "WIGGLE_ANGLE",
    "WIGGLE_PERIOD",
]

FFMPEG: Final = "ffmpeg"
STDERR_TAIL: Final = 2000
CACHE_FOLDER: Final = "video"
CACHE_ENV: Final = "SVGWRITER_VIDEO_CACHE"
"""Environment variable naming another folder for the video cache."""
CACHE_ENTRIES: Final = 64
CACHE_LIMIT: Final = 1 << 30
"""Bytes the video cache may hold before the least recently used videos are dropped."""
CACHE_PARTIAL: Final = ".partial-"
PROBE_TIMEOUT: Final = 30.0
"""Seconds ffmpeg may take to describe a file or decode one frame."""
STALL_TIMEOUT: Final = 120.0
"""Seconds a streaming ffmpeg may go without taking or giving a frame before its process tree is stopped."""
EVEN_PAD: Final = "pad=ceil(iw/2)*2:ceil(ih/2)*2"
GIF_FILTER: Final = "split[a][b];[a]palettegen=reserve_transparent=1[p];[b][p]paletteuse"
OUTPUTS: Final = {
    ".mp4": ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-vf", EVEN_PAD, "-movflags", "+faststart"],
    ".m4v": ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-vf", EVEN_PAD],
    ".mov": ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-vf", EVEN_PAD],
    ".webm": ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p"],
    ".gif": ["-filter_complex", GIF_FILTER, "-loop", "0"],
    ".apng": ["-plays", "0", "-f", "apng"],
    ".png": ["-start_number", "0", "-f", "image2"],
}

TIMECOUNT_RE: Final = re.compile(r"^\s*([+-]?\d*\.?\d+)\s*(ms|s|min|h)?\s*$")
TIME_SCALE: Final = {"ms": 0.001, "s": 1.0, "min": 60.0, "h": 3600.0, None: 1.0}
SECONDS_PER_MINUTE: Final = 60.0
SECONDS_PER_HOUR: Final = 3600.0


PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
PNG_SIZE_OFFSET: Final = 16
RGBA_CHANNELS: Final = 4
RGBA_DTYPE: Final = "uint8"

CHANNELS: Final = 4
CHANNEL_MAX: Final = 255.0
STREAM_RE: Final = re.compile(r"Stream #\S+.*?Video:.*?(\d{2,5})x(\d{2,5})")
FPS_RE: Final = re.compile(r"(\d+(?:\.\d+)?) (?:fps|tbr)")
DURATION_RE: Final = re.compile(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)")
DEFAULT_SOURCE_FPS: Final = 25.0
FOOTAGE_EMBED_LIMIT: Final = 8 << 20
"""Largest file, in bytes, a notebook embeds to play footage inline."""
FOOTAGE_MEDIA_TYPES: Final = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm",
                              ".gif": "image/gif", ".apng": "image/apng"}
"""Frame rate assumed for a video file that does not state one."""
SEEK_LEAD: Final = 0.25
"""Fraction of a frame to seek before a frame's time, so rounding never lands on the next frame."""

SCENE_WIDTH: Final = 640.0
SCENE_HEIGHT: Final = 360.0
SCENE_RENDERER: Final = "raster"
SCENE_FORMAT: Final = "mp4"
SCENE_RUN_NAME: Final = "__scene__"
SCENE_SCRIPT: Final = ".py"
SCENE_SVG: Final = ".svg"
FRAME_SUFFIX: Final = ".png"
IMAGE_HREF: Final = "xlink:href"
"""The attribute key under which an ``<image>`` holds its embedded pixels."""
VIDEO_FLAGS: Final = ("controls", "autoplay", "loop", "muted")
"""The playback switches of a video, in the order they are written."""
VIDEO_GEOMETRY: Final = frozenset({"x", "y", "width", "height", "preserveAspectRatio", IMAGE_HREF})
"""The attributes of a video written on its poster and its frame rather than on the group around them."""
VIDEO_FIT: Final = {"none": "fill", "slice": "cover"}
"""CSS ``object-fit`` for an image ``preserveAspectRatio`` (its last word, or ``none``); anything else contains."""
VIDEO_STYLE: Final = "display:block;width:100%;height:100%;object-fit:{fit}"
VIDEO_DIGITS: Final = 6
"""Decimal places of the times a video saves."""
VIDEO_FORMATS: Final = (".mp4", ".m4v", ".mov", ".webm", ".gif", ".apng")
"""Containers ``to_video()`` writes."""
GIF_SUFFIX: Final = ".gif"
"""Animations saved under this suffix use the built-in encoder when ffmpeg is missing."""
FRAME_PATTERN: Final = "{stem}_%04d{suffix}"
WIGGLE_ANGLE: Final = 6.0
WIGGLE_PERIOD: Final = 0.5
BOB_HEIGHT: Final = 4.0
BOB_PERIOD: Final = 2.0
BREATHE_AMOUNT: Final = 0.05
BREATHE_PERIOD: Final = 2.0
BAKE_TOLERANCE: Final = 0.01
BAKE_DIGITS: Final = 6
BAKE_DOCUMENTS: Final = frozenset({".svg", ".svgz", ".html", ".htm", ".pptx"})
BAKE_DISCRETE: Final = frozenset({
    "class", "id", "role", "href", "xlink:href", "font-family", "text-anchor", "dominant-baseline", "display",
    "visibility", "fill-rule", "clip-rule", "stroke-linecap", "stroke-linejoin", "clip-path", "mask", "filter",
    "marker-start", "marker-mid", "marker-end", "font-weight", "font-style", "preserveAspectRatio",
})
BAKE_VISIBILITY: Final = "visibility"
BAKE_HIDDEN: Final = "hidden"
BAKE_VISIBLE: Final = "visible"
BAKE_PLACEHOLDER: Final = "\x00"
BAKE_PARTS: Final[tuple[tuple[TransformKind, tuple[float, ...]], ...]] = (
    ("translate", (0.0, 0.0)), ("rotate", (0.0,)), ("skewX", (0.0,)), ("scale", (1.0, 1.0)))
DEGREES_PER_TURN: Final = 360.0
BAKE_INITIAL: Final = {
    "class": "", "display": "inline", "visibility": "visible", "stroke-dasharray": "none", "font-weight": "normal",
    "font-style": "normal", "text-anchor": "start", "fill-rule": "nonzero", "clip-rule": "nonzero",
    "stroke-linecap": "butt", "stroke-linejoin": "miter", "clip-path": "none", "mask": "none", "filter": "none",
    "marker-start": "none", "marker-mid": "none", "marker-end": "none",
}
PARAMETER_FPS: Final = 30.0
"""Samples a second when a component's animated parameters are baked into SMIL."""
PARAMETER_RELEASE: Final = 1e-3
"""Seconds after a tween that does not freeze at which its parameter is back to the value before it."""
LOOP_SLACK: Final = 1e-6
"""Seconds an animation may differ from the scene duration and still count as spanning it when looping."""
