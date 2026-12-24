"""svg.clipboard against an in-memory clipboard: copying, pasting, conversion and the format registry."""

import asyncio
import io
import json
import os
import subprocess
import sys
import zipfile

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.errors import ClipboardError, UnknownNameError
from svgwriter.tools.clipboard import _backends
from svgwriter.tools.clipboard._backends import MemoryBackend, using
from svgwriter.tools.clipboard._backends._linux import LinuxBackend
from svgwriter.tools.clipboard._backends._windows import (
    dib_from_png,
    html_fragment,
    html_from_fragment,
    png_from_dib,
)


class CountingBackend(MemoryBackend):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.reads = []

    def read(self, name):
        self.reads.append(name)
        return super().read(name)


@pytest.fixture
def board():
    with using(CountingBackend()) as backend:
        yield backend


def _drawing():
    doc = svg.Document(40, 20)
    doc.rect(0, 0, 40, 20, fill="gold")
    return doc


def _png(height=3, width=5):
    return svg.Image(np.full((height, width, 3), 0.5)).encode()


def test_copy_writes_every_fitting_format_richest_first(board):
    pytest.importorskip("pptx")
    written = svg.clipboard.copy(_drawing())
    assert written == ["image/svg+xml", "application/x-office-drawing", "image/png", "text/html", "text/plain"]
    assert list(board.data) == ["image/svg+xml", "Art::GVML ClipFormat", "PNG", "CF_DIBV5", "HTML Format",
                                "CF_UNICODETEXT"]
    assert board.data["PNG"] == board.data["CF_DIBV5"]  # the Windows backend encodes the bitmap, not copy
    assert board.data["CF_UNICODETEXT"].startswith(b"<?xml")


def test_copy_skips_formats_whose_extra_is_missing(board):
    from svgwriter.tools.clipboard import _builtin

    def missing(document):
        raise ImportError("no python-pptx")

    entry = svg.clipboard.known.get(_builtin.OFFICE_MIME)
    patched = svg.clipboard.ClipboardFormat(entry.mime, windows=entry.windows, linux=(), write=missing,
                                            rank=entry.rank, platforms=("windows",))
    svg.registry.clipboard_format.register(patched, replace=True)
    try:
        assert _builtin.OFFICE_MIME not in svg.clipboard.copy(_drawing())
        with pytest.raises(ImportError):
            svg.clipboard.copy(_drawing(), formats=[_builtin.OFFICE_MIME])
    finally:
        svg.registry.clipboard_format.unregister(entry.mime)


def test_copy_text_writes_text_only(board):
    assert svg.clipboard.copy("hello") == ["text/plain"]
    assert board.data == {"CF_UNICODETEXT": b"hello"}


def test_copy_chosen_formats_in_rank_order(board):
    assert svg.clipboard.copy(_drawing(), formats=["text/plain", "image/png"]) == ["image/png", "text/plain"]


def test_copy_unknown_format_suggests_names(board):
    with pytest.raises(UnknownNameError, match="image/png"):
        svg.clipboard.copy(_drawing(), formats=["image/pgn"])


def test_copy_named_format_that_does_not_fit_raises(board):
    with pytest.raises(ClipboardError, match="image/png does not fit str"):
        svg.clipboard.copy("words", formats=["image/png"])


def test_copy_format_not_written_on_this_platform_raises():
    with using(MemoryBackend("linux")), pytest.raises(ClipboardError,
                                                      match="application/x-office-drawing can't be written on linux"):
        svg.clipboard.copy(_drawing(), formats=["application/x-office-drawing"])


def test_named_formats_go_on_where_they_are_not_copied_by_default(board):
    assert "application/pdf" not in svg.clipboard.copy(_drawing())
    assert svg.clipboard.copy(_drawing(), formats=["application/pdf"]) == ["application/pdf"]
    assert board.data["PDF"].startswith(b"%PDF")


