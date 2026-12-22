"""
A CanvasKit adapter that computes with skia-python, so the CanvasKit backend runs on desktop CPython.

Every call converts the command lists to a ``skia.Path`` and back, as the real adapter does with CanvasKit, so
what the backend's Python side gets differs from skia only where that side differs. Drawing replays each call on
a skia canvas, with paints and images rebuilt from what the backend hands over.
"""

from __future__ import annotations

import numpy as np
import skia

from svgwriter._internal._backend._canvaskit._adapter import (
    CLOSE,
    CONIC,
    CUBIC,
    LINE,
    MOVE,
    QUAD,
    VERB_SIZES,
    Adapter,
    Contour,
)

FILLS = (skia.PathFillType.kWinding, skia.PathFillType.kEvenOdd)
OPS = (skia.PathOp.kDifference_PathOp, skia.PathOp.kIntersect_PathOp, skia.PathOp.kUnion_PathOp,
       skia.PathOp.kXOR_PathOp, skia.PathOp.kReverseDifference_PathOp)
CAPS = (skia.Paint.kButt_Cap, skia.Paint.kRound_Cap, skia.Paint.kSquare_Cap)
JOINS = (skia.Paint.kMiter_Join, skia.Paint.kRound_Join, skia.Paint.kBevel_Join)
STYLES = (skia.Paint.kFill_Style, skia.Paint.kStroke_Style, skia.Paint.kStrokeAndFill_Style)
FORMATS = {"png": skia.kPNG, "jpeg": skia.kJPEG, "webp": skia.kWEBP}
ADD = {MOVE: "moveTo", LINE: "lineTo", QUAD: "quadTo", CONIC: "conicTo", CUBIC: "cubicTo", CLOSE: "close"}


def to_path(shape):
    commands, fill = shape
    path, index = skia.Path(), 0
    while index < len(commands):
        verb = int(commands[index])
        size = VERB_SIZES[verb]
        getattr(path, ADD[verb])(*commands[index + 1:index + 1 + size])
        index += 1 + size
    path.setFillType(FILLS[fill])
    return path


def to_commands(path):
    commands, iterator = [], skia.Path.RawIter(path)
    while True:
        verb, points = iterator.next()
        if verb == skia.Path.kDone_Verb:
            return commands
        values = [value for point in points[0 if verb == skia.Path.kMove_Verb else 1:] for value in point]
        if verb == skia.Path.kClose_Verb:
            values = []
        commands += [int(verb), *values]
        if verb == skia.Path.kConic_Verb:
            commands.append(iterator.conicWeight())


def to_shape(path):
    return None if path is None else (to_commands(path), FILLS.index(path.getFillType()))


class SkiaContour(Contour):
    def __init__(self, path, force_closed, precision, index):
        self._measure = skia.PathMeasure(path, force_closed, precision)
        for _ in range(index):
            self._measure.nextContour()

    def length(self):
        return self._measure.getLength()

    def is_closed(self):
        return self._measure.isClosed()

    def pos_tan(self, distance):
        point, tangent = self._measure.getPosTan(distance)
        return point.x(), point.y(), tangent.x(), tangent.y()

    def segment(self, start, stop):
        piece = skia.Path()
        self._measure.getSegment(start, stop, piece, True)
        return to_commands(piece)


def _blend(mode):
    from svgwriter._internal._backend._canvaskit._paint import BlendMode

    return getattr(skia.BlendMode, BlendMode(mode).name)


def _tile(mode):
    from svgwriter._internal._backend._canvaskit._paint import TileMode

    return getattr(skia.TileMode, TileMode(mode).name)


def _matrix(values):
    return None if values is None else skia.Matrix.MakeAll(*values)


def _color(rgba):
    return skia.Color4f(*rgba).toColor()


def to_image(image):
    return skia.Image.fromarray(np.ascontiguousarray(image.premultiplied()), colorType=skia.kRGBA_8888_ColorType,
                                alphaType=skia.kPremul_AlphaType)


