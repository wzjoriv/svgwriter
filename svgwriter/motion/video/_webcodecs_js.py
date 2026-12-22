"""
The page's WebCodecs ``VideoEncoder`` behind the :class:`~svgwriter.motion.video._webcodecs.WebCodecs` adapter,
reached through ``pyodide.ffi``.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from ..._internal._codecs._chunks import VideoChunk
from ..._internal._platform import defined

if TYPE_CHECKING:
    import numpy as np

__all__ = ["JsWebCodecs"]

FFI_MODULE: Final = "pyodide.ffi"
KEY_CHUNK: Final = "key"
CLOSED: Final = "closed"


class JsWebCodecs:
    """``VideoEncoder.isConfigSupported`` and new encoders over the page's global scope *scope*."""

    def __init__(self, scope: Any) -> None:
        self._js = scope
        self._ffi = importlib.import_module(FFI_MODULE)

    def _object(self, value: Mapping[str, Any]) -> Any:
        return self._ffi.to_js(dict(value), dict_converter=self._js.Object.fromEntries)

    def _bytes(self, source: Any) -> bytes:
        """The bytes of a JavaScript ``BufferSource`` (an ``ArrayBuffer`` or a view)."""
        view = (self._js.Uint8Array.new(source.buffer, source.byteOffset, source.byteLength)
                if self._js.ArrayBuffer.isView(source) else self._js.Uint8Array.new(source))
        return bytes(view.to_bytes())

    async def supports(self, config: Mapping[str, Any]) -> bool:
        support = await self._js.VideoEncoder.isConfigSupported(self._object(config))
        return bool(support.supported)

    def encoder(self, config: Mapping[str, Any]) -> _JsEncoder:
        return _JsEncoder(self, config)


class _JsEncoder:
    """One ``VideoEncoder``; its output callback collects the encoded frames."""

    def __init__(self, codecs: JsWebCodecs, config: Mapping[str, Any]) -> None:
        self._codecs = codecs
        self._chunks: list[VideoChunk] = []
        self._description: bytes | None = None
        self._errors: list[str] = []
        ffi = codecs._ffi
        self._callbacks = [ffi.create_proxy(self._output), ffi.create_proxy(self._error)]
        self._encoder = codecs._js.VideoEncoder.new(codecs._object({"output": self._callbacks[0],
                                                                    "error": self._callbacks[1]}))
        self._encoder.configure(codecs._object(config))

    def _output(self, chunk: Any, metadata: Any = None) -> None:
        js = self._codecs._js
        data = js.Uint8Array.new(chunk.byteLength)
        chunk.copyTo(data)
        alpha = None
        if defined(metadata):
            decoder = getattr(metadata, "decoderConfig", None)
            if decoder is not None and defined(decoder) and defined(getattr(decoder, "description", None)):
                self._description = self._codecs._bytes(decoder.description)
            side = getattr(metadata, "alphaSideData", None)
            if defined(side):
                alpha = self._codecs._bytes(side)
        duration = chunk.duration
        self._chunks.append(VideoChunk(bytes(data.to_bytes()), chunk.type == KEY_CHUNK, int(chunk.timestamp),
                                       int(duration) if defined(duration) else 0, alpha))

    def _error(self, error: Any) -> None:
        self._errors.append(str(getattr(error, "message", error)))

    def encode(self, rgba: np.ndarray, timestamp: int, duration: int, key: bool) -> None:
        import numpy as np

        js = self._codecs._js
        rows, columns = rgba.shape[:2]
        pixels = np.ascontiguousarray(rgba).reshape(-1)
        buffer = js.Uint8Array.new(pixels.size)
        buffer.assign(pixels)
        frame = js.VideoFrame.new(buffer, self._codecs._object({
            "format": "RGBA", "codedWidth": columns, "codedHeight": rows, "timestamp": timestamp,
            "duration": duration}))
        try:
            self._encoder.encode(frame, self._codecs._object({"keyFrame": key}))
        finally:
            frame.close()

    def queued(self) -> int:
        return int(self._encoder.encodeQueueSize)

    async def flush(self) -> tuple[list[VideoChunk], bytes | None]:
        try:
            await self._encoder.flush()
        except Exception as error:
            raise RuntimeError(f"the browser's video encoder failed: {'; '.join(self._errors) or error}") from error
        if self._errors:
            raise RuntimeError(f"the browser's video encoder failed: {'; '.join(self._errors)}")
        return self._chunks, self._description

    def close(self) -> None:
        if self._encoder.state != CLOSED:
            self._encoder.close()
        for callback in self._callbacks:
            callback.destroy()