def test_copy_on_macos_uses_type_identifiers_and_pdf():
    backend = MemoryBackend("macos")
    with using(backend):
        written = svg.clipboard.copy(_drawing())
    assert written == ["image/svg+xml", "application/pdf", "image/png", "text/html", "text/plain"]
    assert list(backend.data) == ["public.svg-image", "com.adobe.pdf", "public.png", "public.html",
                                  "public.utf8-plain-text"]
    assert backend.data["com.adobe.pdf"].startswith(b"%PDF")


def test_copy_on_a_single_format_clipboard_writes_the_richest():
    backend = MemoryBackend("linux", single=True)
    with using(backend):
        assert svg.clipboard.copy(_drawing()) == ["image/svg+xml"]
        assert svg.clipboard.copy("hi") == ["text/plain"]
    assert backend.data == {"text/plain;charset=utf-8": b"hi"}


def test_copy_elements_images_and_lists(board):
    svg.clipboard.copy([svg.circle(5, 5, 5), svg.rect(20, 0, 5, 5)], formats=["image/svg+xml"])
    doc = svg.clipboard.paste().to(svg.Document)
    assert doc.root.width == 25
    picture = svg.Image(np.zeros((4, 6, 3)))
    svg.clipboard.copy(picture, formats=["image/png"])
    assert svg.clipboard.paste().to(svg.Image).shape == (4, 6)


def test_paste_maps_system_names_to_mime_types_and_keeps_unknown_ones(board):
    board.data = {"Chromium internal": b"x", "CF_UNICODETEXT": b"hi", "PNG": _png(), "CF_DIBV5": b"dib"}
    clip = svg.clipboard.paste()
    assert list(clip) == ["image/png", "text/plain", "Chromium internal"]
    assert clip.formats[0] == svg.clipboard.ClipItem("image/png", "PNG", len(_png()))
    assert clip["Chromium internal"] == b"x"
    assert repr(clip) == "Clip(image/png, text/plain, Chromium internal)"


def test_paste_prefers_the_formats_first_name(board):
    board.data = {"CF_DIBV5": b"dib", "PNG": _png()}
    assert svg.clipboard.paste().formats[0].name == "PNG"


def test_paste_reads_lazily_and_once(board):
    board.data = {"CF_UNICODETEXT": b"hi", "PNG": _png()}
    clip = svg.clipboard.paste()
    assert board.reads == [] and len(clip) == 2 and "text/plain" in clip
    assert clip["text/plain"] == b"hi" and clip["text/plain"] == b"hi"
    assert board.reads == ["CF_UNICODETEXT"]
    assert clip.as_dict() == {"image/png": len(_png()), "text/plain": 2}


def test_paste_async_gives_what_paste_gives(board):
    board.data = {"Chromium internal": b"x", "CF_UNICODETEXT": b"hi", "PNG": _png()}
    clip = asyncio.run(svg.clipboard.paste_async())
    assert list(clip) == list(svg.clipboard.paste()) == ["image/png", "text/plain", "Chromium internal"]
    assert board.reads == [] and clip.to(str) == "hi"


def test_paste_async_inside_a_running_event_loop(board):
    board.data = {"CF_UNICODETEXT": b"hi"}

    async def main():
        return (await svg.clipboard.paste_async())["text/plain"]

    assert asyncio.run(main()) == b"hi"


def test_empty_clipboard_pastes_an_empty_clip(board):
    clip = svg.clipboard.paste()
    assert not clip and clip.formats == [] and clip.as_dict() == {}
    with pytest.raises(KeyError, match="on offer: nothing"):
        clip["text/plain"]


def test_missing_format_lists_what_is_on_offer(board):
    svg.clipboard.copy("hi")
    with pytest.raises(KeyError, match="'image/png' is not on the clipboard; on offer: text/plain"):
        svg.clipboard.paste()["image/png"]


