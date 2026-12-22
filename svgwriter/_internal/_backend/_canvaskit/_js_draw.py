"""
Drawing, encoding and decoding over CanvasKit itself; paths, paints and images made in CanvasKit are kept while
their Python side is unchanged and deleted after.
"""

from __future__ import annotations

import importlib
import weakref
from collections import OrderedDict
from typing import TYPE_CHECKING, Any, Final

import numpy as np

from ._adapter import FilterSpec, PaintSpec, ShaderSpec
from ._support import FFI_MODULE, JS_MODULE, unsupported

if TYPE_CHECKING:
    from ._path import Path
    from ._pixels import Image

__all__ = ["JsDrawing"]

PAINT_CACHE: Final = 64
"""How many CanvasKit paints are kept for reuse, least recently used dropped first."""
CHANNELS: Final = 4
STYLES: Final = ("Fill", "Stroke")
CAPS: Final = ("Butt", "Round", "Square")
JOINS: Final = ("Miter", "Round", "Bevel")
TILES: Final = ("Clamp", "Repeat", "Mirror", "Decal")
FORMATS: Final = {"png": "PNG", "jpeg": "JPEG", "webp": "WEBP"}


def _blend_names() -> tuple[str, ...]:
    from ._paint import BlendMode

    return tuple(mode.name[1:] for mode in BlendMode)


