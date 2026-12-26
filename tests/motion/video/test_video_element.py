import inspect
import shutil
import zipfile

import numpy as np
import pytest

import vecscript as vs
from vecscript.motion.video._animation import animation_duration

needs_ffmpeg = pytest.mark.ffmpeg
RED = vs.elements.FeColorMatrix(type="matrix", values="0 0 0 0 1  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0")


def _ramp(count: int = 12, fps: float = 6) -> np.ndarray:
    return np.linspace(0, 1, count)[:, None, None, None] * np.ones((count, 16, 32, 3))


def _level(image: vs.Image) -> float:
    return round(float(image.to_array(alpha=True)[8, 16, 1]), 1)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    path = tmp_path_factory.mktemp("clips")
    if shutil.which("ffmpeg") is not None:
        vs.video.Footage.from_array(_ramp(), fps=6).save(path / "ramp.mp4")
    return path


class TestArrays:
    def test_plays_with_the_document(self):
        doc = vs.Document(32, 16)
        video = doc.video(vs.video.Footage.from_array(_ramp(), fps=6), start=0.5)
        assert video.time == 0.5 and _level(video) == 0.3
        assert _level(doc.snapshot(1.0).root.find(vs.Video)) == 0.8
        assert video.time == 0.5

    def test_holds_or_loops_at_the_end(self):
        footage = vs.video.Footage.from_array(_ramp(), fps=6)
        held, looped = vs.Document(32, 16), vs.Document(32, 16)
        held.video(footage)
        looped.video(footage, loop=True)
        assert _level(held.snapshot(2.5).root.find(vs.Video)) == 1.0
        assert _level(looped.snapshot(2.5).root.find(vs.Video)) == 0.3

    def test_paused_video_shows_its_time(self):
        doc = vs.Document(32, 16)
        video = doc.video(vs.video.Footage.from_array(_ramp(), fps=6), autoplay=False, time=1.0)
        assert _level(doc.snapshot(0.0).root.find(vs.Video)) == 0.5
        video.time = 0
        assert _level(doc.snapshot(1.5).root.find(vs.Video)) == 0.0

    def test_without_a_file_writes_the_poster(self):
        doc = vs.Document(32, 16)
        doc.video(vs.video.Footage.from_array(_ramp(), fps=6))
        text = doc.to_string()
        assert "<image" in text and "foreignObject" not in text

    def test_duration_counts_playing_videos(self):
        doc = vs.Document(32, 16)
        footage = vs.video.Footage.from_array(_ramp(), fps=6)
        doc.video(footage, start=0.5)
        assert animation_duration(doc) == pytest.approx(1.5)
        doc.video(footage, loop=True)
        doc.video(footage, autoplay=False)
        assert animation_duration(doc) == pytest.approx(1.5)

    def test_signature_is_typed(self):
        parameters = inspect.signature(vs.Video).parameters
        assert {"start", "time", "controls", "autoplay", "loop", "muted", "filter", "opacity"} <= set(parameters)
        assert all(p.annotation is not inspect.Parameter.empty for p in parameters.values())
        assert list(inspect.signature(vs.Document.video).parameters)[:3] == ["self", "source", "x"]

    def test_src_sets_the_address_browsers_play(self):
        footage = vs.video.Footage.from_array(_ramp(4), fps=2)
        doc = vs.Document(32, 16)
        made = vs.Video(footage, src="https://example.com/a.mp4")
        added = doc.video(footage, src="https://example.com/b.mp4")
        assert made.src == "https://example.com/a.mp4" and added.src == "https://example.com/b.mp4"
        assert 'src="https://example.com/b.mp4' in doc.to_string()
        later = vs.Video(footage)
        later.src = "https://example.com/c.mp4"
        assert later.src == "https://example.com/c.mp4"