def test_reading_after_the_clipboard_changed_raises(board):
    svg.clipboard.copy("one")
    clip = svg.clipboard.paste()
    svg.clipboard.copy("two")
    with pytest.raises(ClipboardError, match="changed since paste"):
        clip["text/plain"]


def test_clear_empties_the_clipboard(board):
    svg.clipboard.copy("hi")
    svg.clipboard.clear()
    assert len(svg.clipboard.paste()) == 0


def test_to_uses_the_richest_format_that_converts(board):
    svg.clipboard.copy(_drawing(), formats=["image/svg+xml", "image/png", "text/plain"])
    clip = svg.clipboard.paste()
    assert isinstance(clip.to(svg.Document), svg.Document)
    assert board.reads == ["image/svg+xml"]
    assert clip.to(svg.Image).shape == (20, 40)
    assert clip.to(str).startswith("<?xml")


def test_to_with_mime_converts_that_format(board):
    svg.clipboard.copy(_drawing(), formats=["image/svg+xml", "image/png"])
    doc = svg.clipboard.paste().to(svg.Document, mime="image/png")
    assert doc.root.find(svg.Image) is not None


def test_to_falls_back_when_a_format_fails(board):
    board.data = {"image/svg+xml": b"not svg at all", "PNG": _png()}
    doc = svg.clipboard.paste().to(svg.Document)
    assert doc.root.find(svg.Image) is not None


def test_to_accepts_a_base_class(board):
    board.data = {"PNG": _png()}
    assert isinstance(svg.clipboard.paste().to(svg.Element), svg.Image)


def test_to_error_lists_each_format_and_what_it_becomes(board):
    board.data = {"CF_UNICODETEXT": b"hi", "Private": b"x"}
    with pytest.raises(ClipboardError, match=r"becomes Image.*text/plain -> Document, str; Private -> raw bytes only"):
        svg.clipboard.paste().to(svg.Image)


def test_pasted_bitmaps_decode_from_every_picture_format(board):
    jpeg = svg.Image(np.full((3, 5, 3), 0.5)).encode("jpeg")
    board.data = {"JFIF": jpeg}
    assert svg.clipboard.paste().to(svg.Image).shape == (3, 5)


def test_registered_format_round_trips(board):
    entry = svg.registry.clipboard_format("application/x-test-note", write=lambda s: b"note" if isinstance(s, str) else None,
                                          read=bytes.decode, rank=50)
    try:
        assert entry.names("windows") == ("application/x-test-note",) and entry.names("macos") == ()
        assert svg.clipboard.copy("hi") == ["application/x-test-note", "text/plain"]
        assert svg.clipboard.paste().to(str) == "note"
        with pytest.raises(ValueError, match="already registered"):
            svg.registry.clipboard_format("application/x-test-note")
    finally:
        svg.registry.clipboard_format.unregister("application/x-test-note")
    assert "application/x-test-note" not in svg.clipboard.known


def test_format_checks_its_mime_type_and_platforms():
    with pytest.raises(ValueError, match="MIME type"):
        svg.clipboard.ClipboardFormat("PNG")
    with pytest.raises(ValueError, match="unknown platform 'amiga'"):
        svg.clipboard.ClipboardFormat("image/x-test", platforms=("amiga",))  # type: ignore[arg-type]


def test_registry_rejects_other_objects():
    with pytest.raises(TypeError, match="ClipboardFormat"):
        svg.registry.clipboard_format.register(object(), name="image/x-test")  # type: ignore[arg-type]


def test_known_formats_are_ranked():
    ranked = svg.registry.clipboard_format.ranked()
    copied = [entry.mime for entry in ranked if entry.platforms != ()]
    assert ranked[0].mime == "image/svg+xml" and copied[-1] == "text/plain"
    assert svg.registry.clipboard_format.group == "svgwriter.clipboard_format"
    assert "image/tiff" in svg.clipboard.known and not svg.clipboard.known.get("image/tiff").offered_on("macos")


