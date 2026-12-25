"""
Stand-ins for the browser's WebCodecs on CPython: a Python one for the adapter vecscript encodes through, one that
encodes for real with ffmpeg, and fake JavaScript objects for the adapter over the page itself.
"""

from __future__ import annotations

import asyncio
import hashlib
import types
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from vecscript._internal._codecs._chunks import VideoChunk

DESCRIPTION = b"\x01avcC"


@dataclass
class Encoded:
    config: dict[str, Any]
    frames: list[tuple[tuple[int, ...], int, int, bool]] = field(default_factory=list)
    chunks: list[VideoChunk] = field(default_factory=list)
    queue: list[int] = field(default_factory=list)
    closed: bool = False


class FakeEncoder:
    """Each frame becomes a chunk of its pixels' digest; frames with alpha carry an alpha digest when kept."""

    def __init__(self, record: Encoded, description: bytes | None) -> None:
        self.record = record
        self.description = description

    def encode(self, rgba: np.ndarray, timestamp: int, duration: int, key: bool) -> None:
        self.record.frames.append((rgba.shape, timestamp, duration, key))
        keep = self.record.config["alpha"] == "keep"
        alpha = hashlib.sha256(rgba[..., 3].tobytes()).digest() if keep else None
        self.record.chunks.append(VideoChunk(hashlib.sha256(rgba.tobytes()).digest(), key or not self.record.chunks,
                                             timestamp, duration, alpha))

    def queued(self) -> int:
        return self.record.queue.pop(0) if self.record.queue else 0

    async def flush(self) -> tuple[list[VideoChunk], bytes | None]:
        await asyncio.sleep(0)
        return list(self.record.chunks), self.description if self.record.config["codec"].startswith("avc") else None

    def close(self) -> None:
        self.record.closed = True


class FakeCodecs:
    """A WebCodecs adapter supporting codec strings that start with one of *supported*."""

    def __init__(self, *supported: str, alpha: bool = True, description: bytes | None = DESCRIPTION,
                 queue: tuple[int, ...] = ()) -> None:
        self.supported = supported or ("avc1", "vp09", "vp8")
        self.alpha = alpha
        self.description = description
        self.queue = list(queue)
        self.asked: list[dict[str, Any]] = []
        self.encoders: list[Encoded] = []

    async def supports(self, config: Mapping[str, Any]) -> bool:
        self.asked.append(dict(config))
        return config["codec"].startswith(self.supported) and (self.alpha or config["alpha"] == "discard")

    def encoder(self, config: Mapping[str, Any]) -> FakeEncoder:
        self.encoders.append(Encoded(dict(config), queue=list(self.queue)))
        return FakeEncoder(self.encoders[-1], self.description)


class FfmpegCodecs:
    """A WebCodecs adapter that encodes for real with ffmpeg once flushed (VP8, VP9 and H.264)."""

    def __init__(self) -> None:
        self.configs: list[dict[str, Any]] = []

    async def supports(self, config: Mapping[str, Any]) -> bool:
        return config["alpha"] == "discard" and config["codec"].startswith(("avc1.42E0", "vp09", "vp8"))

    def encoder(self, config: Mapping[str, Any]) -> Any:
        from tests._internal._codecs import bitstreams

        self.configs.append(dict(config))
        images: list[np.ndarray] = []
        codec = "avc" if config["codec"].startswith("avc") else "vp9" if config["codec"].startswith("vp09") else "vp8"
        fps = config["framerate"]

        async def flush() -> tuple[list[VideoChunk], bytes | None]:
            stream = bitstreams.encode(images, codec, fps, keys=max(round(fps * 2), 1))
            if codec == "avc":
                return bitstreams.avc_chunks(stream, fps)
            return bitstreams.vpx_chunks(stream, fps), None

        return types.SimpleNamespace(encode=lambda rgba, *_: images.append(rgba.copy()), queued=lambda: 0,
                                     flush=flush, close=lambda: None)


class FakeBytes:
    """A ``Uint8Array`` over Python bytes."""

    def __init__(self, data: bytearray) -> None:
        self.data = data
        self.buffer = self
        self.byteOffset = 0
        self.byteLength = len(data)

    @classmethod
    def new(cls, source: Any, offset: int = 0, length: int | None = None) -> FakeBytes:
        if isinstance(source, int):
            return cls(bytearray(source))
        data = source.data if isinstance(source, FakeBytes) else bytearray(source)
        return cls(data[offset:None if length is None else offset + length])

    def assign(self, values: Any) -> None:
        self.data[:] = bytes(memoryview(values))

    def to_bytes(self) -> bytes:
        return bytes(self.data)


class FakeVideoEncoder:
    """``VideoEncoder``: encoded chunks reach the output callback when flushed, as the page delivers them later."""

    made: list[FakeVideoEncoder] = []
    support: tuple[str, ...] = ("vp09", "avc1")
    fail: str | None = None

    def __init__(self, init: dict[str, Any]) -> None:
        self.output, self.error = init["output"], init["error"]
        self.frames: list[tuple[bytes, dict[str, Any], dict[str, Any]]] = []
        self.state = "unconfigured"
        self.encodeQueueSize = 0
        FakeVideoEncoder.made.append(self)

    @classmethod
    def new(cls, init: dict[str, Any]) -> FakeVideoEncoder:
        return cls(init)

    @classmethod
    async def isConfigSupported(cls, config: dict[str, Any]) -> Any:  # noqa: N802 - the JavaScript name
        return types.SimpleNamespace(supported=config["codec"].startswith(cls.support))

    def configure(self, config: dict[str, Any]) -> None:
        self.config, self.state = config, "configured"

    def encode(self, frame: Any, options: dict[str, Any]) -> None:
        assert not frame.closed
        self.frames.append((frame.data.to_bytes(), frame.init, options))

    async def flush(self) -> None:
        await asyncio.sleep(0)
        if self.fail:
            self.error.call(types.SimpleNamespace(message=self.fail))
            raise RuntimeError("EncodingError")
        for index, (data, init, options) in enumerate(self.frames):
            payload = hashlib.sha256(data).digest()
            chunk = types.SimpleNamespace(byteLength=len(payload), type="key" if options["keyFrame"] else "delta",
                                          timestamp=init["timestamp"], duration=init["duration"],
                                          copyTo=lambda target, payload=payload: target.data.__setitem__(slice(None), payload))
            description = FakeBytes.new(b"\x01avcC")
            metadata = (types.SimpleNamespace(decoderConfig=types.SimpleNamespace(description=description))
                        if index == 0 else None)
            self.output.call(chunk, metadata)

    def close(self) -> None:
        self.state = "closed"


class FakeVideoFrame:
    def __init__(self, data: FakeBytes, init: dict[str, Any]) -> None:
        self.data, self.init, self.closed = data, init, False

    @classmethod
    def new(cls, data: FakeBytes, init: dict[str, Any]) -> FakeVideoFrame:
        return cls(data, init)

    def close(self) -> None:
        self.closed = True


def page(scope: types.SimpleNamespace) -> types.SimpleNamespace:
    """Give the fake page *scope* WebCodecs."""
    FakeVideoEncoder.made = []
    FakeVideoEncoder.fail = None
    scope.VideoEncoder = FakeVideoEncoder
    scope.VideoFrame = FakeVideoFrame
    scope.Uint8Array = FakeBytes
    scope.ArrayBuffer = types.SimpleNamespace(isView=lambda value: isinstance(value, FakeBytes))
    return scope
