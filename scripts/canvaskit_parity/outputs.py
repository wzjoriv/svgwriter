"""
Browser output cases: animated PNG, GIF and video files written without ffmpeg, the page's video encoder and
clipboard, and what the browser refuses.

Node has no WebCodecs and no clipboard, so ``run.mjs`` gives Pyodide stand-ins for ``VideoEncoder``,
``VideoFrame``, ``ClipboardItem`` and ``navigator.clipboard`` (``browser_fakes.mjs``) whenever the real ones are
missing. The stand-in encoder turns each frame into the SHA-256 of its pixels, as the desktop stand-in does, so the
files written through it must match the desktop's byte for byte; that checks the JavaScript glue and the muxers, not
a real encoder.
"""

from __future__ import annotations

import hashlib
import json
import time

import numpy as np

import svgwriter as svg

FPS = 8.0
SIZE = (24, 16)
COUNT = 6
REPEATS = 3
AVC_DESCRIPTION = b"\x01avcC"
CONTAINERS = ("webm", "mp4", "mov")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def moving() -> svg.Document:
    """A small opaque animation: a dot moving across and a square fading in."""
    doc = svg.Document(48, 32)
    doc.rect(0, 0, 48, 32, fill="white")
    dot = doc.circle(8, 16, 6, fill="tomato", stroke="navy", stroke_width=2)
    dot.animate.translate(32, 0, duration=0.5)
    doc.rect(4, 4, 10, 6, fill="teal").animate.fade_in(duration=0.5)
    return doc


def _arrays() -> list[np.ndarray]:
    """Opaque synthetic frames, the same on every platform."""
    width, height = SIZE
    rows, columns = np.mgrid[0:height, 0:width]
    found = []
    for index in range(COUNT):
        image = np.empty((height, width, 4), np.uint8)
        image[..., 0] = (columns * 10 + index * 40) % 256
        image[..., 1] = (rows * 15) % 256
        image[..., 2] = (index * 50) % 256
        image[..., 3] = 255
        found.append(image)
    return found


def _frames() -> list:
    from svgwriter.motion.video import Frame

    width, height = SIZE
    return [Frame(index, index / FPS, width, height, image.tobytes(), png=False)
            for index, image in enumerate(_arrays())]


def _chunks() -> list:
    from svgwriter._internal._codecs._chunks import MICROSECONDS, VideoChunk

    step = round(MICROSECONDS / FPS)
    return [VideoChunk(hashlib.sha256(image.tobytes()).digest(), index % 3 == 0, index * step, step)
            for index, image in enumerate(_arrays())]


def _codecs():
    """The desktop's stand-in encoder; None in the browser, which uses the page's."""
    from svgwriter._internal._platform import in_browser

    if in_browser():
        return None
    from tests.motion.video.web_codecs import FakeCodecs

    return FakeCodecs(description=AVC_DESCRIPTION)


def _digest(data: bytes) -> str:
    return f"{len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()}"


async def exact() -> dict[str, str]:
    """Files written in pure Python from the same inputs, which must match byte for byte."""
    from svgwriter._internal._codecs._gif import encode_gif_animation
    from svgwriter._internal._codecs._mp4 import mux_mp4
    from svgwriter._internal._codecs._webm import mux_webm
    from svgwriter.formats.export._raster._animated import encode_apng
    from svgwriter.motion.video._webcodecs import encode_web_video

    width, height = SIZE
    cases = {
        "gif animation": lambda: encode_gif_animation(_arrays(), FPS),
        "apng animation": lambda: encode_apng(_arrays(), FPS),
        "webm mux": lambda: mux_webm(_chunks(), "vp9", width, height, FPS),
        "mp4 mux": lambda: mux_mp4(_chunks(), "avc", AVC_DESCRIPTION, width, height),
        "mov mux": lambda: mux_mp4(_chunks(), "avc", AVC_DESCRIPTION, width, height, container="mov"),
    }
    found = {}
    for name, case in cases.items():
        try:
            found[name] = _digest(case())
        except Exception as error:  # noqa: BLE001
            found[name] = f"error: {type(error).__name__}: {error}"
    for container in CONTAINERS:
        try:
            found[f"{container} through the page encoder"] = _digest(
                await encode_web_video(_frames(), container, FPS, _codecs()))
        except Exception as error:  # noqa: BLE001
            found[f"{container} through the page encoder"] = f"error: {type(error).__name__}: {error}"
    return found