def test_clipboard_module_is_lazy():
    code = ("import sys, svgwriter as svg; "
            "assert not any(m.startswith('svgwriter.tools.clipboard._') for m in sys.modules); "
            "svg.clipboard.known; assert 'svgwriter.tools.clipboard._format' in sys.modules")
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0


def test_clip_preview_shows_a_table_and_a_thumbnail(board):
    svg.clipboard.copy(_drawing(), formats=["image/svg+xml", "text/plain"])
    markup = svg.clipboard.paste()._repr_svg_() or ""
    assert "image/svg+xml" in markup and "CF_UNICODETEXT" in markup and "gold" in markup


@pytest.mark.parametrize("item", [svg.clipboard.ClipItem("image/png", "PNG", 2048),
                                  svg.clipboard.known.get("image/png"), svg.registry.clipboard_format,
                                  svg.clipboard.known])
def test_previews(item):
    assert "image/png" in item._repr_svg_()


def test_headless_raises_without_waiting(monkeypatch):
    monkeypatch.setenv("SVGWRITER_HEADLESS", "1")
    for call in (svg.clipboard.paste, svg.clipboard.clear, lambda: svg.clipboard.copy("x"),
                 lambda: asyncio.run(svg.clipboard.paste_async())):
        with pytest.raises(ClipboardError, match="no display"):
            call()


def test_linux_without_a_clipboard_program_names_what_to_install(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: None)
    monkeypatch.setenv("DISPLAY", ":0")
    with pytest.raises(ClipboardError, match="wl-clipboard.*xclip"):
        LinuxBackend()


def test_linux_backend_drives_xclip(monkeypatch):
    calls = []

    def run_tree(command, *, timeout, input=None):
        calls.append(command)
        out = b"TARGETS\nimage/png\nUTF8_STRING\n" if "TARGETS" in command else b"data"
        return subprocess.CompletedProcess(command, 0, out, b"")

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["stdout"] is subprocess.DEVNULL  # xclip stays behind to serve; never wait on its pipes
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr("svgwriter.tools.clipboard._backends._linux.run_tree", run_tree)
    monkeypatch.setattr(subprocess, "run", run)
    backend = LinuxBackend(("xclip",))
    assert backend.names() == ["TARGETS", "image/png", "UTF8_STRING"]
    assert backend.read("image/png") == b"data"
    assert backend.write([("image/svg+xml", b"<svg/>"), ("text/plain", b"x")]) == ["image/svg+xml"]
    assert calls[-1] == ["xclip", "-selection", "clipboard", "-t", "image/svg+xml", "-i"]
    with using(backend):
        clip = svg.clipboard.paste()
    assert list(clip) == ["image/png", "text/plain", "TARGETS"]


def test_linux_backend_drives_wl_clipboard(monkeypatch):
    calls = []
    monkeypatch.setattr("svgwriter.tools.clipboard._backends._linux.run_tree",
                        lambda command, *, timeout, input=None: calls.append(command)
                        or subprocess.CompletedProcess(command, 0, b"text/plain\n", b""))
    backend = LinuxBackend(("wl-copy", "wl-paste"))
    assert backend.names() == ["text/plain"]
    assert calls == [["wl-paste", "--list-types"]]


def test_backend_override_is_scoped():
    fake = MemoryBackend()
    with using(fake):
        assert _backends.current() is fake
    assert fake not in _backends._override


def test_html_fragment_offsets_point_at_the_fragment():
    data = html_fragment("<p>héllo</p>".encode())
    header = dict(line.split(":", 1) for line in data.decode().split("\r\n")[1:5])
    assert data[int(header["StartFragment"]):int(header["EndFragment"])] == "<p>héllo</p>".encode()
    assert html_from_fragment(data) == "<p>héllo</p>".encode()
    assert html_from_fragment(b"<b>plain</b>") == b"<b>plain</b>"


