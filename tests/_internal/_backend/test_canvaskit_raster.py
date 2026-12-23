from __future__ import annotations

import sys

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._backend import BACKENDS, active, select, supports

from .skia_adapter import SkiaAdapter

MEAN_LIMIT = 0.5
MAX_LIMIT = 8


def _scene() -> svg.Document:
    doc = svg.Document(160, 120)
    doc.rect(5, 5, 60, 40, fill=svg.LinearGradient.horizontal("red", "blue"), stroke="black", stroke_width=3, rx=6)
    doc.circle(40, 90, 25, fill=svg.RadialGradient(svg.Stop(0, "white"), svg.Stop(1, "black", opacity=0.5), fx=0.3),
               stroke="orange", stroke_width=4)
    doc.rect(95, 5, 50, 50, fill="green", clip_path=doc.define(svg.ClipPath(svg.circle(120, 30, 20))))
    mask = doc.define(svg.Mask(svg.rect(0, 60, 160, 60, fill="white"), svg.circle(110, 90, 10, fill="black")))
    group = doc.add(svg.Group(opacity=0.6, transform="rotate(15 110 90)", mask=mask))
    group.add(svg.rect(80, 70, 50, 30, fill="purple"))
    group.add(svg.rect(100, 80, 50, 30, fill="teal"))
    doc.path("M10 110 Q50 60 90 110", fill="none", stroke="navy", stroke_width=2, stroke_dasharray="6 3")
    pixels = np.zeros((8, 8, 4), np.uint8)
    pixels[..., 0], pixels[..., 3] = np.arange(8) * 30, 255
    doc.add(svg.Image(pixels, 130, 95, 24, 24))
    return doc


def _premultiplied(pixels: np.ndarray) -> np.ndarray:
    return np.concatenate([pixels[..., :3] * pixels[..., 3:], pixels[..., 3:]], axis=-1) * 255


@pytest.mark.xfail(sys.platform == "darwin", strict=True,
                   reason="skia's SVG renderer composes the markup's rotate(15 110 90) in float32 itself while the "
                          "shape painter draws the exact matrix; the rotated mask circle's edge antialiasing follows "
                          "that rounding, which differs on macOS arm64 (8 levels there, 4 on Linux and Windows)")
def test_drawing_through_canvaskit_matches_skias_own_renderer(canvaskit: object) -> None:
    ours = _scene().rasterize()
    select("skia")
    theirs = _scene().rasterize()
    gap = np.abs(_premultiplied(ours) - _premultiplied(theirs))
    assert ours.shape == theirs.shape
    assert gap.mean() < MEAN_LIMIT and gap.max() < MAX_LIMIT


def test_canvaskit_has_no_svg_renderer_but_encodes_jpeg_and_webp(canvaskit: object) -> None:
    assert not supports("svgdom", "drawing")
    assert BACKENDS.get("canvaskit").features == {"jpeg", "webp"}


@pytest.mark.parametrize(("format", "magic"), [("png", b"\x89PNG"), ("jpeg", b"\xff\xd8"), ("webp", b"RIFF")])
def test_exports_and_previews_go_through_canvaskit(canvaskit: object, format: str, magic: bytes) -> None:
    assert _scene().export(format)[:len(magic)] == magic
    assert _scene()._repr_png_()[:4] == b"\x89PNG"


def test_the_raster_frame_renderer_draws_through_canvaskit(canvaskit: SkiaAdapter) -> None:
    from svgwriter.motion.video import frames

    doc = svg.Document(8, 4)
    doc.rect(0, 0, 4, 4, fill="red")
    frame = next(iter(frames(doc, fps=1, duration=1, renderer="raster")))
    pixels = np.frombuffer(frame.data, np.uint8).reshape(4, 8, 4)
    assert pixels[0, 0].tolist() == [255, 0, 0, 255] and pixels[0, 7].tolist() == [255, 255, 255, 255]
    assert "draw_path" in canvaskit.calls


