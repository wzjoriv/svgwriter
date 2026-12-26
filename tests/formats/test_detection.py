"""Formats recognize their own data: ``Format.recognizes``, ``vs.formats.detect`` and detection on open."""

from __future__ import annotations

import gzip
import warnings

import pytest

import vecscript as vs
from vecscript.errors import UnknownNameError

# Writer name -> the reader that reads its output back.
READER_OF = {"svg": "svg", "svgz": "svg", "sprite": "sprite", "html": "html", "pptx": "pptx", "docx": "docx", "xlsx": "xlsx",
             "dxf": "dxf", "hpgl": "hpgl", "gcode": "gcode", "fcm": "fcm", "tiff": "tiff", "png": "png", "jpeg": "jpeg",
             "webp": "webp", "bmp": "bmp", "gif": "gif", "pnm": "pnm", "ico": "ico", "icns": "icns",
             "excalidraw": "excalidraw", "drawio": "drawio", "geojson": "geojson", "wkt": "wkt", "pdf": "pdf", "tikz": "tikz", "eps": "eps"}
# Writer name -> the more general readers whose format its output also is, asked after its own reader.
ALSO_READ_BY = {"sprite": ["svg"]}
# Hand-written samples of the read-only formats.
SOURCES = {
    "dot": b"/* graph */\n// note\ndigraph G {\n  a -> b;\n}\n",
    "mermaid": b"%% a flow\nflowchart LR\n  A --> B\n",
    "plantuml": b"@startuml\nAlice -> Bob: hi\n@enduml\n",
    "d2": b"x -> y: hello\ny: {\n  shape: circle\n}\n",
    "markdown": b"# Title\n\nSome *text* and a list:\n\n- one\n",
    "pgm": b"P2\n# comment\n2 1\n255\n0 255\n",
    "mp4": b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2",
    "webm": b"\x1aE\xdf\xa3\x9fB\x86\x81\x01",
}
# Hand-written samples read by a format of another name.
SOURCE_READER = {"pgm": "pnm", "mp4": "video", "webm": "video"}


def _drawing() -> vs.Document:
    doc = vs.Document(20, 10)
    doc.add(vs.Rect(1, 1, 5, 5, fill="red"))
    return doc


@pytest.fixture(scope="module")
def samples() -> dict[str, tuple[str, bytes]]:
    """Every writer's output and every hand-written source, as (expected reader, bytes)."""
    found = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for writer, reader in READER_OF.items():
            out = _drawing().export(writer)
            found[writer] = (reader, out if isinstance(out, bytes) else out.encode())
    found.update({name: (SOURCE_READER.get(name, name), data) for name, data in SOURCES.items()})
    return found


def test_every_readable_format_recognizes_something() -> None:
    covered = set(READER_OF.values()) | {SOURCE_READER.get(name, name) for name in SOURCES}
    assert set(vs.formats.readers()) - covered == {"text"}


@pytest.mark.parametrize("name", [*READER_OF, *SOURCES])
def test_each_sample_is_recognized_by_exactly_its_reader(samples: dict[str, tuple[str, bytes]], name: str) -> None:
    reader, data = samples[name]
    hits = [found for found in vs.formats.readers() if vs.formats.get(found).recognizes(data)]
    assert sorted(hits) == sorted([reader, *ALSO_READ_BY.get(name, [])])
    assert all(vs.formats.get(reader).priority > vs.formats.get(other).priority for other in ALSO_READ_BY.get(name, []))
    assert vs.formats.detect(data).name == reader
    assert vs.formats.identify(data).name == reader


@pytest.mark.parametrize("writer", ["svg", "svgz", "sprite", "png", "pdf", "eps", "tikz", "excalidraw", "drawio", "dxf",
                                    "hpgl", "gcode", "fcm", "html", "pptx", "tiff", "ico", "pnm"])
def test_written_files_read_back_without_a_format(samples: dict[str, tuple[str, bytes]], writer: str) -> None:
    _, data = samples[writer]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        doc = vs.Document.from_string(data)
    assert isinstance(doc, vs.Document)