def test_dib_round_trip_keeps_pixels_and_alpha():
    rgba = np.zeros((3, 4, 4))
    rgba[0, 0] = (1, 0, 0, 1)
    rgba[2, 3] = (0, 0, 1, 0.5)
    png = svg.Image(rgba[..., :3], alpha=rgba[..., 3]).encode()
    back = svg.Image._decoded(png_from_dib(dib_from_png(png))).to_array(alpha=True)
    assert back.shape == (3, 4, 4)
    assert np.allclose(back[0, 0], (1, 0, 0, 1)) and np.isclose(back[2, 3, 3], 0.5, atol=0.01)


def test_plain_24_bit_dib_decodes():
    import struct

    width, height = 2, 2
    row = bytes([0, 0, 255] * width) + b"\x00\x00"  # red pixels, rows padded to four bytes
    header = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 24, 0, len(row) * height, 0, 0, 0, 0)
    pixels = svg.Image._decoded(png_from_dib(header + row * height)).to_array(alpha=True)
    assert np.allclose(pixels[..., 0], 1) and np.allclose(pixels[..., 3], 1)


def test_office_drawing_data_is_a_locked_canvas_package():
    pytest.importorskip("pptx")
    from svgwriter.tools.clipboard._gvml import gvml

    doc = _drawing()
    doc.text("Hi", x=4, y=14)
    doc.add(svg.Image(np.zeros((2, 2, 3)), x=30, y=2, width=8, height=8))
    package = zipfile.ZipFile(io.BytesIO(gvml(doc)))
    names = package.namelist()
    assert {"[Content_Types].xml", "_rels/.rels", "clipboard/drawings/drawing1.xml",
            "clipboard/drawings/_rels/drawing1.xml.rels", "clipboard/theme/theme1.xml"} <= set(names)
    assert any(name.startswith("clipboard/media/") for name in names)
    drawing = package.read("clipboard/drawings/drawing1.xml").decode()
    assert "<lc:lockedCanvas" in drawing and "<a:sp>" in drawing and "<a:pic" in drawing
    assert "<a:txSp><a:txBody>" in drawing and "Hi" in drawing
    assert "presentationml" not in drawing and "<p:" not in drawing
    rels = package.read("clipboard/drawings/_rels/drawing1.xml.rels").decode()
    assert "../media/" in rels and "../theme/theme1.xml" in rels
    assert "Extension=\"png\"" in package.read("[Content_Types].xml").decode()


def _saved_windows_clipboard():
    """The raw memory formats on the Windows clipboard, to put back after the test."""
    import ctypes

    from svgwriter.tools.clipboard._backends._windows import WindowsBackend, _Open
    from svgwriter.tools.clipboard._constants import HANDLE_FORMATS

    backend = WindowsBackend()
    items = []
    with _Open(backend.user32):
        number = backend.user32.EnumClipboardFormats(0)
        while number:
            if number not in HANDLE_FORMATS and number not in (1, 7, 16):  # synthesized text and locale
                handle = backend.user32.GetClipboardData(number)
                pointer = backend.kernel32.GlobalLock(handle) if handle else None
                if pointer:
                    items.append((number, ctypes.string_at(pointer, backend.kernel32.GlobalSize(handle))))
                    backend.kernel32.GlobalUnlock(handle)
            number = backend.user32.EnumClipboardFormats(number)
    return backend, items


def _restore_windows_clipboard(backend, items):
    import ctypes

    from svgwriter.tools.clipboard._backends._windows import GMEM_MOVEABLE, _Open

    with _Open(backend.user32):
        backend.user32.EmptyClipboard()
        for number, data in items:
            handle = backend.kernel32.GlobalAlloc(GMEM_MOVEABLE, max(len(data), 1))
            pointer = backend.kernel32.GlobalLock(handle)
            ctypes.memmove(pointer, data, len(data))
            backend.kernel32.GlobalUnlock(handle)
            backend.user32.SetClipboardData(number, handle)


