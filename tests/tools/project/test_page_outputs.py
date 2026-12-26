"""Outputs per page (``[outputs.pages.<pattern>]``) and fonts written by a project (a FontBuilder in the entry)."""

from __future__ import annotations

import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import vecscript as vs
from vecscript.errors import ProjectError

pytest.importorskip("fontTools")

PAGES = """
import vecscript as vs


def page(color):
    def draw(doc):
        doc.rect(0, 0, 40, 20, fill=color)
        return doc.fit_to_content()
    return draw


font = vs.FontBuilder(family="Project Dots")
font.icon("dot", vs.circle(0, 0, 10, fill="tomato"))
outputs = {"sheet": page("navy"), "sticker-a": page("gold"), "sticker-b": page("teal"), "font": font}
"""

MANIFEST = """
[project]
name = "pack"
entry = "main:outputs"

[outputs]
formats = ["svg", "png"]
png = { scale = 2 }

[outputs.pages."sticker-*"]
formats = ["png"]
png = { pixels = 64 }

[outputs.pages.sheet]
formats = ["svg", "pdf"]

[outputs.pages.font]
formats = ["otf", "woff", "svg"]
"""


def _project(folder: Path, manifest: str = MANIFEST, main: str = PAGES) -> vs.Project:
    (folder / "vecscript.toml").write_text(manifest, encoding="utf-8")
    (folder / "main.py").write_text(main, encoding="utf-8")
    return vs.Project.load(folder)


def _png_size(path: Path) -> tuple[int, int]:
    return struct.unpack(">II", path.read_bytes()[16:24])


def test_each_page_is_written_in_its_own_formats_with_its_own_options(tmp_path: Path) -> None:
    project = _project(tmp_path)
    assert project.config.output_formats == ("svg", "png", "pdf", "otf", "woff")
    written = sorted(path.name for path in project.build())
    assert written == ["pack-font.otf", "pack-font.svg", "pack-font.woff", "pack-sheet.pdf", "pack-sheet.svg",
                       "pack-sticker-a.png", "pack-sticker-b.png"]
    assert _png_size(tmp_path / "output" / "pack-sticker-a.png") == (64, 32)
    assert len(vs.Document.open_all(tmp_path / "output" / "pack-sheet.pdf")) == 1


def test_the_font_is_the_builder_and_its_page_is_the_cheatsheet(tmp_path: Path) -> None:
    from fontTools.ttLib import TTFont

    _project(tmp_path).build(["otf", "svg"])
    font = TTFont(tmp_path / "output" / "pack-font.otf")
    cmap = font.getBestCmap()
    assert font["name"].getDebugName(1) == "Project Dots" and cmap is not None and 0xE000 in cmap
    assert "U+E000" in (tmp_path / "output" / "pack-font.svg").read_text(encoding="utf-8")


def test_without_page_tables_every_page_takes_every_format(tmp_path: Path) -> None:
    manifest = MANIFEST.split("[outputs.pages")[0]
    written = sorted(path.name for path in _project(tmp_path, manifest).build())
    assert written == sorted(f"pack-{name}.{ext}" for name in ("sheet", "sticker-a", "sticker-b", "font")
                             for ext in ("svg", "png"))


def test_pages_of_one_file_share_their_options(tmp_path: Path) -> None:
    manifest = MANIFEST + '\n[outputs.pages."sticker-a"]\nformats = ["pdf"]\npdf = { title = "A" }\n'
    with pytest.raises(ProjectError, match="pack.pdf take different pdf options"):
        _project(tmp_path, manifest).build(["pdf"])
    shared = MANIFEST + '\n[outputs.pages."sticker-a"]\nformats = ["pdf"]\n'
    assert [path.name for path in _project(tmp_path, shared).build(["pdf"])] == ["pack.pdf"]


def test_a_font_format_needs_a_font(tmp_path: Path) -> None:
    project = _project(tmp_path, '[project]\nentry = "main:outputs"\n[outputs]\nformats = ["otf"]\n',
                       PAGES.replace(', "font": font}', "}"))
    with pytest.raises(ProjectError, match="the otf output writes a font, and the entry holds none"):
        project.build()


