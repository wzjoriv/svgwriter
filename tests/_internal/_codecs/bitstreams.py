"""
Real VP8, VP9 and H.264 frames made by ffmpeg, cut into the chunks a WebCodecs encoder hands out, so the
container writers are checked on genuine bitstreams; and ffmpeg's reading of a file, to check what they wrote.
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess

import numpy as np

from svgwriter._internal._codecs._chunks import MICROSECONDS, VideoChunk

IVF_HEADER = 32
IVF_FRAME_HEADER = 12
START_CODE = b"\x00\x00\x01"
AUD, SPS, PPS, IDR = 9, 7, 8, 5
TIMEOUT = 120
ENCODERS = {
    "vp8": ["-c:v", "libvpx", "-auto-alt-ref", "0", "-f", "ivf"],
    "vp9": ["-c:v", "libvpx-vp9", "-auto-alt-ref", "0", "-lag-in-frames", "0", "-f", "ivf"],
    "avc": ["-c:v", "libx264", "-profile:v", "baseline", "-bsf:v", "h264_metadata=aud=insert", "-f", "h264"],
    "avc-reordered": ["-c:v", "libx264", "-profile:v", "main", "-bf", "2", "-x264-params", "b-adapt=0", "-f", "matroska"],
}
ANNEX_B = ["-c", "copy", "-bsf:v", "h264_mp4toannexb,h264_metadata=aud=insert", "-f", "h264", "-"]


def ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    assert found is not None
    return found


def frames(count: int = 8, width: int = 32, height: int = 24) -> list[np.ndarray]:
    """A square moving over a gradient, opaque, as uint8 RGBA."""
    ys, xs = np.mgrid[0:height, 0:width]
    found = []
    for index in range(count):
        rgba = np.zeros((height, width, 4), np.uint8)
        rgba[..., 0] = xs * 255 // max(width - 1, 1)
        rgba[..., 1] = ys * 255 // max(height - 1, 1)
        rgba[..., 3] = 255
        left = (index * 3) % (width - 8)
        rgba[4:12, left:left + 8, :3] = (250, 250, 40)
        found.append(rgba)
    return found


def ffprobe() -> str:
    found = shutil.which("ffprobe")
    assert found is not None
    return found


def _run(command: list[str], data: bytes | None = None) -> bytes:
    done = subprocess.run(command, input=data, capture_output=True, timeout=TIMEOUT, check=False)
    if done.returncode:
        raise RuntimeError(done.stderr.decode("utf-8", "replace")[-2000:])
    return done.stdout


def encode(images: list[np.ndarray], codec: str, fps: float, keys: int = 3) -> bytes:
    rows, columns = images[0].shape[:2]
    command = [ffmpeg(), "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{columns}x{rows}",
               "-framerate", f"{fps:g}", "-i", "-", "-g", str(keys), "-pix_fmt", "yuv420p", *ENCODERS[codec], "-"]
    return _run(command, b"".join(image.tobytes() for image in images))


def _times(index: int, fps: float) -> tuple[int, int]:
    start = round(index * MICROSECONDS / fps)
    return start, round((index + 1) * MICROSECONDS / fps) - start


def vpx_chunks(data: bytes, fps: float) -> list[VideoChunk]:
    """The frames of an IVF file; a VP8 key frame has bit 0 clear, a VP9 one has frame type 0."""
    vp9 = data[8:12] == b"VP90"
    chunks, position = [], IVF_HEADER
    while position < len(data):
        size, pts = struct.unpack("<IQ", data[position:position + IVF_FRAME_HEADER])
        frame = data[position + IVF_FRAME_HEADER:position + IVF_FRAME_HEADER + size]
        key = not (frame[0] >> 2) & 1 if vp9 else not frame[0] & 1
        chunks.append(VideoChunk(frame, key, *_times(pts, fps)))
        position += IVF_FRAME_HEADER + size
    return chunks


def _units(data: bytes) -> list[bytes]:
    parts = data.split(START_CODE)
    trimmed = [part.rstrip(b"\x00") for part in parts[:-1]] + parts[-1:]
    return [part for part in trimmed if part]


def avc_chunks(data: bytes, fps: float, *, order: list[int] | None = None) -> tuple[list[VideoChunk], bytes]:
    """Access units of an Annex B stream as length-prefixed chunks, and the ``avcC`` record of its SPS and PPS.

    *order* gives each access unit's display position (for B frames); by default decoding order is display order.
    """
    units, sps, pps = [], b"", b""
    for unit in _units(data):
        kind = unit[0] & 0x1F
        if kind == AUD:
            units.append([])
        elif kind == SPS:
            sps = unit
        elif kind == PPS:
            pps = unit
        else:
            units[-1].append(unit)
    record = (bytes([1, sps[1], sps[2], sps[3], 0xFF, 0xE1]) + struct.pack(">H", len(sps)) + sps
              + bytes([1]) + struct.pack(">H", len(pps)) + pps)
    chunks = []
    for index, unit in enumerate(units):
        payload = b"".join(struct.pack(">I", len(part)) + part for part in unit)
        key = any(part[0] & 0x1F == IDR for part in unit)
        chunks.append(VideoChunk(payload, key, *_times(order[index] if order else index, fps)))
    return chunks, record


def reordered(images: list[np.ndarray], fps: float, folder: str) -> tuple[bytes, list[int]]:
    """An H.264 stream with B frames as Annex B, and each frame's display position in decoding order."""
    import os

    path = os.path.join(folder, "reordered.mkv")
    with open(path, "wb") as file:
        file.write(encode(images, "avc-reordered", fps, keys=len(images)))
    stream = _run([ffmpeg(), "-v", "error", "-i", path, *ANNEX_B])
    command = [ffprobe(), "-v", "error", "-show_entries", "packet=pts", "-of", "json", path]
    times = [int(packet["pts"]) for packet in json.loads(_run(command))["packets"]]
    ranked = sorted(times)
    return stream, [ranked.index(time) for time in times]