REAL_WINDOWS = sys.platform == "win32" and not os.environ.get("SVGWRITER_HEADLESS")
"""Read at import, before the suite's fixtures mark every test headless."""


@pytest.mark.xdist_group("clipboard")
@pytest.mark.skipif(not REAL_WINDOWS, reason="the real Windows clipboard; not with SVGWRITER_HEADLESS")
def test_real_windows_round_trip(monkeypatch):
    monkeypatch.delenv("SVGWRITER_HEADLESS")
    backend, saved = _saved_windows_clipboard()
    try:
        doc = _drawing()
        svg.clipboard.copy(doc, formats=["image/svg+xml", "image/png", "text/html", "text/plain"])
        clip = svg.clipboard.paste()
        assert list(clip)[:4] == ["image/svg+xml", "image/png", "text/html", "text/plain"]
        assert clip.to(svg.Document).root.width == 40
        assert clip.to(svg.Image).shape == (20, 40)
        assert clip.to(svg.Image, mime="image/png").shape == (20, 40)
        assert clip.to(str) == doc.to_string()
        assert clip["text/html"].startswith(b"<img src=\"data:image/png;base64,")
        svg.clipboard.copy("héllo wörld")
        assert svg.clipboard.paste().to(str) == "héllo wörld"
        svg.clipboard.clear()
        assert len(svg.clipboard.paste()) == 0
    finally:
        _restore_windows_clipboard(backend, saved)


EXCALIDRAW = "application/vnd.excalidraw.clipboard+json"
DRAWIO = "application/vnd.jgraph.mxfile"


def test_app_formats_are_written_only_when_named(board):
    pytest.importorskip("pptx")
    written = svg.clipboard.copy(_drawing())
    assert EXCALIDRAW not in written and DRAWIO not in written and "image/x-inkscape-svg" not in written
    assert board.data["CF_UNICODETEXT"].startswith(b"<?xml")


def test_excalidraw_copy_is_its_clipboard_json_in_the_text_slot(board):
    assert svg.clipboard.copy(_drawing(), formats=[EXCALIDRAW]) == [EXCALIDRAW]
    payload = json.loads(board.data["CF_UNICODETEXT"])
    assert payload["type"] == "excalidraw/clipboard" and payload["elements"][0]["backgroundColor"] == "#ffd700"
    clip = svg.clipboard.paste()
    assert list(clip) == ["text/plain"] and clip.to(svg.Document)[0].tag == "rect"


def test_drawio_copy_is_its_url_encoded_model_in_the_text_slot(board):
    assert svg.clipboard.copy(_drawing(), formats=[DRAWIO]) == [DRAWIO]
    assert board.data["CF_UNICODETEXT"].startswith(b"%3CmxGraphModel%3E%3Croot%3E")
    assert svg.clipboard.paste().to(svg.Document)[0].tag == "rect"


def test_formats_sharing_a_slot_cannot_be_copied_together(board):
    with pytest.raises(ClipboardError, match="both travel as 'CF_UNICODETEXT'"):
        svg.clipboard.copy(_drawing(), formats=[EXCALIDRAW, "text/plain"])


def test_pasted_text_stays_text_even_when_app_formats_share_its_slot(board):
    svg.clipboard.copy("hello")
    clip = svg.clipboard.paste()
    assert list(clip) == ["text/plain"] and clip.to(str) == "hello"


def test_inkscape_svg_pastes_and_copies_on_request():
    with using(MemoryBackend("linux")) as backend:
        backend.write([("image/x-inkscape-svg", _drawing().to_string().encode())])
        clip = svg.clipboard.paste()
        assert "image/x-inkscape-svg" in clip and clip.to(svg.Document)[0].tag == "rect"
    with using(MemoryBackend("macos")) as backend:
        svg.clipboard.copy(_drawing(), formats=["image/x-inkscape-svg"])
        assert list(backend.data) == ["org.inkscape.svg"]


