import io

import numpy as np
import pytest
from PIL import Image

import svgwriter as svg


def _ink(doc: svg.Document, seconds: float) -> int:
    """Pixels with any paint in the frame at *seconds*."""
    frame = Image.open(io.BytesIO(doc.snapshot(seconds).export("png")))
    return int((np.asarray(frame.convert("RGBA"))[..., 3] > 0).sum())


def _starts(group: svg.Group) -> list[float]:
    """Begin times of the layers a per-part stagger put after the text, in document order."""
    return [float(str(layer.children[-1].get("begin")).rstrip("s")) for layer in group.children[1:]]


def test_stagger_by_letter_skips_spaces_and_keeps_the_text():
    group = svg.group()
    line = group.text("ab c", x=0, y=20)
    line.animate.stagger("fade_in", 0.25, by="letter", duration=0.5, begin=1)
    assert _starts(group) == [1, 1.25, 1.5]
    assert [layer.text_content for layer in group.children[1:]] == ["a", "b", "c"]  # each layer holds its part
    assert line.text_content == "ab c"


@pytest.mark.parametrize(("by", "count"), [("word", 3), ("letter", 11), ("line", 1)])
def test_stagger_counts_words_letters_and_lines(by, count):
    group = svg.group()
    group.text("one  two three", x=0, y=20).animate.stagger("appear", 0.1, by=by)
    assert len(group.children) == 1 + count
    assert _starts(group) == pytest.approx([0.1 * index for index in range(count)])


def test_stagger_by_line_follows_a_text_block():
    doc = svg.Document(120, 120)
    block = doc.add(svg.TextBlock("hello there world wide", width=60))
    block.animate.stagger("fade_in", 0.3, by="line", duration=0.2)
    shown = block.children[1:]
    assert len(shown) == 4
    assert doc.snapshot(0.1).to_string().count("hello") == 2  # the hidden text and the first line's layer
    assert svg.Document.from_string(doc.to_string()).to_string() == doc.to_string()


def test_stagger_runs_one_preset_per_letter_on_screen():
    doc = svg.Document(200, 40)
    doc.text("abc", x=0, y=30, font_size=20).animate.stagger("appear", 1, by="letter")
    ink = [_ink(doc, t) for t in (0.5, 1.5, 2.5)]
    assert 0 < ink[0] < ink[1] < ink[2]


def test_stagger_rejects_unknown_parts_and_shapes_without_text():
    with pytest.raises(ValueError, match="letter"):
        svg.text("a", x=0, y=0).animate.stagger("fade_in", by="glyph")
    with pytest.raises(TypeError, match="needs text"):
        svg.rect(0, 0, 1, 1).animate.stagger("fade_in", by="word")


def test_stagger_by_child_still_steps_through_children():
    row = svg.group(*[svg.rect(i * 10, 0, 5, 5) for i in range(3)])
    row.animate.stagger("appear", 0.5)
    assert [str(child.children[-1].get("begin")) for child in row] == ["0s", "0.5s", "1s"]


def test_typewriter_keeps_ranges_and_their_effects():
    group = svg.group()
    line = group.text("Hi cold", x=0, y=20)
    line[0:2].fill = "tomato"
    layer = line[3:7].effect("ice", animate=False)
    line.animate.typewriter(1.4)
    assert line.text_content == "Hi cold"
    assert line.children[0].get("fill") == "tomato"
    assert layer.get("filter") is not None and layer in group.children
    typed = [str(span.children[-1].get("begin")) for span in layer.iter()
             if span.children and getattr(span.children[-1], "tag", None) == "set"]
    assert typed == ["0.6s", "0.8s", "1s", "1.2s"]  # the effect layer types its own letters in turn


def test_typewriter_shows_one_more_character_each_turn():
    doc = svg.Document(200, 60)
    doc.text("abcd", x=0, y=20, font_size=20).animate.typewriter(1)
    ink = [_ink(doc, t) for t in (0.1, 0.3, 0.6, 0.9)]
    assert 0 < ink[0] < ink[1] < ink[2] < ink[3]


def test_typewriter_runs_the_texts_of_a_group_in_turn():
    group = svg.group()
    group.text("ab", x=0, y=10)
    group.text("cd", x=0, y=30)
    group.animate.typewriter(2)
    times = [str(node.get("begin")) for node in group.iter() if node.tag == "set"]
    assert sorted(times) == ["0.5s", "0s", "1.5s", "1s"]


def test_a_letter_keeps_its_accent():
    group = svg.group()
    group.text("ne\u0301e", x=0, y=20).animate.stagger("appear", 1, by="letter")
    assert len(group.children) == 1 + 3


def test_part_layers_grow_with_the_text_not_its_square():
    def size(count: int) -> int:
        doc = svg.Document(4000, 40)
        doc.text("ab " * (count // 2), x=0, y=20).animate.stagger("fade_in", 0.01, by="letter")
        return len(doc.to_string())

    assert size(800) / size(200) < 4.5


@pytest.mark.parametrize("by", ["letter", "word", "line"])
def test_staggered_text_ends_looking_like_the_text(by):
    def draw(stagger: bool) -> np.ndarray:
        doc = svg.Document(220, 90)
        block = doc.add(svg.TextBlock("Styled words wrap here", width=120, x=5, y=5))
        line = doc.text("Hi there", x=10, y=80, font_size=18, font_weight="bold", text_anchor="start")
        line[3:8].fill = "tomato"
        if stagger:
            block.animate.stagger("fade_in", 0.05, by=by, duration=0.1)
            line.animate.stagger("fade_in", 0.05, by=by, duration=0.1)
        return np.asarray(doc.snapshot(5).rasterize(scale=2, background="white"))

    difference = np.abs(draw(True) - draw(False))
    assert difference.mean() < 0.002
    assert np.percentile(difference, 99.9) < 0.15  # anti-aliasing where letters meet differs by font


def test_stagger_by_subpath_draws_a_path_piece_by_piece():
    doc = svg.Document(60, 40)
    word = doc.path("M5 10 L55 10 M5 30 L55 30", stroke="navy", stroke_width=4, id="word")
    word.animate.stagger("draw", 1, by="subpath", duration=0.5)
    assert word.get("visibility") == "hidden" and word.parent is doc.root  # still there, still "word"
    ink = [_ink(doc, t) for t in (0.25, 0.75, 1.25, 2)]
    assert 0 < ink[0] < ink[1] < ink[2] < ink[3]


def test_stagger_by_subpath_reaches_the_paths_of_a_group_and_library_shapes():
    group = svg.group(svg.path("M0 0 L1 0 M0 1 L1 1"), svg.paths.gear(10, teeth=6).to_path())
    gear_pieces = len(group.children[1].local_outline().subpaths())
    group.animate.stagger("fade_in", 0.1, by="subpath")
    assert len([node for node in group.iter() if node.tag == "path"]) == 2 + 2 + gear_pieces


@pytest.mark.parametrize(("element", "named"), [
    (svg.rect(0, 0, 1, 1), "<rect> staggers by 'child'"),
    (svg.path("M0 0 L1 1"), "<path> staggers by 'child' or 'subpath'"),
])
def test_stagger_names_what_an_element_staggers_by(element, named):
    with pytest.raises(TypeError, match=named):
        element.animate.stagger("fade_in", by="word")
