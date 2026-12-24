from __future__ import annotations

import base64
import re

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.elements.structure import Pixels


class TestConstruction:
    def test_rgb_float_is_opaque_scalar_alpha(self) -> None:
        img = svg.Image(np.full((2, 3, 3), 0.5))
        assert img.to_array().shape == (2, 3, 3) and img.to_array().dtype == np.float32 and img.alpha == 1.0
        assert (img.width, img.height) == (3, 2) and img.shape == (2, 3)

    def test_rgba_uint8_splits_alpha(self) -> None:
        data = np.zeros((2, 2, 4), np.uint8)
        data[..., 3] = [[255, 0], [128, 255]]
        img = svg.Image(data)
        assert img.to_array().shape == (2, 2, 3) and img.alpha.shape == (2, 2, 1)
        assert img.alpha[1, 0, 0] == pytest.approx(128 / 255)

    def test_opaque_rgba_compacts_to_scalar(self) -> None:
        assert svg.Image(np.ones((2, 2, 4))).alpha == 1.0

    def test_from_pixels_copies_them(self) -> None:
        photo = svg.Image(np.full((4, 6, 3), 0.5))
        cut = photo.pixels & svg.rect(0, 0, 3, 4)
        img = svg.Image(cut, x=2)
        assert img.shape == (4, 6) and (img.x, img.width) == (2, 6)
        assert img.alpha[0, 0, 0] == 1.0 and img.alpha[0, 5, 0] == 0.0 and img.pixels is not cut
        assert svg.Image(cut, alpha=0.5).alpha == 0.5

    def test_grayscale_and_gray_alpha(self) -> None:
        g = svg.Image(np.linspace(0, 1, 6).reshape(2, 3))
        assert g.to_array().shape == (2, 3, 1)
        ga = svg.Image(np.dstack([np.zeros((2, 3)), np.eye(2, 3)]))
        assert ga.to_array().shape == (2, 3, 1) and ga.alpha.shape == (2, 3, 1)
        assert g.to_array(mode="rgba").shape == (2, 3, 4)

    @pytest.mark.parametrize("alpha", [0.5, np.full((2, 3), 0.5), np.full((2, 3, 1), 0.5), np.full((1, 3), 0.5)])
    def test_uniform_alpha_compacts_to_float(self, alpha: object) -> None:
        img = svg.Image(np.zeros((2, 3, 3)), alpha=alpha)
        assert img.alpha == 0.5 and isinstance(img.alpha, float)
        assert (img.to_array() * img.alpha).shape == (2, 3, 3)

    @pytest.mark.parametrize(("alpha", "stored"), [
        (np.linspace(0, 1, 3), (1, 3, 1)),
        (np.array([[0.0, 0.5, 1.0]]), (1, 3, 1)),
        (np.array([[0.0], [1.0]]), (2, 1, 1)),
        (np.arange(6).reshape(2, 3) / 5, (2, 3, 1)),
        (np.arange(6).reshape(2, 3, 1) / 5, (2, 3, 1)),
        (np.array([[[0.0], [0.5], [1.0]]]), (1, 3, 1)),
        (np.array([[[0.0]], [[1.0]]]), (2, 1, 1)),
    ])
    def test_alpha_keeps_broadcastable_shape(self, alpha: np.ndarray, stored: tuple[int, ...]) -> None:
        color = np.random.default_rng(0).random((2, 3, 3))
        img = svg.Image(color, alpha=alpha)
        assert img.alpha.shape == stored and img.alpha.dtype == np.float32
        full = np.broadcast_to(alpha.reshape(stored) if alpha.ndim < 3 else alpha, (2, 3, 1))
        expected = svg.Image(np.dstack([color, full[..., 0]]))
        assert np.array_equal(img.to_array(mode="rgba"), expected.to_array(mode="rgba"))
        assert img.encode("png") == expected.encode("png")
        assert (img.to_array() * img.alpha).shape == (2, 3, 3)
        assert img.pixels.clone() == img.pixels

    @pytest.mark.parametrize("alpha", [np.zeros(2), np.zeros((3, 1)), np.zeros((2, 2)), np.zeros((2, 3, 3)),
                                       np.zeros((1, 2, 3, 1))])
    def test_alpha_that_does_not_broadcast_raises(self, alpha: np.ndarray) -> None:
        with pytest.raises(ValueError, match=re.escape(f"alpha of shape {alpha.shape} does not broadcast")):
            svg.Image(np.zeros((2, 3, 3)), alpha=alpha)

    def test_errors(self) -> None:
        with pytest.raises(ValueError, match="alpha must be in 0..1"):
            svg.Image(np.full((2, 2, 3), 0.5), alpha=2.0)
        with pytest.raises(ValueError, match="alpha must be in 0..1"):
            svg.Image(np.full((2, 2, 4), 1.5))
        with pytest.raises(ValueError, match="finite"):
            svg.Image(np.full((2, 2, 3), np.nan))
        with pytest.raises(ValueError, match="shape"):
            svg.Image(np.zeros((2, 2, 5)))
        with pytest.raises(ValueError, match="twice"):
            svg.Image(np.zeros((2, 2, 4)), alpha=0.5)
        with pytest.raises(TypeError, match="numeric"):
            svg.Image(np.array([["a"]]))

    def test_explicit_size_is_kept(self) -> None:
        img = svg.Image(np.zeros((2, 2, 3)), 5, 6, 20, 10)
        assert img.bbox == (5, 6, 20, 10)