@pytest.mark.parametrize(("data", "name"), [
    (b"graph {a -- b}", "dot"),
    (b"strict digraph\n{ a }", "dot"),
    (b"graph TD\nA-->B", "mermaid"),
    (b"sequenceDiagram\nA->>B: hi", "mermaid"),
    (b"---\ntitle: x\n---\nflowchart TD\nA-->B", "mermaid"),
    (b"%%{init: {}}%%\ngraph LR\nA-->B", "mermaid"),
    (b"\xef\xbb\xbf<?xml version='1.0'?>\n<!-- c -->\n<!DOCTYPE svg PUBLIC 'x' 'y'>\n<svg/>", "svg"),
    (gzip.compress(b"<svg xmlns='http://www.w3.org/2000/svg'/>", mtime=0), "svg"),
    (b"<!DOCTYPE html><body><svg></svg></body>", "html"),
    (b"\\documentclass{standalone}\n\\usepackage{tikz}\n\\begin{document}\\end{document}", "tikz"),
    (b"%!PS-Adobe-3.0\n", "eps"),
    (b"junk\n%PDF-1.7", "pdf"),
    (b"999\nmade by hand\n0\nSECTION\n", "dxf"),
    (b"N10 G0 X0\n", "gcode"),
    (b"\x1b.(IN;SP1;", "hpgl"),
    (b"#VCM0100", "fcm"),
    (b"# note\nx -> y\n", "d2"),
])
def test_detect_variants(data: bytes, name: str) -> None:
    assert vs.formats.detect(data).name == name


@pytest.mark.parametrize("data", [b"", b"hello world\n", b"P1 is a code name", b"BM", b"\x00\x00\x01\x00",
                                  b'{"type": "other"}', b"PK\x03\x04broken", b"\x1f\x8bbroken", b"<rect/>",
                                  b"graph is a word", b"a b c"])
def test_no_false_positives(data: bytes) -> None:
    assert vs.formats.detect(data) is None


def test_priority_resolves_overlaps() -> None:
    # A D2 file opening with a comment also reads as a Markdown heading; D2 is asked first.
    data = b"# note\nx -> y\n"
    assert vs.formats.get("markdown").recognizes(data)
    assert vs.formats.get("d2").priority > vs.formats.get("markdown").priority
    assert vs.formats.detect(data).name == "d2"


def test_unknown_data_raises_with_suggestions() -> None:
    with pytest.raises(UnknownNameError, match="format='text'") as caught:
        vs.formats.identify(b"just some words")
    assert "pass format=" in str(caught.value) and "mermaid" in str(caught.value)
    with pytest.raises(UnknownNameError, match="binary"):
        vs.formats.identify(b"\x00\x01\x02")
    with pytest.raises(ValueError, match="cannot tell the format"):
        vs.Document.from_string("just some words")


def test_from_string_defaults() -> None:
    doc = vs.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg"><rect width="4" height="4"/></svg>')
    assert [element.tag for element in doc] == ["rect"]
    with pytest.raises(ValueError, match="not <svg>"):
        vs.Document.from_string("<rect/>")
    chart = vs.Document.from_string("flowchart LR\n  A --> B")
    assert len(chart.root.children) > 0
    text = vs.Document.from_string("plain words", "text")
    assert len(text.root.children) > 0


def test_plugin_format_is_detected() -> None:
    class Count(vs.formats.Format, name="count-detect", extensions=(".countd",), binary=False, priority=5):
        def recognizes(self, data: bytes) -> bool:
            return data.startswith(b"COUNT:")

        def read(self, data: bytes, **options: object) -> vs.Document:
            return vs.Document(int(data.split(b":")[1]), 1)

    try:
        assert vs.formats.detect(b"COUNT:7").name == "count-detect"
        assert vs.Document.from_string(b"COUNT:7").root.get("width") == 7
    finally:
        vs.registry.format.unregister("count-detect")


def test_open_without_extension(tmp_path) -> None:
    path = _drawing().save(tmp_path / "a.pdf").rename(tmp_path / "drawing")
    assert vs.Document.open(path).root.get("width") == pytest.approx(20)
    assert len(vs.Document.open_all(path)) == 1