def to_shader(spec):
    kind = spec[0]
    if kind == "noise":
        _, noise, fx, fy, octaves, seed, width, height = spec
        make = skia.PerlinNoiseShader.MakeTurbulence if noise == "turbulence" else skia.PerlinNoiseShader.MakeFractalNoise
        return make(fx, fy, octaves, seed, skia.ISize(width, height) if width and height else None)
    if kind == "image":
        _, image, tile_x, tile_y, nearest, matrix = spec
        sampling = skia.SamplingOptions(skia.FilterMode.kNearest if nearest else skia.FilterMode.kLinear)
        return to_image(image).makeShader(_tile(tile_x), _tile(tile_y), sampling, _matrix(matrix))
    _, geometry, colors, positions, tile, matrix = spec
    colors = [_color(color) for color in colors]
    rest = (None if positions is None else list(positions), _tile(tile), 0, _matrix(matrix))
    if kind == "linear":
        x0, y0, x1, y1 = geometry
        return skia.GradientShader.MakeLinear([skia.Point(x0, y0), skia.Point(x1, y1)], colors, *rest)
    if kind == "radial":
        x, y, radius = geometry
        return skia.GradientShader.MakeRadial(skia.Point(x, y), radius, colors, *rest)
    x0, y0, r0, x1, y1, r1 = geometry
    return skia.GradientShader.MakeTwoPointConical(skia.Point(x0, y0), r0, skia.Point(x1, y1), r1, colors, *rest)


def to_filter(spec):
    kind = spec[0]
    if kind == "matrix":
        return skia.ColorFilters.Matrix(list(spec[1]))
    if kind == "srgb_to_linear":
        return skia.ColorFilters.SRGBToLinearGamma()
    if kind == "linear_to_srgb":
        return skia.ColorFilters.LinearToSRGBGamma()
    if kind == "luma":
        return skia.LumaColorFilter.Make()
    if kind == "blend":
        return skia.ColorFilters.Blend(_color(spec[1]), _blend(spec[2]))
    return skia.ColorFilters.Compose(to_filter(spec[1]), to_filter(spec[2]))


def to_paint(spec):
    if spec is None:
        return None
    paint = skia.Paint()
    paint.setColor4f(skia.Color4f(*spec.color))
    paint.setAntiAlias(spec.antialias)
    paint.setStyle(STYLES[spec.style])
    paint.setStrokeWidth(spec.width)
    paint.setStrokeCap(CAPS[spec.cap])
    paint.setStrokeJoin(JOINS[spec.join])
    paint.setStrokeMiter(spec.miter)
    paint.setBlendMode(_blend(spec.blend))
    if spec.shader is not None:
        paint.setShader(to_shader(spec.shader))
    if spec.color_filter is not None:
        paint.setColorFilter(to_filter(spec.color_filter))
    return paint