class TestEditing:
    def test_in_place_and_assignment(self) -> None:
        img = svg.Image(np.zeros((2, 2, 3)))
        values = img.to_array()
        values[0, 0] = (1, 0, 0)
        img.color = svg.Color(values)
        img.alpha = np.array([[1, 0.5], [1, 1]])
        assert np.allclose(img.to_array(mode="rgba")[0, 1, 3], 0.5) and np.allclose(img.to_array(mode="rgba")[0, 0], (1, 0, 0, 1))
        img.color = svg.Color(np.ones((2, 2, 3)))
        assert np.allclose(img.to_array(), 1) and img.alpha.shape == (2, 2, 1)

    @pytest.mark.parametrize("space", ["oklch", "lab", "display-p3", "hsl"])
    def test_assigning_color_in_another_space_keeps_the_look(self, space: str) -> None:
        values = np.random.default_rng(1).random((3, 4, 3)).astype(np.float32)
        img = svg.Image(values, opacity=0.5)
        img.alpha = 0.75
        img.color = img.color.to(space)
        assert img.color.space == space and img.alpha == 0.75
        assert np.allclose(img.to_array("srgb"), values, atol=1e-4)
        img.color[0, 0] = "red"
        assert np.allclose(img.to_array("srgb")[0, 0], (1, 0, 0), atol=1e-4)

    def test_linked_image_has_no_pixels(self) -> None:
        img = svg.Image("pic.png", 0, 0, 10, 10)
        assert not img.has_pixels and str(img.get("xlink:href")) == "pic.png"
        with pytest.raises(TypeError, match="no embedded pixels"):
            _ = img.pixels
        with pytest.raises(TypeError, match="Image.open"):
            _ = img.color


