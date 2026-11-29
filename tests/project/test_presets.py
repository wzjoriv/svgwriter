"""Every built-in preset: ``svgwriter new NAME --preset X`` with no other choice generates, builds and writes
valid files; the build features the presets rely on (named pages, PNG sizes, the web manifest, sprites)."""

from __future__ import annotations

import json
import struct
import warnings
from pathlib import Path

import pytest
import tomlkit

import svgwriter as svg
from svgwriter.tools.cli import main

from ..conftest import wellformed

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
QUICK = {"gif": {"fps": 2, "scale": 0.25}}
"""A small frame rate and size, so the animation preset's GIF stays quick to build."""
OUTPUTS = {
    "blank": ["blank.svg", "blank.png"],
    "poster": ["poster.pdf", "poster.svg", "poster.png"],
    "slides": ["slides.pptx", "slides.pdf"],
    "animation": ["animation.gif", "animation.svg"],
    "social": ["social-link.png", "social-square.png", "social-link.svg", "social-square.svg"],
    "logo": ["logo.svg", "logo-16.png", "logo-32.png", "logo-180.png", "logo-192.png", "logo-512.png", "logo.ico",
             "logo.icns", "logo.webmanifest"],
    "icons": ["icons-home.svg", "icons-search.svg", "icons-heart.svg", "icons-bell.svg", "icons.sprite.svg",
              "icons-home-96.png", "icons-search-96.png", "icons-heart-96.png", "icons-bell-96.png"],
    "diagram": ["diagram.svg", "diagram.png", "diagram.pdf"],
    "chart": ["chart.svg", "chart.png", "chart.pdf"],
}
"""What each preset writes, in build order."""


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data.startswith(PNG_SIGNATURE)
    return struct.unpack(">II", data[16:24])


def _check(path: Path) -> None:
    """Fail unless *path* is a valid, non-empty file of the kind its extension names."""
    assert path.is_file() and path.stat().st_size > 0, path
    kind = path.suffix.lower()
    data = path.read_bytes()
    if kind == ".svg":
        assert wellformed(data.decode("utf-8")).tag.endswith("svg")
    elif kind == ".png":
        assert min(_png_size(path)) > 0
    elif kind == ".pdf":
        assert data.startswith(b"%PDF")
    elif kind == ".gif":
        assert data[:6] in (b"GIF87a", b"GIF89a")
    elif kind == ".ico":
        assert data[:4] == bytes.fromhex("00000100")
    elif kind == ".icns":
        assert data[:4] == b"icns"
    elif kind == ".webmanifest":
        assert json.loads(data)["icons"]
    elif kind == ".pptx":
        assert data[:2] == b"PK"


def _quick(root: Path) -> svg.Project:
    """The project at *root* with quick GIF settings."""
    manifest = root / "svgwriter.toml"
    document = tomlkit.parse(manifest.read_text(encoding="utf-8"))
    for format, options in QUICK.items():
        if format in document["outputs"]["formats"]:
            document["outputs"][format] = options
    manifest.write_text(tomlkit.dumps(document), encoding="utf-8")
    return svg.Project.load(root)


def test_every_builtin_preset_is_covered() -> None:
    assert set(OUTPUTS) <= set(svg.project.presets.list())


@pytest.mark.parametrize("preset", list(OUTPUTS))
def test_new_with_only_a_preset_builds(preset: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                       capsys: pytest.CaptureFixture[str]) -> None:
    if preset == "slides":
        pytest.importorskip("pptx")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("svgwriter.tools.cli._project.interactive", lambda: True)   # a terminal still asks nothing
    assert main(["new", preset, "--preset", preset]) == 0
    assert "created" in capsys.readouterr().out
    written = _quick(tmp_path / preset).build()
    assert [path.name for path in written] == OUTPUTS[preset]
    for path in written:
        _check(path)


@pytest.mark.parametrize("preset", list(OUTPUTS))
def test_preset_has_a_readme_naming_its_commands(preset: str, tmp_path: Path) -> None:
    root = svg.Project.new(tmp_path / preset, preset=preset).root
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "svgwriter preview" in readme and "svgwriter build" in readme and "## Layout" in readme
    assert "{{" not in readme and (root / ".gitignore").is_file() and (root / "theme.toml").is_file()


@pytest.mark.parametrize("preset", ["blank", "social", "diagram", "chart"])
def test_preset_builds_as_a_notebook(preset: str, tmp_path: Path) -> None:
    project = svg.Project.new(tmp_path / preset, preset=preset, notebook=True)
    assert project.config.entry.startswith("main.ipynb:") and (project.root / "main.ipynb").is_file()