class SkiaAdapter(Adapter):
    """Stands in for CanvasKit; counts its calls so tests can see what crossed over."""

    def __init__(self):
        self.calls = []

    def arc(self, start, rx, ry, rotation, large, sweep, end):
        self.calls.append("arc")
        path = skia.Path()
        path.moveTo(*start)
        path.arcTo(rx, ry, rotation, skia.Path.ArcSize.kLarge_ArcSize if large else skia.Path.ArcSize.kSmall_ArcSize,
                   skia.PathDirection.kCW if sweep else skia.PathDirection.kCCW, *end)
        return to_commands(path)[3:]

    def combine(self, first, second, operation):
        self.calls.append("combine")
        return to_shape(skia.Op(to_path(first), to_path(second), OPS[operation]))

    def simplify(self, shape):
        self.calls.append("simplify")
        return to_shape(skia.Simplify(to_path(shape)))

    def as_winding(self, shape):
        self.calls.append("as_winding")
        return to_shape(skia.AsWinding(to_path(shape)))

    def tight_bounds(self, shape):
        self.calls.append("tight_bounds")
        return tuple(to_path(shape).computeTightBounds())

    def contains(self, shape, x, y):
        self.calls.append("contains")
        return to_path(shape).contains(x, y)

    def stroke(self, shape, width, cap, join, miter, precision):
        self.calls.append("stroke")
        paint = skia.Paint(Style=skia.Paint.kStroke_Style, StrokeWidth=width, StrokeCap=CAPS[cap],
                           StrokeJoin=JOINS[join], StrokeMiter=miter)
        result = skia.Path()
        return to_commands(result) if paint.getFillPath(to_path(shape), result, None, precision) else None

    def contours(self, shape, force_closed, precision):
        self.calls.append("contours")
        path = to_path(shape)
        measure, count = skia.PathMeasure(path, force_closed, precision), 0
        if measure.getLength() > 0:
            count = 1
            while measure.nextContour():
                count += 1
        return [SkiaContour(path, force_closed, precision, index) for index in range(count)]

    def make_surface(self, width, height):
        self.calls.append("make_surface")
        return skia.Surface(width, height)

    def surface_canvas(self, surface):
        return surface.getCanvas()

    def snapshot(self, surface, width, height):
        self.calls.append("snapshot")
        return surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType,
                                                   alphaType=skia.kPremul_AlphaType)

    def record(self, bounds):
        recorder = skia.PictureRecorder()
        return recorder, recorder.beginRecording(skia.Rect(*bounds))

    def finish(self, recorder):
        return recorder.finishRecordingAsPicture()

    def release(self, handle):
        pass

    def save(self, canvas):
        canvas.save()

    def save_layer(self, canvas, paint, bounds):
        canvas.saveLayer(None if bounds is None else skia.Rect(*bounds), to_paint(paint))

    def restore(self, canvas):
        canvas.restore()

    def concat(self, canvas, matrix):
        canvas.concat(skia.Matrix.MakeAll(*matrix))

    def clip_path(self, canvas, path, intersect, antialias):
        op = skia.ClipOp.kIntersect if intersect else skia.ClipOp.kDifference
        canvas.clipPath(to_path(path._shape()), op, antialias)

    def clip_rect(self, canvas, rect, intersect, antialias):
        op = skia.ClipOp.kIntersect if intersect else skia.ClipOp.kDifference
        canvas.clipRect(skia.Rect(*rect), op, antialias)

    def clear(self, canvas, color):
        canvas.clear(skia.Color4f(*color))

    def draw_paint(self, canvas, paint):
        canvas.drawPaint(to_paint(paint))

    def draw_path(self, canvas, path, paint):
        self.calls.append("draw_path")
        canvas.drawPath(to_path(path._shape()), to_paint(paint))

    def draw_rect(self, canvas, rect, paint):
        canvas.drawRect(skia.Rect(*rect), to_paint(paint))

    def draw_image(self, canvas, image, x, y, nearest, paint):
        sampling = skia.SamplingOptions(skia.FilterMode.kNearest if nearest else skia.FilterMode.kLinear)
        canvas.drawImage(to_image(image), x, y, sampling, to_paint(paint))

    def draw_picture(self, canvas, picture):
        canvas.drawPicture(picture)

    def encode(self, pixels, premultiplied, format, quality):
        alpha = skia.kPremul_AlphaType if premultiplied else skia.kUnpremul_AlphaType
        image = skia.Image.fromarray(np.ascontiguousarray(pixels), colorType=skia.kRGBA_8888_ColorType,
                                     alphaType=alpha)
        data = image.encodeToData(FORMATS[format], quality)
        return None if data is None else bytes(data)

    def decode(self, data, srgb):
        encoded = skia.Data.MakeWithCopy(data)
        try:
            codec = skia.Codec.MakeFromData(encoded)
        except RuntimeError:
            codec = None
        if codec is None:
            return None
        size = codec.getInfo()
        info = skia.ImageInfo.Make(size.width(), size.height(), skia.kRGBA_8888_ColorType, skia.kUnpremul_AlphaType,
                                   skia.ColorSpace.MakeSRGB() if srgb else None)
        rgba = np.zeros((size.height(), size.width(), 4), np.uint8)
        return rgba if codec.getPixels(info, rgba, info.minRowBytes()) == skia.Codec.Result.kSuccess else None

    def make_typeface(self, data):
        self.calls.append("make_typeface")
        return skia.Typeface.MakeFromData(skia.Data.MakeWithCopy(data))

    def family_name(self, typeface):
        return typeface.getFamilyName()

    def glyph_ids(self, typeface, text):
        self.calls.append("glyph_ids")
        return list(skia.Font(typeface).textToGlyphs(text))

    def _font(self, font):
        return skia.Font(font.typeface._handle, font.size, font.scale_x, font.skew_x)

    def glyph_widths(self, font, glyphs):
        self.calls.append("glyph_widths")
        return list(self._font(font).getWidths(glyphs))

    def glyph_bounds(self, font, glyphs):
        self.calls.append("glyph_bounds")
        return [value for rect in self._font(font).getBounds(glyphs) for value in rect]

    def font_metrics(self, font):
        from svgwriter._internal._backend._canvaskit._adapter import Metrics

        found = self._font(font).getMetrics()
        return Metrics(found.fAscent, found.fDescent, found.fLeading, (found.fXMin, found.fTop, found.fXMax, found.fBottom),
                       (found.fUnderlineThickness, found.fUnderlinePosition),
                       (found.fStrikeoutThickness, found.fStrikeoutPosition))

    def draw_glyphs(self, canvas, font, glyphs, transforms, paint):
        self.calls.append("draw_glyphs")
        builder = skia.TextBlobBuilder()
        builder.allocRunRSXform(self._font(font), glyphs, [skia.RSXform(*transforms[index:index + 4])
                                                           for index in range(0, len(transforms), 4)])
        canvas.drawTextBlob(builder.make(), 0, 0, to_paint(paint))
