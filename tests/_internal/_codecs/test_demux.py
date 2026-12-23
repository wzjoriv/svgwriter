"""Reading MP4 and WebM files back into encoded frames: what the muxers write comes out the same."""

from __future__ import annotations

import pytest

from svgwriter._internal._codecs._chunks import VideoChunk
from svgwriter._internal._codecs._demux import demux, demux_mp4, demux_webm
from svgwriter._internal._codecs._mp4 import mux_mp4, vp9_configuration
from svgwriter._internal._codecs._webm import mux_webm

from . import bitstreams

FPS = 10.0
WIDTH, HEIGHT = 32, 24
FRAME = 100_000
needs_ffmpeg = pytest.mark.ffmpeg


def _chunks(count: int = 5, every: int = 3) -> list[VideoChunk]:
    return [VideoChunk(bytes([index + 1]) * (index + 3), index % every == 0, index * FRAME, FRAME)
            for index in range(count)]


def _same(found: list[VideoChunk], made: list[VideoChunk]) -> None:
    assert [(chunk.data, chunk.key, chunk.timestamp, chunk.duration) for chunk in found] == [
        (chunk.data, chunk.key, chunk.timestamp, chunk.duration) for chunk in made]


class TestWebm:
    @pytest.mark.parametrize("codec", ["vp8", "vp9"])
    def test_frames_come_back_as_written(self, codec: str) -> None:
        made = _chunks()
        track = demux_webm(mux_webm(made, codec, WIDTH, HEIGHT, FPS))
        _same(track.chunks, made)
        assert (track.width, track.height, track.fps, track.description) == (WIDTH, HEIGHT, FPS, None)
        assert track.codec == "vp8" if codec == "vp8" else track.codec.startswith("vp09.")

    def test_many_clusters(self) -> None:
        made = _chunks(count=90, every=10)
        _same(demux(mux_webm(made, "vp8", WIDTH, HEIGHT, FPS), ".WEBM").chunks, made)

    def test_a_cluster_of_unknown_size_ends_at_the_next(self) -> None:
        data = bytearray(mux_webm(_chunks(count=4, every=2), "vp8", WIDTH, HEIGHT, FPS))
        cluster = data.index(bytes.fromhex("1f43b675"))
        width = data[cluster + 4]
        length = 8 - (width.bit_length() - 1) if width else 8
        marker = 1 << (8 - length)
        data[cluster + 4:cluster + 4 + length] = bytes([marker | (marker - 1)]) + b"\xff" * (length - 1)
        _same(demux_webm(bytes(data)).chunks, _chunks(count=4, every=2))

    def test_not_a_video(self) -> None:
        with pytest.raises(ValueError):
            demux_webm(b"\x1a\x45\xdf\xa3\x80")

    @needs_ffmpeg
    def test_vp9_from_a_real_encoder(self) -> None:
        stream = bitstreams.encode(bitstreams.frames(6, WIDTH, HEIGHT), "vp9", FPS)
        made = bitstreams.vpx_chunks(stream, FPS)
        track = demux_webm(mux_webm(made, "vp9", WIDTH, HEIGHT, FPS))
        _same(track.chunks, made)
        assert track.codec.startswith("vp09.00.")


class TestMp4:
    def test_vp9_frames_come_back_as_written(self) -> None:
        made = _chunks()
        track = demux_mp4(mux_mp4(made, "vp9", vp9_configuration(0, 10), 16, 8))
        _same(track.chunks, made)
        assert (track.codec, track.width, track.height, track.description) == ("vp09.00.10.08", 16, 8, None)
        assert track.fps == pytest.approx(FPS)

    @pytest.mark.parametrize("container", ["mp4", "m4v", "mov"])
    def test_every_brand(self, container: str) -> None:
        made = _chunks(count=3)
        data = mux_mp4(made, "vp9", vp9_configuration(0, 10), 16, 8, container=container)
        _same(demux(data, f".{container}").chunks, made)

    def test_not_a_video(self) -> None:
        with pytest.raises(ValueError):
            demux_mp4(b"\x00\x00\x00\x08free")

    @needs_ffmpeg
    def test_h264_keeps_its_description_and_codec(self) -> None:
        stream = bitstreams.encode(bitstreams.frames(6, WIDTH, HEIGHT), "avc", FPS)
        made, record = bitstreams.avc_chunks(stream, FPS)
        track = demux_mp4(mux_mp4(made, "avc", record, WIDTH, HEIGHT))
        _same(track.chunks, made)
        assert track.description == record and track.codec == f"avc1.{record[1:4].hex().upper()}"

    @needs_ffmpeg
    def test_reordered_frames_keep_their_showing_times(self, tmp_path) -> None:
        stream, order = bitstreams.reordered(bitstreams.frames(8, WIDTH, HEIGHT), FPS, str(tmp_path))
        made, record = bitstreams.avc_chunks(stream, FPS, order=order)
        track = demux_mp4(mux_mp4(made, "avc", record, WIDTH, HEIGHT))
        assert [chunk.data for chunk in track.chunks] == [chunk.data for chunk in made]
        assert sorted(chunk.timestamp for chunk in track.chunks) == [index * FRAME for index in range(8)]