def probe(path: str) -> dict:
    """ffprobe's view of the first video stream and its frame times."""
    command = [ffprobe(), "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
               "stream=codec_name,width,height,nb_read_frames:frame=best_effort_timestamp_time", "-of", "json", path]
    return json.loads(_run(command))


def decode(path: str, width: int, height: int) -> np.ndarray:
    """Every frame ffmpeg decodes from *path*, as ``(count, height, width, 4)`` uint8."""
    data = _run([ffmpeg(), "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgba", "-"])
    return np.frombuffer(data, np.uint8).reshape(-1, height, width, 4)


def decode_stream(data: bytes, form: str, width: int, height: int) -> np.ndarray:
    """The frames ffmpeg decodes from a raw IVF or Annex B stream."""
    out = _run([ffmpeg(), "-v", "error", "-f", form, "-i", "-", "-f", "rawvideo", "-pix_fmt", "rgba", "-"], data)
    return np.frombuffer(out, np.uint8).reshape(-1, height, width, 4)


def apng_frames(data: bytes) -> list[bytes]:
    """Each frame of an animated PNG whose frames cover the whole image, as a PNG file of its own."""
    import zlib

    from svgwriter._internal._codecs._apng import png_chunks

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    chunks = png_chunks(data)
    header = next(body for kind, body in chunks if kind == b"IHDR")
    frames: list[list[bytes]] = []
    for kind, body in chunks:
        if kind == b"fcTL":
            frames.append([])
        elif kind == b"IDAT":
            frames[-1].append(body)
        elif kind == b"fdAT":
            frames[-1].append(body[4:])
    return [data[:8] + chunk(b"IHDR", header) + b"".join(chunk(b"IDAT", part) for part in parts) + chunk(b"IEND", b"")
            for parts in frames]
