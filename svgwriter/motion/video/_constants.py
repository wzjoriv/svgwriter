"""
Constants for ``svgwriter.motion.video``: defaults, tables and patterns.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from ..._internal._constants import XLINK_HREF

if TYPE_CHECKING:
    from ..._internal._typing import TransformKind

__all__ = [
    "ALPHA_DECODERS",
    "ALPHA_MODE",
    "ALPHA_MODE_RE",
    "ANY_SUFFIX",
    "APNG_SUFFIX",
    "ASYNC_LOAD",
    "ASYNC_SAVE",
    "BUILTIN_VIDEO",
    "FFMPEG_TITLE",
    "PYAV",
    "PYAV_ALPHA_FORMAT",
    "PYAV_CODECS",
    "PYAV_MODULE",
    "PYAV_PIXEL_FORMAT",
    "VIDEO_BACKEND_KIND",
    "VIDEO_BACKEND_ORDER",
    "VIDEO_READ",
    "VIDEO_WRITE",
    "WEBCODECS",
    "AVC_LEVELS",
    "AVC_PROFILES",
    "ENCODE_QUEUE_LIMIT",
    "KEY_FRAME_SECONDS",
    "MACROBLOCK",
    "QUEUE_PAUSE",
    "VIDEO_BITS_PER_PIXEL",
    "VP9_LEVELS",
    "WEB_CODECS",
    "WEB_VIDEO_CONTAINERS",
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
    "FFMPEG_SUFFIXES",
    "OPAQUE",
    "FOOTAGE_EMBED_LIMIT",
    "FOOTAGE_MEDIA_TYPES",
    "FPS_RE",
    "FRAME_PATTERN",
    "FRAME_SUFFIX",
    "GIF_FILTER",
    "VIDEO_FLAGS",
    "VIDEO_GEOMETRY",
    "VIDEO_FIT",
    "VIDEO_STYLE",
    "VIDEO_DIGITS",
    "LOOP_SLACK",
    "PARAMETER_FPS",
    "PARAMETER_RELEASE",
    "OUTPUTS",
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
    "STREAM_CODEC_RE",
    "STREAM_RE",
    "TIMECOUNT_RE",
    "TIME_SCALE",
    "VIDEO_FORMATS",
    "WIGGLE_ANGLE",
    "WIGGLE_PERIOD",
]

FFMPEG: Final = "ffmpeg"
FFMPEG_SUFFIXES: Final = frozenset({".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi", ".gif", ".apng", ".png"})
"""The suffixes the ffmpeg backend names; it takes any other too, after the backends that name it."""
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


PNG_SIZE_OFFSET: Final = 16
RGBA_CHANNELS: Final = 4
RGBA_DTYPE: Final = "uint8"

CHANNELS: Final = 4
CHANNEL_MAX: Final = 255.0
OPAQUE: Final = 255
"""The alpha of an opaque uint8 pixel."""
STREAM_RE: Final = re.compile(r"Stream #\S+.*?Video:.*?(?<![\w.])(\d{1,5})x(\d{1,5})\b")
"""The first video stream and its size; the size is a whole word, so a codec tag (``0x31637661``) is not one."""
FPS_RE: Final = re.compile(r"(\d+(?:\.\d+)?) (?:fps|tbr)")
DURATION_RE: Final = re.compile(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)")
STREAM_CODEC_RE: Final = re.compile(r"Video: (\w+)")
ALPHA_MODE_RE: Final = re.compile(r"^\s*alpha_mode\s*:\s*1\s*$", re.MULTILINE)
"""The metadata line of a WebM/Matroska VP8 or VP9 stream whose frames carry an alpha channel."""
ALPHA_MODE: Final = "alpha_mode"
ALPHA_DECODERS: Final = {"vp9": "libvpx-vp9", "vp8": "libvpx"}
"""The decoders that read the alpha channel of VP9 and VP8 streams; FFmpeg's own ones drop it."""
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
VIDEO_FLAGS: Final = ("controls", "autoplay", "loop", "muted")
"""The playback switches of a video, in the order they are written."""
VIDEO_GEOMETRY: Final = frozenset({"x", "y", "width", "height", "preserveAspectRatio", XLINK_HREF})
"""The attributes of a video written on its poster and its frame rather than on the group around them."""
VIDEO_FIT: Final = {"none": "fill", "slice": "cover"}
"""CSS ``object-fit`` for an image ``preserveAspectRatio`` (its last word, or ``none``); anything else contains."""
VIDEO_STYLE: Final = "display:block;width:100%;height:100%;object-fit:{fit}"
VIDEO_DIGITS: Final = 6
"""Decimal places of the times a video saves."""
VIDEO_FORMATS: Final = (".mp4", ".m4v", ".mov", ".webm", ".gif", ".apng")
"""Containers ``to_video()`` writes."""
GIF_SUFFIX: Final = ".gif"
APNG_SUFFIX: Final = ".apng"
"""Animations saved under these suffixes use the built-in encoders when ffmpeg is missing."""
WEB_VIDEO_CONTAINERS: Final = {".mp4": "mp4", ".m4v": "m4v", ".mov": "mov", ".webm": "webm"}
"""Video files the browser's WebCodecs encoder writes when ffmpeg is missing, and their container family."""
WEB_CODECS: Final = {"webm": ("vp9", "vp8"), "mp4": ("avc", "vp9"), "m4v": ("avc",), "mov": ("avc",)}
"""The codecs tried for each container, best first."""
AVC_PROFILES: Final = ("6400", "4D00", "42E0")
"""H.264 High, Main and Constrained Baseline, as the profile and constraint bytes of a codec string."""
AVC_LEVELS: Final = (
    (10, 99, 1485), (11, 396, 3000), (12, 396, 6000), (13, 396, 11880), (20, 396, 11880), (21, 792, 19800),
    (22, 1620, 20250), (30, 1620, 40500), (31, 3600, 108000), (32, 5120, 216000), (40, 8192, 245760),
    (41, 8192, 245760), (42, 8704, 522240), (50, 22080, 589824), (51, 36864, 983040), (52, 36864, 2073600),
    (60, 139264, 4177920), (61, 139264, 8355840), (62, 139264, 16711680),
)
"""H.264 levels: ``level_idc``, then the most macroblocks a frame and a second."""
VP9_LEVELS: Final = (
    (10, 36864, 829440), (11, 73728, 2764800), (20, 122880, 4608000), (21, 245760, 9216000),
    (30, 552960, 20736000), (31, 983040, 36864000), (40, 2228224, 83558400), (41, 2228224, 160432128),
    (50, 8912896, 311951360), (51, 8912896, 588251136), (52, 8912896, 1176502272), (60, 35651584, 1176502272),
    (61, 35651584, 2353004544), (62, 35651584, 4706009088),
)
"""VP9 levels: the level as two digits, then the most luma samples a picture and a second."""
MACROBLOCK: Final = 16
KEY_FRAME_SECONDS: Final = 2.0
"""Seconds between the key frames asked of the browser's encoder, so players can seek."""
VIDEO_BITS_PER_PIXEL: Final = 0.1
"""The bit rate asked of the browser's encoder, per pixel of every frame."""
ENCODE_QUEUE_LIMIT: Final = 8
"""Frames the browser's encoder may hold before rendering waits for it to catch up."""
QUEUE_PAUSE: Final = 0.001
"""Seconds to yield to the page while the encoder catches up."""
ASYNC_SAVE: Final = "await doc.save_async(path) or await scene.save_async(path)"
"""The asynchronous calls that save video in the browser without JavaScript Promise Integration."""
ASYNC_LOAD: Final = "footage = await footage.load_async() first"
"""The asynchronous call that reads footage frames in the browser without JavaScript Promise Integration."""
VIDEO_BACKEND_KIND: Final = "video_backend"
"""The registry kind of the video backends: ``svg.registry.video_backend``, entry points ``svgwriter.video_backend``."""
BUILTIN_VIDEO: Final = "builtin"
PYAV: Final = "pyav"
WEBCODECS: Final = "webcodecs"
FFMPEG_TITLE: Final = "the ffmpeg program"
VIDEO_BACKEND_ORDER: Final = (FFMPEG, PYAV, WEBCODECS, BUILTIN_VIDEO)
"""The video backends tried, best first, when neither the call nor the session chooses one."""
VIDEO_WRITE: Final = "write"
VIDEO_READ: Final = "read"
"""The two things a video backend may do, as the first word of a need (``"write .mp4"``, ``"read .webm"``)."""
ANY_SUFFIX: Final = "*"
"""In a backend's ``writes`` or ``reads``: every file suffix."""
PYAV_MODULE: Final = "av"
PYAV_CODECS: Final = {
    ".mp4": ("libx264", "h264", "libopenh264", "mpeg4"),
    ".m4v": ("libx264", "h264", "libopenh264", "mpeg4"),
    ".mov": ("libx264", "h264", "libopenh264", "mpeg4"),
    ".mkv": ("libx264", "h264", "libopenh264", "libvpx-vp9", "mpeg4"),
    ".webm": ("libvpx-vp9", "libvpx"),
}
"""The encoders PyAV tries for each suffix it writes, best first: the first its FFmpeg build has is used."""
PYAV_PIXEL_FORMAT: Final = "yuv420p"
PYAV_ALPHA_FORMAT: Final = "yuva420p"
"""The pixel format of VP9 frames that keep transparency."""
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
