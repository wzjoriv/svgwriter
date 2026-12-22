from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
import pytest

from svgwriter._internal._codecs._apng import encode_apng, png_chunks
from svgwriter._internal._codecs._chunks import VideoChunk
from svgwriter._internal._codecs._mp4 import mux_mp4, vp9_configuration
from svgwriter._internal._codecs._webm import mux_webm

from . import bitstreams

FPS = 10.0
WIDTH, HEIGHT = 32, 24
needs_ffmpeg = pytest.mark.ffmpeg


def _boxes(data: bytes, start: int = 0, end: int | None = None) -> dict[bytes, bytes]:
    found, position, end = {}, start, len(data) if end is None else end
    while position < end:
        size, kind = struct.unpack(">I4s", data[position:position + 8])
        found[kind] = data[position + 8:position + size]
        position += size
    return found


def _chunks(count: int = 4, every: int = 2) -> list[VideoChunk]:
    return [VideoChunk(bytes([index]) * 5, index % every == 0, index * 100_000, 100_000) for index in range(count)]


class TestApng:
    def test_frames_keep_their_compressed_data_and_order(self) -> None:
        import svgwriter as svg

        pngs = [svg.Pixels.from_array(np.full((3, 2, 4), value)).encode("png") for value in (0.0, 0.5, 1.0)]
        data = encode_apng(pngs, 4, loop=2)
        kinds = [kind for kind, _ in png_chunks(data)]
        assert kinds[:2] == [b"IHDR", b"acTL"] and kinds[-1] == b"IEND"
        assert kinds.count(b"fcTL") == 3 and kinds.count(b"IDAT") >= 1 and b"fdAT" in kinds
        control = dict(png_chunks(data))[b"acTL"]
        assert struct.unpack(">II", control) == (3, 2)
        sequences = [struct.unpack(">I", body[:4])[0] for kind, body in png_chunks(data) if kind in (b"fcTL", b"fdAT")]
        assert sequences == list(range(len(sequences)))

    def test_sizes_must_match_and_frames_exist(self) -> None:
        import svgwriter as svg

        small, large = (svg.Pixels.from_array(np.zeros(shape)).encode("png") for shape in ((2, 2, 4), (3, 2, 4)))
        with pytest.raises(ValueError, match="frame 1 is 2x3, not 2x2"):
            encode_apng([small, large], 10)
        with pytest.raises(ValueError, match="at least one frame"):
            encode_apng([], 10)

    def test_raster_export_is_the_chunked_frames(self) -> None:
        from svgwriter.formats.export._raster._animated import _encode_png
        from svgwriter.formats.export._raster._animated import encode_apng as raster_apng

        frames = [np.full((2, 2, 4), value, np.uint8) for value in (0, 255)]
        assert raster_apng(frames, 10) == encode_apng([_encode_png(frame) for frame in frames], 10)


class TestWebm:
    def test_clusters_start_at_key_frames_and_cues_point_at_them(self) -> None:
        data = mux_webm(_chunks(5, every=2), "vp9", 16, 8, FPS)
        assert data.count(bytes.fromhex("1f43b675")) == 3
        assert data.count(bytes.fromhex("bb")) >= 3 and b"V_VP9" in data and b"svgwriter" in data

    def test_alpha_goes_into_block_additions(self) -> None:
        chunks = [chunk._replace(alpha=b"A" * 3) for chunk in _chunks(3)]
        data = mux_webm(chunks, "vp9", 16, 8, FPS, alpha=True)
        assert data.count(bytes.fromhex("75a1")) == 3 and bytes.fromhex("53c08101") in data
        assert bytes.fromhex("fb") in data

    def test_long_gaps_open_a_new_cluster(self) -> None:
        chunks = [VideoChunk(b"k", True, 0, 1000), VideoChunk(b"p", False, 40_000_000, 1000)]
        assert mux_webm(chunks, "vp8", 4, 4, FPS).count(bytes.fromhex("1f43b675")) == 2

    def test_needs_a_key_frame_first(self) -> None:
        with pytest.raises(ValueError, match="key frame"):
            mux_webm([VideoChunk(b"p", False, 0, 1)], "vp9", 4, 4, FPS)
        with pytest.raises(ValueError, match="at least one frame"):
            mux_webm([], "vp9", 4, 4, FPS)