class TestRoundTrip:
    def test_written_as_png_data_uri_and_parsed_back_lazily(self) -> None:
        data = (np.arange(24, dtype=np.uint8).reshape(2, 3, 4) * 10)
        img = svg.Image(data)
        text = str(img)
        assert 'xlink:href="data:image/png;base64,' in text
        back = svg.io.parse(text)
        assert isinstance(back.pixels, Pixels) and np.allclose(back.to_array(mode="rgba"), img.to_array(mode="rgba"), atol=1 / 255)

    def test_unmodified_parsed_uri_is_written_verbatim(self) -> None:
        uri = svg.Image(np.zeros((1, 1, 3))).pixels.svg_value()
        img = svg.io.parse(f'<image xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="{uri}"/>')
        assert img.has_pixels and img.pixels.svg_value() == uri

    def test_open_file_and_encode(self, tmp_path) -> None:
        path = tmp_path / "x.png"
        path.write_bytes(svg.Image(np.ones((3, 4, 3)) * 0.2).encode("png"))
        img = svg.Image.open(path, x=1)
        assert img.shape == (3, 4) and (img.x, img.width) == (1, 4) and np.allclose(img.to_array(), 0.2, atol=0.01)
        assert img.encode("jpeg")[:2] == bytes.fromhex("ffd8")
        with pytest.raises(ValueError, match="decode"):
            Pixels.decode(b"junk")

    def test_renders_in_documents(self) -> None:
        doc = svg.Document(4, 4)
        doc += svg.Image(np.tile([0.0, 0.0, 1.0], (4, 4, 1)))
        assert np.allclose(svg.ops.rasterize(doc)[2, 2], (0, 0, 1, 1), atol=0.01)


class TestToImage:
    def test_rasterized_and_placed(self) -> None:
        c = svg.Circle(10, 10, 5, fill="red")
        img = c.to_image(scale=2)
        assert img.shape == (20, 20) and img.bbox == (5, 5, 10, 10)
        assert np.allclose(img.to_array()[10, 10], (1, 0, 0)) and img.alpha[0, 0, 0] == 0

    def test_opaque_background_compacts_alpha(self) -> None:
        assert svg.Rect(0, 0, 3, 3, fill="red").to_image(background="white", padding=1).alpha == 1.0

    def test_image_to_image(self) -> None:
        img = svg.Image(np.ones((2, 2, 3)), 0, 0, 2, 2)
        assert img.to_image().shape == (2, 2)


def blue(size: int = 4) -> svg.Image:
    return svg.Image(np.tile([0.0, 0.0, 1.0], (size, size, 1)))


class TestImageRendering:
    def test_z_order_vector_over_image_and_image_over_vector(self) -> None:
        doc = svg.Document(10, 4)
        doc.rect(0, 0, 10, 4, fill="red")
        doc += blue().place(4, 2)
        doc.rect(5, 0, 5, 4, fill="lime")
        px = svg.ops.rasterize(doc)
        assert np.allclose(px[2, 1], (1, 0, 0, 1)) and np.allclose(px[2, 3], (0, 0, 1, 1), atol=0.02)
        assert np.allclose(px[2, 7], (0, 1, 0, 1))

    def test_transform_opacity_and_group(self) -> None:
        doc = svg.Document(8, 8)
        g = doc.group(opacity=0.5)
        g += blue() + (4, 4)
        px = svg.ops.rasterize(doc)
        assert px[1, 1, 3] == 0 and np.isclose(px[6, 6, 3], 0.5, atol=0.02)

    def test_aspect_ratio_meet_and_none(self) -> None:
        doc = svg.Document(8, 4)
        doc += svg.Image(np.tile([0.0, 0.0, 1.0], (4, 4, 1)), 0, 0, 8, 4)
        px = svg.ops.rasterize(doc)
        assert px[2, 0, 3] == 0 and px[2, 4, 3] == pytest.approx(1)
        doc2 = svg.Document(8, 4)
        doc2 += svg.Image(np.tile([0.0, 0.0, 1.0], (4, 4, 1)), 0, 0, 8, 4, preserve_aspect_ratio="none")
        assert svg.ops.rasterize(doc2)[2, 0, 3] == pytest.approx(1)

    def test_view_box_scaling(self) -> None:
        doc = svg.Document(root=svg.Svg(view_box=(0, 0, 4, 4), width=8, height=8))
        doc += blue()
        assert svg.ops.rasterize(doc).shape == (8, 8, 4) and svg.ops.rasterize(doc)[7, 7, 3] == pytest.approx(1)

    def test_element_rasterize_with_image_inside(self) -> None:
        g = svg.Group(svg.Rect(0, 0, 8, 4, fill="red"), blue())
        px = g.rasterize()
        assert np.allclose(px[1, 1], (0, 0, 1, 1), atol=0.02) and np.allclose(px[1, 6], (1, 0, 0, 1))

    def test_rendering_leaves_document_untouched(self) -> None:
        doc = svg.Document(4, 4)
        r = doc.rect(0, 0, 1, 1)
        doc += blue()
        doc.circle(1, 1, 1)
        before = doc.to_string()
        svg.ops.rasterize(doc)
        assert doc.to_string() == before and not r.has("display")

    def test_clipped_image(self) -> None:
        doc = svg.Document(4, 4)
        doc += blue().clip(svg.Rect(0, 0, 2, 4))
        px = svg.ops.rasterize(doc)
        assert px[1, 0, 3] == pytest.approx(1) and px[1, 3, 3] == 0