def test_logo_writes_icon_sizes_and_a_themed_manifest(tmp_path: Path) -> None:
    project = svg.Project.new(tmp_path / "brand", preset="logo")
    written = {path.name: path for path in project.build()}
    assert _png_size(written["brand-180.png"]) == (180, 180)
    manifest = json.loads(written["brand.webmanifest"].read_text(encoding="utf-8"))
    assert manifest["name"] == manifest["short_name"] == "brand"
    assert {icon["sizes"] for icon in manifest["icons"]} == {"any", "16x16", "32x32", "180x180", "192x192", "512x512"}
    theme = svg.Theme.load(project.root / "theme.toml")
    assert manifest["theme_color"] == str(theme.palette["primary"])


def test_icons_sprite_holds_one_symbol_per_named_page(tmp_path: Path) -> None:
    project = svg.Project.new(tmp_path / "set", preset="icons")
    (sprite,) = project.build(["sprite"])
    root = wellformed(sprite.read_text(encoding="utf-8"))
    symbols = [element.get("id") for element in root if element.tag.endswith("symbol")]
    assert symbols == ["home", "search", "heart", "bell"]
    assert sum(element.tag.endswith("style") for element in root) == 1


def test_social_cards_have_their_own_sizes(tmp_path: Path) -> None:
    project = svg.Project.new(tmp_path / "post", preset="social")
    link, square = project.build(["png"])
    assert _png_size(link) == (1200, 630) and _png_size(square) == (1080, 1080)


def test_data_edits_reach_the_drawing(tmp_path: Path) -> None:
    project = svg.Project.new(tmp_path / "flow", preset="diagram")
    data = project.root / "assets" / "data" / "flow.toml"
    data.write_text(data.read_text(encoding="utf-8").replace('"Share"', '"Publish"'), encoding="utf-8")
    (drawing,) = project.build(["svg"])
    assert "Publish" in drawing.read_text(encoding="utf-8")


def test_slides_still_formats_show_every_point(tmp_path: Path) -> None:
    project = svg.Project.new(tmp_path / "talk", preset="slides")
    names = [path.name for path in project.build(["png"])]
    assert names == ["talk-Cover.png", "talk-Agenda.png", "talk-Closing.png"]
    with warnings.catch_warnings():
        warnings.simplefilter("error", svg.errors.ExportLossWarning)   # settled, not dropped
        project.build(["pdf"])


class TestBuildFeatures:
    def _project(self, tmp_path: Path, main: str, outputs: str) -> svg.Project:
        root = tmp_path / "named"
        root.mkdir()
        (root / "svgwriter.toml").write_text(f'[project]\nname = "named"\nsize = [40, 20]\n'
                                             f'entry = "main:pages"\n[outputs]\n{outputs}\n', encoding="utf-8")
        (root / "main.py").write_text(main, encoding="utf-8")
        return svg.Project.load(root)

    def test_dict_entry_names_each_page(self, tmp_path: Path) -> None:
        project = self._project(tmp_path, "def a(doc): doc.rect(0, 0, 4, 4)\ndef b(doc): doc.circle(5, 5, 3)\n"
                                          "pages = {'first': a, 'second': b}\n", 'formats = ["svg"]')
        first, second = project.build()
        assert (first.name, second.name) == ("named-first.svg", "named-second.svg")
        assert 'id="first"' in first.read_text(encoding="utf-8")

    def test_list_entry_stays_numbered(self, tmp_path: Path) -> None:
        project = self._project(tmp_path, "def a(doc): pass\npages = [a, a]\n", 'formats = ["svg"]')
        assert [path.name for path in project.build()] == ["named-1.svg", "named-2.svg"]

    def test_png_sizes_keep_the_aspect_ratio(self, tmp_path: Path) -> None:
        project = self._project(tmp_path, "def pages(doc): doc.rect(0, 0, 40, 20)\n",
                                'formats = ["png", "webmanifest"]\npng = { sizes = [80, 200] }')
        small, large, manifest = project.build()
        assert (_png_size(small), _png_size(large)) == ((80, 40), (200, 100))
        icons = json.loads(manifest.read_text(encoding="utf-8"))["icons"]
        assert [icon["sizes"] for icon in icons] == ["80x40", "200x100"]

    def test_manifest_options_override(self, tmp_path: Path) -> None:
        project = self._project(tmp_path, "def pages(doc): pass\n",
                                'formats = ["svg", "webmanifest"]\nwebmanifest = { display = "browser" }')
        manifest = json.loads(project.build()[-1].read_text(encoding="utf-8"))
        assert manifest["display"] == "browser" and manifest["icons"][0]["sizes"] == "any"

    def test_unknown_format_still_fails(self, tmp_path: Path) -> None:
        with pytest.raises(svg.errors.ProjectError, match="webmanifest"):
            self._project(tmp_path, "def pages(doc): pass\n", 'formats = ["webmanifst"]')

