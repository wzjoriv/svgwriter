"""
The page's WebCodecs ``VideoEncoder`` and ``VideoDecoder`` behind the
:class:`~vecscript.motion.video._webcodecs.WebCodecs` and
:class:`~vecscript.motion.video._webcodecs_read.WebDecoders` adapters, reached through ``pyodide.ffi``.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from ..._internal._codecs._chunks import VideoChunk
from ..._internal._platform import defined

if TYPE_CHECKING:
    import numpy as np

__all__ = ["JsWebCodecs", "JsWebDecoders"]

FFI_MODULE: Final = "pyodide.ffi"
KEY_CHUNK: Final = "key"
DELTA_CHUNK: Final = "delta"
CLOSED: Final = "closed"
DESCRIPTION: Final = "description"
CANVAS_CONTEXT: Final = "2d"


class _Page:
    """The page's global scope *scope*, and plain Python data turned into JavaScript values and back."""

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

    def _array(self, data: bytes) -> Any:
        """A JavaScript ``Uint8Array`` holding a copy of *data*."""
        array = self._js.Uint8Array.new(len(data))
        array.assign(data)
        return array


class JsWebCodecs(_Page):
    """``VideoEncoder.isConfigSupported`` and new encoders over the page's global scope *scope*."""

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


class JsWebDecoders(_Page):
    """``VideoDecoder.isConfigSupported`` and new decoders over the page's global scope *scope*."""

    def _config(self, config: Mapping[str, Any]) -> Any:
        plain = dict(config)
        if isinstance(plain.get(DESCRIPTION), bytes):
            plain[DESCRIPTION] = self._array(plain[DESCRIPTION])
        return self._object(plain)

    async def supports(self, config: Mapping[str, Any]) -> bool:
        support = await self._js.VideoDecoder.isConfigSupported(self._config(config))
        return bool(support.supported)

    def decoder(self, config: Mapping[str, Any]) -> _JsDecoder:
        return _JsDecoder(self, config)


class _JsDecoder:
    """One ``VideoDecoder``; its output callback draws each picture on a canvas to read its RGBA pixels."""

    def __init__(self, decoders: JsWebDecoders, config: Mapping[str, Any]) -> None:
        self._decoders = decoders
        self._pictures: list[tuple[int, np.ndarray]] = []
        self._errors: list[str] = []
        self._canvas: Any = None
        ffi = decoders._ffi
        self._callbacks = [ffi.create_proxy(self._output), ffi.create_proxy(self._error)]
        self._decoder = decoders._js.VideoDecoder.new(decoders._object({"output": self._callbacks[0],
                                                                        "error": self._callbacks[1]}))
        self._decoder.configure(decoders._config(config))

    def _output(self, frame: Any) -> None:
        import numpy as np

        try:
            columns, rows = int(frame.displayWidth), int(frame.displayHeight)
            if self._canvas is None or (self._canvas.width, self._canvas.height) != (columns, rows):
                self._canvas = self._decoders._js.OffscreenCanvas.new(columns, rows)
            context = self._canvas.getContext(CANVAS_CONTEXT)
            context.drawImage(frame, 0, 0)
            pixels = context.getImageData(0, 0, columns, rows).data
            rgba = np.frombuffer(bytes(pixels.to_bytes()), np.uint8).reshape(rows, columns, 4)
            self._pictures.append((int(frame.timestamp), rgba))
        finally:
            frame.close()

    def _error(self, error: Any) -> None:
        self._errors.append(str(getattr(error, "message", error)))

    def decode(self, chunk: VideoChunk) -> None:
        js = self._decoders._js
        self._decoder.decode(js.EncodedVideoChunk.new(self._decoders._object({
            "type": KEY_CHUNK if chunk.key else DELTA_CHUNK, "timestamp": chunk.timestamp,
            "duration": chunk.duration, "data": self._decoders._array(chunk.data)})))

    async def flush(self) -> list[tuple[int, np.ndarray]]:
        try:
            await self._decoder.flush()
        except Exception as error:
            raise RuntimeError(f"the browser's video decoder failed: {'; '.join(self._errors) or error}") from error
        if self._errors:
            raise RuntimeError(f"the browser's video decoder failed: {'; '.join(self._errors)}")
        pictures, self._pictures = self._pictures, []
        return pictures

    def close(self) -> None:
        if self._decoder.state != CLOSED:
            self._decoder.close()
        for callback in self._callbacks:
            callback.destroy()