def _photo(tmp_path, quality=80):
    y, x = np.mgrid[0:240, 0:320] / 240
    photo = np.dstack([np.sin(9 * x) ** 2, np.cos(7 * y) ** 2, (x * y) % 1])
    path = tmp_path / "photo.jpg"
    path.write_bytes(svg.Image(photo).encode("jpeg", quality=quality))
    return path


def test_opened_jpeg_embeds_near_its_file_size(tmp_path) -> None:
    path = _photo(tmp_path)
    uri = svg.Image.open(path).pixels.svg_value()
    assert uri.startswith("data:image/jpeg;base64,") and len(uri) < 1.5 * path.stat().st_size
    assert base64.b64decode(uri.partition(",")[2]) == path.read_bytes()


def test_edited_jpeg_falls_back_to_png(tmp_path) -> None:
    path = _photo(tmp_path)
    inplace = svg.Image.open(path)
    inplace.color = inplace.color.lighten(0.1)
    assert inplace.pixels.svg_value().startswith("data:image/png;base64,")
    faded = svg.Image.open(path)
    faded.alpha = 0.5
    assert faded.pixels.svg_value().startswith("data:image/png;base64,")
    assert svg.Image.open(path).pixels.clone().svg_value().startswith("data:image/jpeg;base64,")


def test_jpeg_format_option(tmp_path) -> None:
    pixels = svg.Image.open(_photo(tmp_path)).to_array(alpha=True)[..., :3]
    png = len(svg.Image(pixels).pixels.svg_value())
    low = svg.Image(pixels, format="jpeg", quality=40)
    high = svg.Image(pixels, format="jpeg", quality=95)
    assert low.pixels.svg_value().startswith("data:image/jpeg;base64,")
    assert len(low.pixels.svg_value()) < len(high.pixels.svg_value()) < png
    low.color = svg.Color(pixels * 0.5)
    assert low.pixels.svg_value().startswith("data:image/jpeg;base64,")
    assert svg.Image(pixels, alpha=0.5, format="jpeg").pixels.svg_value().startswith("data:image/png;base64,")
    with pytest.raises(ValueError):
        svg.Image(pixels, format="tiff")
    with pytest.raises(ValueError):
        svg.Image(pixels, format="jpeg", quality=0)


def test_open_with_format_reencodes(tmp_path) -> None:
    path = _photo(tmp_path, quality=95)
    assert len(svg.Image.open(path, format="jpeg", quality=30).pixels.svg_value()) < path.stat().st_size


def test_rotated_jpeg_is_reencoded(tmp_path) -> None:
    data = _photo(tmp_path).read_bytes()
    exif = bytes.fromhex("457869660000" "4d4d002a00000008" "0001" "011200030000000100060000" "00000000")
    rotated = data[:2] + bytes.fromhex("ffe1") + (len(exif) + 2).to_bytes(2, "big") + exif + data[2:]
    path = tmp_path / "rotated.jpg"
    path.write_bytes(rotated)
    assert svg.Image.open(path).pixels.svg_value().startswith("data:image/png;base64,")