def test_open_with_unknown_extension(tmp_path) -> None:
    path = _drawing().save(tmp_path / "a.svg").rename(tmp_path / "drawing.bak")
    assert len(vs.Document.open(path)) == 1


def test_open_with_wrong_extension_warns_and_reads_content(tmp_path) -> None:
    path = _drawing().save(tmp_path / "a.png").rename(tmp_path / "drawing.svg")
    with pytest.warns(UserWarning, match="svg extension but holds png data"):
        doc = vs.Document.open(path)
    assert doc.root.find("image") is not None or any(element.tag == "image" for element in doc)
    with pytest.warns(UserWarning, match="holds pdf"):
        pages = vs.Document.open_all(vs.Document.save_all([_drawing(), _drawing()], tmp_path / "b.pdf")
                                      .rename(tmp_path / "b.eps"))
    assert len(pages) == 2


def test_explicit_format_skips_detection(tmp_path) -> None:
    path = _drawing().save(tmp_path / "a.svg").rename(tmp_path / "drawing.txt")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        doc = vs.Document.open(path, format="text")
    assert doc is not None


def test_matching_extension_does_not_warn(tmp_path) -> None:
    path = _drawing().save(tmp_path / "a.svg")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        vs.Document.open(path)


def test_unrecognized_file_without_extension_raises(tmp_path) -> None:
    path = tmp_path / "notes"
    path.write_bytes(b"nothing to see")
    with pytest.raises(UnknownNameError, match="cannot tell the format"):
        vs.Document.open(path)


@pytest.mark.parametrize("name", sorted(set(READER_OF.values()) - {"wkt"} | {"video", "markdown", "text"}))
def test_each_format_is_found_by_its_mime_type(name: str) -> None:
    fmt = vs.formats.get(name)
    assert fmt.mime is not None and fmt.mimes[0] == fmt.mime
    assert all(vs.formats.get(mime=each) is fmt for each in fmt.mimes)
    assert vs.formats.get(mime=fmt.mime.upper() + "; charset=utf-8") is fmt


def test_mime_lookup_names_close_types_and_wants_one_key() -> None:
    assert vs.formats.find(mime="image/x-unknown") is None
    with pytest.raises(UnknownNameError, match="image/png"):
        vs.formats.get(mime="image/pnh")
    with pytest.raises(TypeError, match="not both"):
        vs.formats.get("png", mime="image/png")
    with pytest.raises(ValueError, match="type/subtype"):
        type("Bad", (vs.formats.Format,), {}, name="_bad_mime", mime="png")


def test_detect_weighs_content_then_mime_then_extension(samples: dict[str, tuple[str, bytes]]) -> None:
    png = samples["png"][1]
    assert _name(vs.formats.detect(png, name="a.svg", mime="image/jpeg")) == "png"
    assert _name(vs.formats.detect(b"plain words", mime="text/markdown", name="a.txt")) == "markdown"
    assert _name(vs.formats.detect(b"plain words", name="notes.md")) == "markdown"
    assert _name(vs.formats.detect(b"plain words", mime="application/x-unknown", name="notes.md")) == "markdown"


def test_a_sprite_is_told_from_plain_svg_by_its_content_before_any_mime_or_name(samples: dict[str, tuple[str, bytes]]) -> None:
    sheet, drawing = samples["sprite"][1], samples["svg"][1]
    sprite_mime = vs.formats.get("sprite").mime
    assert _name(vs.formats.detect(sheet, mime="image/svg+xml", name="icons.svg")) == "sprite"
    assert _name(vs.formats.detect(drawing, mime=sprite_mime, name="icons.sprite.svg")) == "svg"
    assert vs.formats.get(mime=sprite_mime) is vs.formats.get("sprite")
    assert vs.formats.get(mime="image/svg+xml") is vs.formats.get("svg")


def _name(found: vs.formats.Format | None) -> str:
    assert found is not None, "nothing recognized"
    return found.name


def test_identify_weighs_the_hints_detect_does() -> None:
    assert vs.formats.identify(b"plain words", name="notes.md").name == "markdown"
    assert vs.formats.identify(b"plain words", mime="text/plain").name == "text"