def test_images_round_trip_through_encoding_and_decoding(canvaskit: object) -> None:
    sk = active("drawing")
    pixels = np.zeros((2, 3, 4), np.uint8)
    pixels[0, 0] = (255, 0, 0, 128)
    pixels[1, 2] = (0, 0, 255, 255)
    image = sk.Image.fromarray(pixels, colorType=sk.kRGBA_8888_ColorType, alphaType=sk.kUnpremul_AlphaType)
    assert (image.width(), image.height()) == (3, 2)
    assert image.toarray(alphaType=sk.kPremul_AlphaType)[0, 0].tolist() == [128, 0, 0, 128]
    decoded = sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy(bytes(image.encodeToData(sk.kPNG, 100))))
    assert np.array_equal(decoded.toarray(colorType=sk.kRGBA_8888_ColorType, alphaType=sk.kUnpremul_AlphaType),
                          pixels)
    codec = sk.Codec.MakeFromData(image.encodeToData())
    info = sk.ImageInfo.Make(3, 2, sk.kRGBA_8888_ColorType, sk.kUnpremul_AlphaType, sk.ColorSpace.MakeSRGB())
    out = np.zeros((2, 3, 4), np.uint8)
    assert codec.getPixels(info, out, info.minRowBytes()) == sk.Codec.Result.kSuccess
    assert np.array_equal(out, pixels)
    assert sk.Codec.MakeFromData(sk.Data.MakeWithCopy(b"not an image")) is None


def test_canvas_tracks_its_matrix_and_plays_pictures(canvaskit: object) -> None:
    sk = active("drawing")
    recorder = sk.PictureRecorder()
    recording = recorder.beginRecording(sk.Rect.MakeWH(4, 4))
    recording.drawRect(sk.Rect.MakeXYWH(0, 0, 1, 1), sk.Paint(Color4f=sk.Color4f(0, 1, 0, 1)))
    picture = recorder.finishRecordingAsPicture()
    surface = sk.Surface(4, 4)
    canvas = surface.getCanvas()
    canvas.scale(2, 2)
    canvas.save()
    canvas.translate(1, 0)
    assert list(canvas.getTotalMatrix()._values[:3]) == [2, 0, 2]
    canvas.drawPicture(picture)
    canvas.restore()
    canvas.setMatrix(sk.Matrix.Translate(0, 2))
    canvas.drawPicture(picture, sk.Matrix.Scale(2, 2))
    pixels = surface.makeImageSnapshot().toarray()
    assert pixels[0, 2, 1] == 255 and pixels[0, 0, 3] == 0 and pixels[3, 1, 1] == 255


def test_paints_change_their_spec_only_when_set(canvaskit: object) -> None:
    sk = active("drawing")
    paint = sk.Paint(AntiAlias=True, Color=sk.Color(255, 0, 0))
    first = paint.spec()
    assert paint.spec() is first and first.color == (1.0, 0.0, 0.0, 1.0)
    paint.setAlphaf(0.5)
    assert paint.spec() is not first and paint.getAlphaf() == 0.5
    assert sk.ColorFilters.SRGBToLinearGamma().filterColor(sk.Color(128, 128, 128)) == sk.Color(55, 55, 55)


def test_paths_count_their_changes(canvaskit: object) -> None:
    sk = active("drawing")
    path = sk.Path()
    counts = [path._changes]
    path.moveTo(0, 0)
    counts.append(path._changes)
    path.lineTo(1, 1).close()
    counts.append(path._changes)
    path.setFillType(sk.PathFillType.kEvenOdd)
    counts.append(path._changes)
    assert counts == sorted(set(counts))


def test_half_precision_surfaces_draw_in_eight_bits_and_report_half_floats(canvaskit: object) -> None:
    sk = active("drawing")
    surface = sk.Surface.MakeRaster(sk.ImageInfo.Make(2, 2, sk.kRGBA_F16_ColorType, sk.kPremul_AlphaType))
    assert surface.getCanvas().imageInfo().colorType() == sk.kRGBA_F16_ColorType
    surface.getCanvas().clear(sk.Color4f(1, 0, 0, 1))
    pixels = surface.makeImageSnapshot().toarray(colorType=sk.kRGBA_F16_ColorType, alphaType=sk.kPremul_AlphaType)
    assert pixels.dtype == np.float16 and pixels[0, 0].tolist() == [1, 0, 0, 1]