@needs_ffmpeg
class TestFiles:
    def test_markup(self, folder, monkeypatch):
        monkeypatch.chdir(folder)
        doc = vs.Document(64, 32)
        doc.video("ramp.mp4", 4, 4, controls=True, start=0.5, opacity=0.5)
        text = doc.to_string()
        assert 'vecscript:video="ramp.mp4"' in text and 'vecscript:start="0.5"' in text
        assert '<video xmlns="http://www.w3.org/1999/xhtml" src="ramp.mp4#t=0.5" controls="controls"' in text
        assert "</video>" in text and '<g vecscript:video' in text and 'opacity="0.5"' in text.split("<image")[0]
        plain = doc.to_string(plain=True)
        assert "foreignObject" not in plain and "vecscript" not in plain and "<image" in plain

    def test_reopens_with_a_relative_path(self, folder, monkeypatch, tmp_path):
        monkeypatch.chdir(folder)
        doc = vs.Document(64, 32)
        doc.video(vs.video.Footage("ramp.mp4")[3:9], 4, 4, loop=True, time=0.2)
        doc.save(folder / "saved.svg")
        monkeypatch.chdir(tmp_path)
        video = vs.Document.open(folder / "saved.svg").root.find(vs.Video)
        assert isinstance(video, vs.Video) and video.loop and not video.controls and video.time == 0.2
        assert video.src == "ramp.mp4#t=0.5,1.5" and len(video.footage) == 6
        assert 'vecscript:video="ramp.mp4#t=0.5,1.5"' in video.root.to_string()

    def test_missing_file_keeps_the_poster(self, folder):
        doc = vs.Document(64, 32)
        doc.video(folder / "ramp.mp4", 4, 4)
        text = doc.to_string().replace((folder / "ramp.mp4").as_uri(), "gone.mp4")
        reopened = vs.Document.from_string(text)
        assert isinstance(reopened.root.find(vs.Video), vs.Video)
        with pytest.warns(UserWarning, match="poster"):
            frame = reopened.snapshot(0.5)
        assert frame.root.find(vs.Image) is not None

    def test_video_output_plays_through_the_filter(self, folder):
        doc = vs.Document(32, 16)
        doc.video(folder / "ramp.mp4", filter=doc.filter(RED))
        frames = list(doc.to_video(fps=6, cache=False))
        assert len(frames) == 12
        assert all(frame.to_array(alpha=True)[8, 16, 0] > 0.95 for frame in frames)
        assert frames[0].to_array(mode="rgba")[8, 16, 1] < 0.1 < 0.9 < frames[-1].to_array(mode="rgba")[8, 16, 1]

    def test_pptx_embeds_the_movie(self, folder, tmp_path):
        pytest.importorskip("pptx")
        doc = vs.Document(64, 32)
        doc.video(folder / "ramp.mp4", 4, 4)
        doc.save(tmp_path / "deck.pptx")
        names = zipfile.ZipFile(tmp_path / "deck.pptx").namelist()
        assert any(name.endswith(".mp4") for name in names) and any(name.endswith(".png") for name in names)

    def test_html_holds_a_live_video(self, folder):
        doc = vs.Document(64, 32)
        doc.video(folder / "ramp.mp4", 4, 4, controls=True)
        page = doc.export("html")
        assert "<video" in page and 'controls="controls"' in page

    def test_frames_in_order_share_one_decode(self, folder, monkeypatch):
        footage = vs.video.Footage(folder / "ramp.mp4")
        source = footage._source.opened()
        calls = []
        decode = source._decode
        monkeypatch.setattr(source, "_decode", lambda index: calls.append(index) or decode(index))
        levels = [round(float(footage[index].to_array(alpha=True)[8, 16, 1]), 2) for index in (0, 1, 1, 2, 3, 7)]
        source.close()
        assert calls == [0, 7] and levels == sorted(levels)

    def test_plain_parse_keeps_the_group(self, folder):
        doc = vs.Document(64, 32)
        doc.video(folder / "ramp.mp4", 4, 4)
        root = vs.io.parse(doc.to_string(), plain=True)
        assert root.find(vs.Video) is None and root.find(vs.Image) is not None


def test_src_without_footage_says_what_to_pass() -> None:
    with pytest.raises(TypeError, match=r"needs the footage first: vs\.Video\('talk\.mp4'\)"):
        vs.Video(src="talk.mp4")
    with pytest.raises(TypeError, match="needs the footage first"):
        vs.Video()