class JsDrawing:
    """The drawing half of :class:`~._js.JsAdapter`."""

    _ck: Any
    _to_js: Any
    _fills: list[Any]

    def _start_drawing(self) -> None:
        ck = self._ck
        js = importlib.import_module(JS_MODULE)
        self._float32 = js.Float32Array
        self._entries = js.Object.fromEntries
        self._styles = [getattr(ck.PaintStyle, name) for name in STYLES]
        self._stroke_caps = [getattr(ck.StrokeCap, name) for name in CAPS]
        self._stroke_joins = [getattr(ck.StrokeJoin, name) for name in JOINS]
        self._tiles = [getattr(ck.TileMode, name) for name in TILES]
        self._blends = [getattr(ck.BlendMode, name) for name in _blend_names()]
        self._clips = (ck.ClipOp.Difference, ck.ClipOp.Intersect)
        self._filters = (ck.FilterMode.Linear, ck.FilterMode.Nearest)
        self._no_mipmaps = getattr(ck.MipmapMode, "None")
        self._formats = {name: getattr(ck.ImageFormat, value) for name, value in FORMATS.items()}
        self._paths: dict[int, tuple[int, Any]] = {}
        self._images: dict[int, Any] = {}
        self._paints: OrderedDict[PaintSpec, Any] = OrderedDict()

    def _info(self, width: int, height: int, premultiplied: bool, space: Any = None) -> Any:
        ck = self._ck
        alpha = ck.AlphaType.Premul if premultiplied else ck.AlphaType.Unpremul
        return self._to_js({"width": width, "height": height, "colorType": ck.ColorType.RGBA_8888,
                            "alphaType": alpha, "colorSpace": ck.ColorSpace.SRGB if space is None else space},
                           dict_converter=self._entries)

    def _drop(self, store: dict[int, Any], key: int) -> None:
        found = store.pop(key, None)
        if found is not None:
            (found[1] if isinstance(found, tuple) else found).delete()

    def _js_path(self, path: Path) -> Any:
        """The CanvasKit path for *path*, remade only when it changed since."""
        key = id(path)
        cached = self._paths.get(key)
        if cached is not None and cached[0] == path._changes:
            return cached[1]
        commands, fill = path._shape()
        made = self._ck.Path.MakeFromCmds(self._to_js(commands))
        made.setFillType(self._fills[fill])
        if cached is None:
            weakref.finalize(path, self._drop, self._paths, key)
        else:
            cached[1].delete()
        self._paths[key] = (path._changes, made)
        return made

    def _js_image(self, image: Image) -> Any:
        """The CanvasKit image for *image*, made once."""
        key = id(image)
        made = self._images.get(key)
        if made is None:
            pixels = np.ascontiguousarray(image.premultiplied())
            rows, columns = pixels.shape[:2]
            made = self._ck.MakeImage(self._info(columns, rows, True), self._to_js(pixels.tobytes()),
                                      columns * CHANNELS)
            self._images[key] = made
            weakref.finalize(image, self._drop, self._images, key)
        return made

    def _colors(self, colors: tuple[tuple[float, float, float, float], ...]) -> Any:
        return self._float32.new(self._to_js([value for color in colors for value in color]))

    def _matrix(self, values: tuple[float, ...] | None) -> Any:
        return None if values is None else self._to_js(list(values))

    def _shader(self, spec: ShaderSpec) -> Any:
        shaders = self._ck.Shader
        kind = spec[0]
        if kind == "noise":
            _, noise, *settings = spec
            return (shaders.MakeTurbulence if noise == "turbulence" else shaders.MakeFractalNoise)(*settings)
        if kind == "image":
            _, image, tile_x, tile_y, nearest, matrix = spec
            return self._js_image(image).makeShaderOptions(self._tiles[tile_x], self._tiles[tile_y],
                                                           self._filters[nearest], self._no_mipmaps,
                                                           self._matrix(matrix))
        _, geometry, colors, positions, tile, matrix = spec
        rest = (self._colors(colors), None if positions is None else self._to_js(list(positions)), self._tiles[tile],
                self._matrix(matrix), 0)
        if kind == "linear":
            x0, y0, x1, y1 = geometry
            return shaders.MakeLinearGradient(self._to_js([x0, y0]), self._to_js([x1, y1]), *rest)
        if kind == "radial":
            x, y, radius = geometry
            return shaders.MakeRadialGradient(self._to_js([x, y]), radius, *rest)
        x0, y0, r0, x1, y1, r1 = geometry
        return shaders.MakeTwoPointConicalGradient(self._to_js([x0, y0]), r0, self._to_js([x1, y1]), r1, *rest)

    def _color_filter(self, spec: FilterSpec) -> Any:
        filters = self._ck.ColorFilter
        kind = spec[0]
        if kind == "matrix":
            return filters.MakeMatrix(self._float32.new(self._to_js(list(spec[1]))))
        if kind == "srgb_to_linear":
            return filters.MakeSRGBToLinearGamma()
        if kind == "linear_to_srgb":
            return filters.MakeLinearToSRGBGamma()
        if kind == "luma":
            return filters.MakeLuma()
        if kind == "blend":
            return filters.MakeBlend(self._ck.Color4f(*spec[1]), self._blends[spec[2]])
        if kind != "compose":
            raise unsupported(f"drawing with a {kind} color filter")
        outer, inner = self._color_filter(spec[1]), self._color_filter(spec[2])
        try:
            return filters.MakeCompose(outer, inner)
        finally:
            outer.delete()
            inner.delete()

    def _paint(self, spec: PaintSpec | None) -> Any:
        """The CanvasKit paint for *spec*, kept among the recently used."""
        if spec is None:
            return None
        made = self._paints.get(spec)
        if made is not None:
            self._paints.move_to_end(spec)
            return made
        if spec.style >= len(STYLES):
            raise unsupported("drawing with a stroke-and-fill Paint")
        made = self._ck.Paint.new()
        made.setColorComponents(*spec.color)
        made.setAntiAlias(spec.antialias)
        made.setStyle(self._styles[spec.style])
        made.setStrokeWidth(spec.width)
        made.setStrokeCap(self._stroke_caps[spec.cap])
        made.setStrokeJoin(self._stroke_joins[spec.join])
        made.setStrokeMiter(spec.miter)
        made.setBlendMode(self._blends[spec.blend])
        for part, maker, setter in ((spec.shader, self._shader, made.setShader),
                                    (spec.color_filter, self._color_filter, made.setColorFilter)):
            if part is not None:
                piece = maker(part)
                setter(piece)
                piece.delete()
        self._paints[spec] = made
        if len(self._paints) > PAINT_CACHE:
            self._paints.popitem(last=False)[1].delete()
        return made

    def make_surface(self, width: int, height: int) -> Any:
        surface = self._ck.MakeSurface(width, height)
        if surface is None or surface is importlib.import_module(FFI_MODULE).jsnull:
            raise MemoryError(f"CanvasKit could not make a {width} by {height} surface")
        return surface

    def surface_canvas(self, surface: Any) -> Any:
        return surface.getCanvas()

    def snapshot(self, surface: Any, width: int, height: int) -> np.ndarray:
        image = surface.makeImageSnapshot()
        try:
            pixels = image.readPixels(0, 0, self._info(width, height, True))
        finally:
            image.delete()
        return np.frombuffer(pixels.to_bytes(), np.uint8).reshape(height, width, CHANNELS)

    def record(self, bounds: tuple[float, float, float, float]) -> tuple[Any, Any]:
        recorder = self._ck.PictureRecorder.new()
        return recorder, recorder.beginRecording(self._ck.LTRBRect(*bounds))

    def finish(self, recorder: Any) -> Any:
        try:
            return recorder.finishRecordingAsPicture()
        finally:
            recorder.delete()

    def release(self, handle: Any) -> None:
        handle.delete()

    def save(self, canvas: Any) -> None:
        canvas.save()

    def save_layer(self, canvas: Any, paint: PaintSpec | None, bounds: tuple[float, float, float, float] | None,
                   ) -> None:
        canvas.saveLayer(self._paint(paint), None if bounds is None else self._ck.LTRBRect(*bounds))

    def restore(self, canvas: Any) -> None:
        canvas.restore()

    def concat(self, canvas: Any, matrix: tuple[float, ...]) -> None:
        canvas.concat(self._to_js(list(matrix)))

    def clip_path(self, canvas: Any, path: Path, intersect: bool, antialias: bool) -> None:
        canvas.clipPath(self._js_path(path), self._clips[intersect], antialias)

    def clip_rect(self, canvas: Any, rect: tuple[float, float, float, float], intersect: bool,
                  antialias: bool) -> None:
        canvas.clipRect(self._ck.LTRBRect(*rect), self._clips[intersect], antialias)

    def clear(self, canvas: Any, color: tuple[float, float, float, float]) -> None:
        canvas.clear(self._ck.Color4f(*color))

    def draw_paint(self, canvas: Any, paint: PaintSpec) -> None:
        canvas.drawPaint(self._paint(paint))

    def draw_path(self, canvas: Any, path: Path, paint: PaintSpec) -> None:
        canvas.drawPath(self._js_path(path), self._paint(paint))

    def draw_rect(self, canvas: Any, rect: tuple[float, float, float, float], paint: PaintSpec) -> None:
        canvas.drawRect(self._ck.LTRBRect(*rect), self._paint(paint))

    def draw_image(self, canvas: Any, image: Image, x: float, y: float, nearest: bool,
                   paint: PaintSpec | None) -> None:
        canvas.drawImageOptions(self._js_image(image), x, y, self._filters[nearest], self._no_mipmaps,
                                self._paint(paint))

    def draw_picture(self, canvas: Any, picture: Any) -> None:
        canvas.drawPicture(picture)

    def encode(self, pixels: np.ndarray, premultiplied: bool, format: str, quality: int) -> bytes | None:
        data = np.ascontiguousarray(pixels, np.uint8)
        rows, columns = data.shape[:2]
        image = self._ck.MakeImage(self._info(columns, rows, premultiplied), self._to_js(data.tobytes()),
                                   columns * CHANNELS)
        if image is None or image is importlib.import_module(FFI_MODULE).jsnull:
            return None
        try:
            encoded = image.encodeToBytes(self._formats[format], quality)
        finally:
            image.delete()
        return None if encoded is None or encoded is importlib.import_module(FFI_MODULE).jsnull else (
            encoded.to_bytes())

    def decode(self, data: bytes, srgb: bool) -> np.ndarray | None:
        absent = importlib.import_module(FFI_MODULE).jsnull
        image = self._ck.MakeImageFromEncoded(self._to_js(data))
        if image is None or image is absent:
            return None
        space = None if srgb else image.getColorSpace()
        try:
            columns, rows = int(image.width()), int(image.height())
            pixels = image.readPixels(0, 0, self._info(columns, rows, False, space))
        finally:
            image.delete()
            if space is not None:
                space.delete()
        if pixels is None or pixels is absent:
            return None
        return np.frombuffer(pixels.to_bytes(), np.uint8).reshape(rows, columns, CHANNELS)
