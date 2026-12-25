"""Raster files read back as documents: physical size, resolution, title, animation frames and TIFF pages."""

from __future__ import annotations

import gc
import warnings
from types import SimpleNamespace
from typing import Any, TypeVar

import numpy as np
import pytest

import vecscript as vs
from vecscript.formats.inkscape import export_hints

STILL = ["png", "jpeg", "webp", "bmp", "gif", "pnm", "tiff"]
STATES_DPI = ["png", "jpeg", "bmp", "tiff"]
"""Formats that store a resolution."""
STATES_TITLE = ["png", "tiff"]
"""Formats that store a title and a description."""
ANIMATED = {"gif": {}, "png": {"animate": True}, "webp": {"animate": True}}
T = TypeVar("T", bound=vs.Element)


def _badge() -> vs.Document:
    doc = vs.Document(40, 20)
    doc.rect(0, 0, 40, 20, fill="#ff0000")
    doc.rect(20, 0, 20, 20, fill="#0000ff")
    return doc


def _moving() -> vs.Document:
    doc = vs.Document(40, 20)
    doc.rect(0, 0, 40, 20, fill="white")
    ball = doc.circle(5, 10, 4, fill="black")
    ball.add(vs.Animate(attribute_name="cx", from_=5, to=35, dur=1))
    return doc


def _one(doc: vs.Document, kind: type[T]) -> T:
    found = doc.root.find(kind)
    assert found is not None, f"no {kind.__name__}"
    return found


def _rgba(image: vs.Image) -> np.ndarray:
    assert image.has_pixels
    return image.pixels.rgba()


def _read(data: bytes | str, fmt: str, **options: Any) -> vs.Document:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return vs.Document.from_string(data, fmt, **options)


@pytest.mark.parametrize("fmt", STILL)
def test_a_still_raster_reads_as_one_image_at_its_size(fmt: str) -> None:
    back = _read(_badge().export(fmt), fmt)
    images = back.root.find_all(vs.Image)
    assert len(images) == 1 and images[0].shape == (20, 40)
    assert back.root.width == pytest.approx(40) and back.root.height == pytest.approx(20)


@pytest.mark.parametrize("fmt", STATES_DPI)
def test_the_resolution_survives_and_keeps_the_physical_size(fmt: str) -> None:
    back = _read(_badge().export(fmt, dpi=192), fmt)
    assert back.root.width == pytest.approx(40) and back.root.view_box is not None
    assert back.root.view_box.width == 80
    assert export_hints(back).dpi == pytest.approx(192)
    again = back.export(fmt)
    assert _one(_read(again, fmt), vs.Image).shape == (40, 80)


@pytest.mark.parametrize("fmt", STATES_TITLE)
def test_title_and_description_survive(fmt: str) -> None:
    doc = _badge()
    doc.accessible_title("Badge")
    doc.accessible_description("Red and blue halves")
    back = _read(doc.export(fmt), fmt)
    assert _one(back, vs.Title).children == ["Badge"]
    assert _one(back, vs.Desc).children == ["Red and blue halves"]


@pytest.mark.parametrize("fmt", ANIMATED)
def test_an_animation_reads_as_one_image_per_frame(fmt: str) -> None:
    data = _moving().export(fmt, fps=4, **ANIMATED[fmt])
    back = _read(data, fmt)
    frames = back.root.find_all(vs.Image)
    assert len(frames) == 4
    assert _one(back, vs.Animate).get("calcMode") == "discrete"
    one = _read(data, fmt, frame=2).root.find_all(vs.Image)
    assert len(one) == 1 and np.allclose(_rgba(one[0]), _rgba(frames[2]), atol=2 / 255)
    with pytest.raises(ValueError, match="frame=9 does not exist"):
        _read(data, fmt, frame=9)


@pytest.mark.parametrize("fmt", ["gif", "webp"])
def test_animation_frames_decode_after_the_memory_is_reused(fmt: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from vecscript._internal._codecs import _skia

    data = _moving().export(fmt, fps=4, **ANIMATED[fmt])
    assert isinstance(data, bytes)
    expected = _skia.skia_frames(data)
    assert expected is not None
    backend = _skia.sk

    class Churned:
        def __init__(self, codec: Any) -> None:
            self.codec = codec

        def __getattr__(self, name: str) -> Any:
            return getattr(self.codec, name)

        def getPixels(self, *args: Any) -> Any:  # noqa: N802
            gc.collect()
            churn = [backend.Data.MakeWithCopy(b"\xff" * len(data)) for _ in range(64)]
            del churn
            return self.codec.getPixels(*args)

    def make_from_data(encoded: Any) -> Any:
        codec = backend.Codec.MakeFromData(encoded)
        return None if codec is None else Churned(codec)

    codec = SimpleNamespace(MakeFromData=make_from_data, Options=backend.Codec.Options, Result=backend.Codec.Result)
    namespace = {name: getattr(backend, name) for name in dir(backend)}
    monkeypatch.setattr(_skia, "sk", SimpleNamespace(**{**namespace, "Codec": codec}))
    frames, seconds, plays = _skia.skia_frames(data) or ([], [], -1)
    assert (seconds, plays) == (expected[1], expected[2])
    assert all(np.array_equal(got, want) for got, want in zip(frames, expected[0], strict=True))


def test_a_gif_animation_round_trips_frame_for_frame() -> None:
    data = _moving().export("gif", fps=4)
    again = _read(_read(data, "gif").export("gif", fps=4), "gif").root.find_all(vs.Image)
    for before, after in zip(_read(data, "gif").root.find_all(vs.Image), again, strict=True):
        assert np.array_equal(_rgba(before), _rgba(after))


@pytest.mark.parametrize("fmt", ANIMATED)
@pytest.mark.parametrize("loop", [0, 1, 3])
def test_loop_counts_plays_in_every_animated_format(fmt: str, loop: int) -> None:
    back = _read(_moving().export(fmt, fps=4, loop=loop, **ANIMATED[fmt]), fmt)
    animate = _one(back, vs.Animate)
    assert str(animate.get("repeatCount")) == ("indefinite" if loop == 0 else f"{loop}")


def test_tiff_pages_read_one_by_one_or_all() -> None:
    first, second = _badge(), vs.Document(10, 10)
    second.rect(0, 0, 10, 10, fill="green")
    data = vs.formats.get("tiff").write([first, second])
    assert isinstance(data, bytes)
    pages = vs.formats.get("tiff").read(data, page=None)
    assert isinstance(pages, list)
    assert [_one(page, vs.Image).shape for page in pages] == [(20, 40), (10, 10)]
    assert _one(_read(data, "tiff", page=1), vs.Image).shape == (10, 10)


def test_an_unedited_jpeg_keeps_its_own_bytes() -> None:
    data = _badge().export("jpeg")
    back = _read(data, "jpeg")
    assert str(back.export("svg")).count("data:image/jpeg;base64,") == 1


@pytest.mark.parametrize("fmt", ["jpeg", "bmp", "pnm", "tiff"])
def test_still_formats_refuse_animation_options(fmt: str) -> None:
    with pytest.raises(ValueError, match=f"{fmt} holds one still image; animate with gif"):
        _badge().export(fmt, animate=True)


def test_hidden_images_stay_hidden_in_rasters() -> None:
    doc = vs.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill="white")
    doc.add(vs.Image(np.zeros((10, 10, 4)) + [0, 0, 0, 1], 0, 0, 10, 10, visibility="hidden"))
    assert np.allclose(_rgba(_one(_read(doc.export("png"), "png"), vs.Image))[..., :3], 1)