@pytest.mark.parametrize(("text", "message"), [
    ('[outputs.pages.x]\nformats = ["nope"]\n', "unknown format 'nope'"),
    ('[outputs.pages.x]\ncolour = 1\n', r"unknown key outputs\.pages\.x\.'colour'"),
    ('[outputs.pages.x]\npng = 2\n', r"outputs\.pages\.x\.png is a table"),
    ('[outputs]\npages = 3\n', r"outputs\.pages is a table"),
])
def test_bad_page_tables_name_the_key(tmp_path: Path, text: str, message: str) -> None:
    (tmp_path / "vecscript.toml").write_text(text, encoding="utf-8")
    with pytest.raises(ProjectError, match=message):
        vs.Project.load(tmp_path)


NAMED_IDS = """
import vecscript as vs


def icon(name):
    def draw(doc):
        doc.circle(12, 12, 8, id=name, fill="url(#shade)")
        doc.define(vs.LinearGradient.horizontal("red", "blue", id="shade"))
        return doc
    return draw


outputs = {"home": icon("home"), "pin": icon("pin")}
"""


def test_a_page_named_like_an_id_it_draws_keeps_one_holder_of_each_id(tmp_path: Path) -> None:
    project = _project(tmp_path, '[project]\nname = "set"\nentry = "main:outputs"\nsize = [24, 24]\n'
                                 '[outputs]\nformats = ["svg", "sprite"]\n', NAMED_IDS)
    written = {path.name: ET.parse(path).getroot() for path in project.build()}
    assert set(written) == {"set-home.svg", "set-pin.svg", "set.sprite.svg"}
    for name in ("home", "pin"):
        page = written[f"set-{name}.svg"]
        ids = [str(element.get("id")) for element in page.iter() if element.get("id") is not None]
        assert page.get("id") is None and sorted(ids) == sorted([name, "shade"])
    sprite = written["set.sprite.svg"]
    ids = [element.get("id") for element in sprite.iter() if element.get("id") is not None]
    assert len(ids) == len(set(ids))
    assert [symbol.get("id") for symbol in sprite if symbol.tag.endswith("symbol")] == ["home", "pin"]
    for symbol in (element for element in sprite if element.tag.endswith("symbol")):
        circle = symbol.find(".//{*}circle")
        assert circle is not None
        gradient = str(circle.get("fill")).removeprefix("url(#").removesuffix(")")
        assert circle.get("id") != symbol.get("id") and symbol.find(f".//*[@id='{gradient}']") is not None


SCENES = '''
import vecscript as vs


class Intro(vs.video.Scene):
    width, height, fps, duration = 40, 20, 4, 0.5

    def build(self, doc):
        doc.rect(0, 0, 40, 20, fill="navy")


def sheet(doc):
    doc.rect(0, 0, 40, 20, fill="gold")
    return doc.fit_to_content()


outputs = {"sheet": sheet, "promo": Intro}
'''


def test_a_scene_in_a_dict_goes_by_its_key_and_takes_page_tables(tmp_path: Path) -> None:
    manifest = ('[project]\nname = "kit"\nentry = "main:outputs"\n[outputs]\nformats = ["svg", "png", "gif"]\n'
                '[outputs.pages."*"]\nformats = ["svg"]\n[outputs.pages.promo]\nformats = ["gif", "png"]\n'
                'png = { pixels = 80 }\n')
    written = sorted(path.name for path in _project(tmp_path, manifest, SCENES).build())
    assert written == ["kit-promo.gif", "kit-promo.png", "kit-sheet.svg"]
    assert _png_size(tmp_path / "output" / "kit-promo.png") == (80, 40)


def test_a_scene_without_page_tables_takes_every_format(tmp_path: Path) -> None:
    manifest = '[project]\nname = "kit"\nentry = "main:outputs"\n[outputs]\nformats = ["svg", "gif"]\n'
    written = sorted(path.name for path in _project(tmp_path, manifest, SCENES).build())
    assert written == ["kit-promo.gif", "kit-promo.svg", "kit-sheet.gif", "kit-sheet.svg"]