def _animation_frames() -> list[bytes]:
    from tests._internal._codecs.bitstreams import apng_frames

    return apng_frames(moving().export("png", animate=True, fps=FPS))


def raster() -> dict:
    """Each frame of the animated PNG of :func:`moving`, drawn by the active backend, as a PNG of its own."""
    return {f"animation frame {index}": (lambda index=index: _animation_frames()[index]) for index in range(4)}


async def timings() -> dict[str, float]:
    """Milliseconds per frame for the animated PNG and GIF of :func:`moving`, and for the page encoder's glue."""
    from svgwriter.motion.video._webcodecs import encode_web_video

    found = {}
    for name, write in (("apng export, ms per frame", lambda: moving().export("png", animate=True, fps=FPS)),
                        ("gif export, ms per frame", lambda: moving().export("gif", fps=FPS))):
        write()
        start = time.perf_counter()
        for _ in range(REPEATS):
            write()
        found[name] = (time.perf_counter() - start) / REPEATS / 4 * 1e3
    start = time.perf_counter()
    for _ in range(REPEATS):
        await encode_web_video(_frames(), "webm", FPS, _codecs())
    found["page encoder glue, ms per frame"] = (time.perf_counter() - start) / REPEATS / COUNT * 1e3
    return found


async def _check(name: str, run, found: dict[str, list]) -> None:
    try:
        ok, detail = await run()
    except Exception as error:  # noqa: BLE001
        ok, detail = False, f"{type(error).__name__}: {error}"
    found[name] = [ok, detail]


def _refused(error: Exception, *words: str) -> tuple[bool, str]:
    text = f"{type(error).__name__}: {error}"
    return all(word in str(error) for word in words), text


async def checks() -> dict[str, list]:
    """What only the browser does: each check's name, whether it behaved, and what happened."""
    from svgwriter._internal._platform import can_wait, find_executable

    waits = can_wait()
    found: dict[str, list] = {"promise integration": [True, "run_sync works" if waits else "no run_sync"]}

    async def pdf():
        try:
            svg.Document(10, 10).export("pdf")
        except Exception as error:  # noqa: BLE001
            return _refused(error, "PDF", "SVG, PNG or JPEG")
        return False, "PDF export worked"

    async def programs():
        return find_executable("ffmpeg") is None, f"ffmpeg found: {find_executable('ffmpeg')}"

    async def save_sync():
        try:
            path = moving().save("/tmp/moving.webm")
        except Exception as error:  # noqa: BLE001
            return (False, f"{type(error).__name__}: {error}") if waits else _refused(error, "save_async")
        data = path.read_bytes()
        return waits and data[:4] == bytes.fromhex("1a45dfa3"), _digest(data)

    async def save_async():
        data = (await moving().save_async("/tmp/moving.mp4")).read_bytes()
        return data[4:8] == b"ftyp", _digest(data)

    async def built_in(suffix: str, start: bytes):
        data = moving().save(f"/tmp/moving{suffix}").read_bytes()
        return data.startswith(start), _digest(data)

    async def copy():
        written = svg.clipboard.copy(moving())
        return "image/png" in written, f"wrote {written}"

    async def paste():
        try:
            clip = svg.clipboard.paste()
        except Exception as error:  # noqa: BLE001
            return (False, f"{type(error).__name__}: {error}") if waits else _refused(error, "navigator.clipboard")
        data = clip["image/png"]
        return waits and data.startswith(PNG_SIGNATURE), f"{clip}, {_digest(data)}"

    for name, run in (("pdf export refused", pdf), ("no programs", programs), ("sync video save", save_sync),
                      ("async video save", save_async),
                      ("gif without ffmpeg", lambda: built_in(".gif", b"GIF89a")),
                      ("apng without ffmpeg", lambda: built_in(".apng", PNG_SIGNATURE)),
                      ("clipboard copy", copy), ("clipboard paste", paste)):
        await _check(name, run, found)
    return found


async def results() -> str:
    """The exact cases, the timings and (in the browser) the checks, as JSON text."""
    from svgwriter._internal._platform import in_browser

    return json.dumps({"exact": await exact(), "timings": await timings(),
                       "checks": await checks() if in_browser() else {}})