def test_old_entry_keywords_name_their_new_place():
    with pytest.raises(TypeError, match=r"converts=\) is gone: pasting reads an entry through the Format"):
        svg.clipboard.ClipboardFormat("application/x-test", converts={str: bytes.decode})
    with pytest.raises(TypeError, match=r"opt_in=\) is gone: platforms=\(\)"):
        svg.registry.clipboard_format("application/x-test", opt_in=True)
    with pytest.raises(ValueError, match="or writes its own"):
        svg.clipboard.ClipboardFormat("application/x-test", write=bytes, wrap=bytes)


def test_entry_kinds_say_what_fills_them():
    known = svg.clipboard.known
    assert known.get("image/png").target is svg.formats.get("png")
    assert known.get("image/x-inkscape-svg").target is svg.formats.get("svg")
    assert known.get(EXCALIDRAW).target is svg.formats.get("excalidraw")
    assert known.get(DRAWIO).options == {"container": "clipboard"}
    assert known.get("text/html").target is None and known.get("text/html").write is not None


@pytest.mark.parametrize("mime", ["image/svg+xml", "image/png", "image/jpeg", "image/tiff", "image/gif", "image/webp",
                                  "application/pdf"])
def test_a_formats_own_bytes_round_trip_through_its_format(board, mime):
    assert svg.clipboard.copy(_drawing(), formats=[mime]) == [mime]
    fmt = svg.formats.get(mime=mime)
    assert fmt.recognizes(next(iter(board.data.values())))
    doc = svg.clipboard.paste().to(svg.Document, mime=mime)
    assert doc.root.width == pytest.approx(40)
    if fmt.raster:
        assert svg.clipboard.paste().to(svg.Image).shape == (20, 40)


def test_a_format_with_a_mime_type_travels_with_no_entry(board):
    assert "application/geo+json" not in svg.clipboard.known
    assert svg.clipboard.copy(_drawing(), formats=["application/geo+json"]) == ["application/geo+json"]
    clip = svg.clipboard.paste()
    assert list(clip) == ["application/geo+json"]
    assert json.loads(clip.to(str))["type"] == "FeatureCollection"
    assert isinstance(clip.to(svg.Document), svg.Document)


def test_a_variant_wraps_and_unwraps_its_formats_bytes_in_the_text_slot(board):
    def wrap(data):
        return b"NOTE:" + data

    def unwrap(data):
        if not data.startswith(b"NOTE:"):
            raise ValueError("not a note")
        return data[5:]

    entry = svg.registry.clipboard_format("application/x-test-svg-note", windows=("CF_UNICODETEXT",),
                                          format="image/svg+xml", wrap=wrap, unwrap=unwrap, platforms=())
    try:
        assert entry.target is svg.formats.get("svg")
        assert svg.clipboard.copy(_drawing(), formats=[entry.mime]) == [entry.mime]
        assert board.data["CF_UNICODETEXT"].startswith(b"NOTE:<?xml")
        clip = svg.clipboard.paste()
        assert list(clip) == ["text/plain"]
        assert clip.to(svg.Document)[0].tag == "rect"
        assert clip.to(str).startswith("NOTE:")
    finally:
        svg.registry.clipboard_format.unregister(entry.mime)


def test_clipboard_only_content_has_its_own_writer_and_reader(board):
    svg.clipboard.copy(_drawing(), formats=["text/html"])
    html_text = svg.clipboard.paste().to(str)
    assert html_text.startswith('<img src="data:image/png;base64,')
    entry = svg.registry.clipboard_format("application/x-test-size", write=lambda s: b"%d" % len(str(s)),
                                          read=lambda data: int(data))
    try:
        svg.clipboard.copy("four", formats=[entry.mime])
        assert svg.clipboard.paste().to(int) == 4
        assert entry.becomes() == ["object"]
    finally:
        svg.registry.clipboard_format.unregister(entry.mime)
