
import numpy as np
import pytest

import svgwriter as svg

needs_ffmpeg = pytest.mark.ffmpeg


def _ball() -> svg.Document:
    doc = svg.Document(32, 24)
    ball = doc.circle(4, 12, 4, fill="red")
    ball.add(svg.Animate(attribute_name="cx", from_=4, to=28, dur=1, fill="freeze"))
    return doc


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    path = tmp_path_factory.mktemp("video") / "ball.mp4"
    _ball().save(path, fps=10)
    return svg.video.Footage(path)


def _ball_x(image: svg.Image) -> int:
    return int(np.argmin(image.to_array(alpha=True)[12, :, 1]))


def _ramp(count: int = 10, fps: float = 5) -> svg.video.Footage:
    return svg.video.Footage.from_array(np.linspace(0, 1, count)[:, None, None] * np.ones((count, 4, 6)), fps=fps)


class TestArrays:
    def test_from_array_shapes(self):
        assert _ramp()[0].shape == (4, 6)
        assert svg.video.Footage.from_array([np.zeros((2, 3, 4)), np.ones((2, 3, 4))], fps=2)[1].to_array(alpha=True)[0, 0, 3] == 1.0
        assert svg.video.Footage.from_array(np.zeros((2, 3, 5, 3), np.uint8), fps=1).width == 5

    def test_from_images(self):
        frames = [svg.Image(np.full((2, 2, 3), value)) for value in (0.0, 1.0)]
        assert svg.video.Footage.from_array(frames, fps=1).frame(1).to_array(alpha=True)[0, 0, 0] == 1.0

    def test_bad_input(self):
        with pytest.raises(ValueError, match="at least one"):
            svg.video.Footage.from_array([], fps=1)
        with pytest.raises(ValueError, match="frame 1 is"):
            svg.video.Footage.from_array([np.zeros((2, 2)), np.zeros((3, 2))], fps=1)
        with pytest.raises(ValueError, match="fps"):
            svg.video.Footage.from_array(np.zeros((1, 2, 2)), fps=0)

    def test_slices_and_spans_are_views(self):
        ramp = _ramp()
        assert len(ramp[2:8]) == 6 and len(ramp[2:8][1:3]) == 2
        assert ramp[2:8][1].to_array(mode="rgba")[0, 0, 0] == ramp[3].to_array(mode="rgba")[0, 0, 0]
        assert [round(float(i.to_array(alpha=True)[0, 0, 0]) * 9) for i in ramp[::-3]] == [9, 6, 3, 0]
        assert ramp.trim(1.0, 1.4).duration == pytest.approx(0.4) and len(ramp.trim(5)) == 0
        assert ramp[2:4]._source is ramp._source

    def test_at_clamps(self):
        ramp = _ramp()
        assert ramp.frame(-1).to_array(mode="rgba")[0, 0, 0] == 0.0 and ramp.frame(100).to_array(mode="rgba")[0, 0, 0] == 1.0
        with pytest.raises(IndexError):
            ramp[10]

    def test_add_places_a_video_showing_the_first_frame(self):
        doc = svg.Document(10, 10)
        video = doc.add(_ramp())
        assert isinstance(video, svg.Video) and video.tag == "image" and video.parent is doc.root
        assert video.clone().footage is video.footage
        assert svg.Video(_ramp(), time=10).to_array(alpha=True)[0, 0, 0] == 1.0
        video.time = 1.0
        assert video.time == 1.0 and video.to_array(alpha=True)[0, 0, 0] == pytest.approx(5 / 9, abs=1 / 255)
        assert "data:image/png" in doc.to_string()

    def test_four_d_arrays_never_become_video(self):
        doc = svg.Document(10, 10)
        with pytest.raises((TypeError, ValueError)):
            doc.add(np.zeros((3, 4, 4, 3)))

    def test_missing_file(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            svg.video.Footage(tmp_path / "none.mp4")

    def test_gif_without_ffmpeg(self, tmp_path, bare):
        assert _ramp().save(tmp_path / "ramp.gif").read_bytes()[:6] == b"GIF89a"
        with pytest.raises(svg.errors.FFmpegNotFoundError):
            _ramp().save(tmp_path / "ramp.mp4")

    def test_repr_and_preview(self):
        assert repr(_ramp()) == "Footage(<array>, 6x4, 5 fps, 10 frames)"
        assert _ramp()._repr_svg_().startswith("<svg") and _ramp()._repr_html_() is None


@needs_ffmpeg
class TestFile:
    def test_metadata_and_length(self, clip):
        assert (clip.width, clip.height, clip.fps, len(clip), clip.duration) == (32, 24, 10, 10, 1.0)

    def test_frames_follow_the_animation(self, clip):
        assert _ball_x(clip[0]) < 8 and _ball_x(clip[-1]) > 20
        assert clip[3].shape == (24, 32) and clip.frame(0.5).tag == "image"

    def test_iteration_streams_every_frame(self, clip):
        frames = list(clip)
        assert len(frames) == 10 and frames[0].shape == (24, 32)
        assert [_ball_x(frame) for frame in frames[::3]] == [_ball_x(frame) for frame in clip[::3]]

    def test_views_match_single_frames(self, clip):
        assert [_ball_x(frame) for frame in clip.trim(0.5)] == [_ball_x(clip[index]) for index in range(5, 10)]
        assert [_ball_x(frame) for frame in clip[::-4]] == [_ball_x(clip[9]), _ball_x(clip[5]), _ball_x(clip[1])]

    def test_out_of_range(self, clip):
        with pytest.raises(IndexError):
            clip[10]

    def test_save_copies_a_whole_file_and_encodes_views(self, clip, tmp_path):
        copy = clip.save(tmp_path / "copy.mp4")
        assert copy.read_bytes() == clip.path.read_bytes()
        part = svg.video.Footage(clip.trim(0.5).save(tmp_path / "part.webm"))
        assert len(part) == 5 and part.width == 32
        assert clip[::2].save(tmp_path / "frames.png").name == "frames_%04d.png"
        assert len(list(tmp_path.glob("frames_*.png"))) == 5

    def test_transparent_webm_reads_back_transparent(self, tmp_path):
        frames = np.zeros((4, 6, 8, 4), np.uint8)
        frames[..., 0], frames[..., 3] = 200, 128
        path = svg.video.Footage.from_array(frames, fps=4).save(tmp_path / "clip.webm", encoder="ffmpeg")
        footage = svg.video.Footage(path, decoder="ffmpeg")
        assert abs(int(footage[0].to_array(alpha=True)[3, 3, 3] * 255) - 128) <= 12
        assert all(abs(int(frame.to_array(alpha=True)[3, 3, 3] * 255) - 128) <= 12 for frame in footage)

    def test_notebook_plays_the_file(self, clip):
        assert clip._repr_html_().startswith('<video src="data:video/mp4;base64,')
        assert clip[1:]._repr_html_() is None

    def test_video_from_a_path(self, clip):
        assert svg.Video(clip.path, time=0.9).width == 32