class TestAspectFromOneSide:
    def test_width_only_derives_height(self) -> None:
        img = svg.Image(np.zeros((2, 4, 3)), width=100)
        assert (img.width, img.height) == (100.0, 50.0)

    def test_height_only_derives_width(self) -> None:
        img = svg.Image(np.zeros((2, 4, 3)), height=30)
        assert (img.width, img.height) == (60.0, 30.0)

    def test_length_unit_kept(self) -> None:
        img = svg.Image(np.zeros((2, 4, 3)), width=svg.mm(8))
        assert str(img.height) == "4mm"

    def test_both_given_untouched(self) -> None:
        img = svg.Image(np.zeros((2, 4, 3)), width=10, height=10)
        assert (img.width, img.height) == (10.0, 10.0)

    def test_neither_uses_pixels(self) -> None:
        img = svg.Image(np.zeros((2, 4, 3)))
        assert (img.width, img.height) == (4.0, 2.0)

    def test_percentage_falls_back_to_pixel_count(self) -> None:
        img = svg.Image(np.zeros((2, 4, 3)), width="50%")
        assert img.height == 2.0

    def test_pixels_source(self) -> None:
        pixels = Pixels.from_array(np.zeros((3, 6, 3)))
        assert svg.Image(pixels, height=5).width == 10.0

    def test_open_file(self, tmp_path) -> None:
        path = tmp_path / "wide.png"
        path.write_bytes(svg.Image(np.zeros((2, 4, 3))).encode())
        img = svg.Image.open(path, width=40)
        assert img.height == 20.0


class TestToArrayMode:
    SOURCES = {
        "grey": lambda: svg.Image(np.full((2, 3), 0.25)),
        "grey_alpha": lambda: svg.Image(np.dstack([np.full((2, 3), 0.25), np.full((2, 3), 0.5)])),
        "rgb": lambda: svg.Image(np.full((2, 3, 3), [1.0, 0.0, 0.0])),
        "rgba": lambda: svg.Image(np.full((2, 3, 4), [1.0, 0.0, 0.0, 0.5])),
    }
    ALPHA = {"grey": 1.0, "grey_alpha": 0.5, "rgb": 1.0, "rgba": 0.5}

    @pytest.mark.parametrize("kind", SOURCES)
    @pytest.mark.parametrize("mode", ["rgba", "rgb", "la", "l"])
    def test_shapes_and_alpha(self, kind: str, mode: str) -> None:
        img = self.SOURCES[kind]()
        out = img.to_array(mode=mode)  # type: ignore[arg-type]
        assert out.shape == (2, 3, len(mode)) and out.dtype == np.float32
        if mode.endswith("a"):
            assert np.allclose(out[..., -1], self.ALPHA[kind])
        assert np.array_equal(img.to_array(mode=mode.upper()), out)  # type: ignore[arg-type]

    @pytest.mark.parametrize("kind", ["grey", "grey_alpha"])
    def test_gray_repeats_into_rgb(self, kind: str) -> None:
        out = self.SOURCES[kind]().to_array(mode="rgba")
        assert np.allclose(out[..., :3], 0.25)
        assert np.allclose(self.SOURCES[kind]().to_array(mode="l"), 0.25)

    def test_color_to_gray_is_lightness(self) -> None:
        img = self.SOURCES["rgb"]()
        assert np.allclose(img.to_array(mode="l"), img.grayscale().to_array())
        assert np.allclose(img.to_array(mode="rgba")[..., :3], [1.0, 0.0, 0.0])

    def test_none_keeps_own_channels(self) -> None:
        assert self.SOURCES["grey"]().to_array(mode=None).shape == (2, 3, 1)

    def test_rejects_unknown_and_combined(self) -> None:
        img = self.SOURCES["rgb"]()
        with pytest.raises(ValueError, match="mode must be"):
            img.to_array(mode="xyz")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="cannot be combined"):
            img.to_array("oklch", mode="rgb")
        with pytest.raises(ValueError, match="cannot be combined"):
            img.to_array(alpha=True, mode="rgb")

    def test_pixels(self) -> None:
        assert svg.Pixels.from_array([[0.5]]).to_array(mode="la").tolist() == [[[0.5, 1.0]]]