class TestMp4:
    def test_index_comes_first_and_points_at_the_data(self) -> None:
        chunks = _chunks(4)
        data = mux_mp4(chunks, "vp9", vp9_configuration(0, 10), 16, 8)
        top = _boxes(data)
        assert list(top) == [b"ftyp", b"moov", b"mdat"]
        assert top[b"mdat"] == b"".join(chunk.data for chunk in chunks)
        table = data[data.index(b"stco") + 4:]
        offset = struct.unpack(">II", table[4:12])[1]
        assert data[offset:offset + 5] == chunks[0].data
        assert b"stss" in data and b"ctts" not in data and b"edts" not in data

    def test_reordered_frames_get_composition_offsets_and_an_edit(self) -> None:
        shown = [0, 3, 1, 2]
        chunks = [VideoChunk(b"x", index == 0, time * 100_000, 100_000) for index, time in enumerate(shown)]
        data = mux_mp4(chunks, "avc", b"\x01", 16, 8)
        assert b"ctts" in data and b"elst" in data

    @pytest.mark.parametrize(("container", "brand"), [("mp4", b"isom"), ("m4v", b"M4V "), ("mov", b"qt  ")])
    def test_brands(self, container: str, brand: bytes) -> None:
        data = mux_mp4(_chunks(1), "avc", b"\x01", 16, 8, container=container)
        assert data[8:12] == brand

    def test_needs_a_key_frame_first(self) -> None:
        with pytest.raises(ValueError, match="key frame"):
            mux_mp4([VideoChunk(b"p", False, 0, 1)], "avc", b"", 4, 4)


@needs_ffmpeg
class TestRealBitstreams:
    """ffmpeg reads back every frame of files made from genuine encoder output, decoding them as the raw stream."""

    @pytest.mark.parametrize("codec", ["vp8", "vp9"])
    def test_webm(self, tmp_path: Path, codec: str) -> None:
        images = bitstreams.frames()
        stream = bitstreams.encode(images, codec, FPS)
        target = tmp_path / "clip.webm"
        target.write_bytes(mux_webm(bitstreams.vpx_chunks(stream, FPS), codec, WIDTH, HEIGHT, FPS))
        self._check(target, codec, bitstreams.decode_stream(stream, "ivf", WIDTH, HEIGHT))

    @pytest.mark.parametrize("container", ["mp4", "m4v", "mov"])
    def test_h264(self, tmp_path: Path, container: str) -> None:
        stream = bitstreams.encode(bitstreams.frames(), "avc", FPS)
        chunks, record = bitstreams.avc_chunks(stream, FPS)
        target = tmp_path / f"clip.{container}"
        target.write_bytes(mux_mp4(chunks, "avc", record, WIDTH, HEIGHT, container=container))
        self._check(target, "h264", bitstreams.decode_stream(stream, "h264", WIDTH, HEIGHT))

    def test_h264_with_b_frames(self, tmp_path: Path) -> None:
        stream, order = bitstreams.reordered(bitstreams.frames(16), FPS, str(tmp_path))
        assert order != sorted(order)
        chunks, record = bitstreams.avc_chunks(stream, FPS, order=order)
        target = tmp_path / "clip.mp4"
        target.write_bytes(mux_mp4(chunks, "avc", record, WIDTH, HEIGHT))
        self._check(target, "h264", bitstreams.decode_stream(stream, "h264", WIDTH, HEIGHT))

    def test_vp9_in_mp4(self, tmp_path: Path) -> None:
        stream = bitstreams.encode(bitstreams.frames(), "vp9", FPS)
        target = tmp_path / "clip.mp4"
        target.write_bytes(mux_mp4(bitstreams.vpx_chunks(stream, FPS), "vp9", vp9_configuration(0, 10), WIDTH, HEIGHT))
        self._check(target, "vp9", bitstreams.decode_stream(stream, "ivf", WIDTH, HEIGHT))

    @staticmethod
    def _check(target: Path, codec: str, expected: np.ndarray) -> None:
        found = bitstreams.probe(str(target))
        stream = found["streams"][0]
        assert (stream["codec_name"], stream["width"], stream["height"]) == (codec, WIDTH, HEIGHT)
        assert int(stream["nb_read_frames"]) == len(expected)
        times = [float(frame["best_effort_timestamp_time"]) for frame in found["frames"]]
        assert times == pytest.approx([index / FPS for index in range(len(expected))], abs=2e-3)
        assert np.array_equal(bitstreams.decode(str(target), WIDTH, HEIGHT), expected)
