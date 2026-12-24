"""Every built-in preset: ``svgwriter new NAME --preset X`` with no other choice generates, builds and writes
valid files, also with a layout card, a typeface from assets/fonts and theme expressions added, and rebuilds
after edits; the build features the presets rely on (named pages, PNG sizes, the web manifest, sprites)."""

from __future__ import annotations

import json
import math
import re
import struct
import warnings
from pathlib import Path

import pytest
import tomlkit

import svgwriter as svg
from svgwriter.tools.cli import main
from svgwriter.tools.project import presets
from tests.conftest import wellformed
from tests.ops.test_typeface import _font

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
LAYOUT = {"svgwriter.toml", "main.py", "theme.toml", "README.md", ".gitignore", "components/__init__.py",
          "components/title_block.py", "animations/__init__.py", "animations/rise.py",
          "assets/fonts/.gitkeep", "assets/images/.gitkeep", "assets/data/.gitkeep"}
"""The project layout the general presets generate."""

CARD = '''
from pathlib import Path as _Path

_FACE = svg.Typeface.from_files(*sorted(_Path("assets/fonts").glob("*.ttf")))


def _card(doc: svg.Document, label: str = "Card") -> svg.VStack:
    text = svg.text(label, font_family=_FACE, font_size=12).as_role("text")
    card = svg.VStack(text, svg.rect(0, 0, 30, 6).as_role("edge"), gap=4, padding=6, fill="surface")
    doc += card
    return card

'''
HOOKS = {
    "blank": ("main.py", '    box = doc.root.get("viewBox")\n', '    box = doc.root.get("viewBox")\n    _card(doc)\n'),
    "poster": ("main.py", '    box = doc.root.get("viewBox")\n', '    box = doc.root.get("viewBox")\n    _card(doc)\n'),
    "slides": ("scenes/closing.py", '        thanks = ', '        _card(doc)\n        thanks = '),
    "animation": ("scenes/intro.py", "        self.bar =", "        _card(doc)\n        self.bar ="),
    "social": ("main.py", "    doc += card(", "    _card(doc)\n    doc += card("),
    "logo": ("main.py", "    doc += mark(", "    _card(doc)\n    doc += mark("),
    "icons": ("components/icons.py", '    walls = ', '    _card(doc)\n    walls = '),
    "diagram": ("main.py", "    for start, end in flow.links:", "    _card(doc)\n    for start, end in flow.links:"),
    "chart": ("main.py", "    doc += chart.group\n", "    doc += chart.group\n    _card(doc)\n"),
}
"""Per preset: the file to patch, a stable line in it, and that line with a call to the card added."""
PALETTE = ('[palette]\nsurface = "=mix({palette.primary}, {palette.background}, 0.85)"\n'
           'edge_color = "=darken({palette.accent}, 0.2)"\n')
ROLES = '\n[roles.edge]\nfill = "{palette.edge_color}"\nstroke = "none"\n'
MAIN_GUARD = "# %%\nif __name__"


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
        assert data.startswith(b"%PDF") and svg.Document.open_all(path)
    elif kind == ".gif":
        assert data[:6] == b"GIF89a"
    elif kind == ".ico":
        assert data[:4] == bytes.fromhex("00000100")
    elif kind == ".icns":
        assert data[:4] == b"icns"
    elif kind == ".webmanifest":
        assert json.loads(data)["icons"]
    elif kind == ".pptx":
        assert data[:2] == b"PK"
        pptx = pytest.importorskip("pptx")
        assert len(pptx.Presentation(str(path)).slides) > 0


def _quick(root: Path) -> svg.Project:
    """The project at *root* with quick GIF settings."""
    manifest = root / "svgwriter.toml"
    document = tomlkit.parse(manifest.read_text(encoding="utf-8"))
    for format, options in QUICK.items():
        if format in document["outputs"]["formats"]:
            document["outputs"][format] = options
    manifest.write_text(tomlkit.dumps(document), encoding="utf-8")
    return svg.Project.load(root)


def _customize(root: Path, preset: str) -> None:
    """Add a typeface in assets/fonts, theme expressions and a call to the layout card to the project at *root*."""
    fonts = root / "assets" / "fonts"
    fonts.mkdir(parents=True, exist_ok=True)
    (fonts / "Card.ttf").write_bytes(_font("SvgwProjectFace"))
    theme = root / "theme.toml"
    text = re.sub(r"(?m)^surface = .*\n", "", theme.read_text(encoding="utf-8"))   # the expression replaces it
    text = text.replace("[palette]\n", PALETTE, 1) if "[palette]" in text else text + "\n" + PALETTE
    theme.write_text(text + ROLES, encoding="utf-8")
    name, old, new = HOOKS[preset]
    hooked = root / name
    source = hooked.read_text(encoding="utf-8")
    assert old in source, f"{preset}: hook {old!r} not in {name}"
    source = source.replace(old, new, 1)
    source = source.replace(MAIN_GUARD, CARD + "\n" + MAIN_GUARD, 1) if MAIN_GUARD in source else source + "\n" + CARD
    hooked.write_text(source, encoding="utf-8")


def test_every_builtin_preset_is_covered() -> None:
    assert set(OUTPUTS) <= set(svg.Project.presets.list())
    assert set(HOOKS) == set(presets) == set(OUTPUTS)


@pytest.mark.slow
@pytest.mark.parametrize("preset", list(OUTPUTS))
def test_new_with_only_a_preset_builds(preset: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                       capsys: pytest.CaptureFixture[str]) -> None:
    """Each preset generated, customized, built once with every format, then edited and rebuilt as SVG."""
    if preset == "slides":
        pytest.importorskip("pptx")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("svgwriter.tools.cli._project.interactive", lambda: True)   # a terminal still asks nothing
    assert main(["new", preset, "--preset", preset]) == 0
    assert "created" in capsys.readouterr().out
    root = tmp_path / preset
    files = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    assert not any(name.endswith("-tpl") for name in files)
    if preset in ("blank", "poster", "slides", "animation"):
        assert LAYOUT <= files
    _customize(root, preset)
    project = _quick(root)
    written = project.build()
    assert [path.name for path in written] == OUTPUTS[preset]
    for path in written:
        _check(path)
    assert "rise" not in svg.registry.animation.list()
    if preset == "poster":
        page = svg.Document.open(root / "output" / "poster.svg").root
        assert str(page.get("width")) == "210mm" and page.view_box.width == 210
        assert _png_size(root / "output" / "poster.png") == tuple(math.ceil(mm * 150 / 25.4) for mm in (210, 297))
        after_the_others = (root / "output" / "poster.png").read_bytes()
        assert project.build(["png"])[0].read_bytes() == after_the_others
    if preset == "slides":   # PowerPoint and PDF only
        pptx = pytest.importorskip("pptx")
        presentation = pptx.Presentation(str(written[0]))
        assert len(presentation.slides) == 5 and presentation.slide_width == 12192000
        assert len(svg.Document.open_all(written[1])) == 5
        return
    vector = [path for path in written if path.name.endswith(".svg") and not path.name.endswith(".sprite.svg")]
    assert vector, f"{preset}: no SVG output to check"
    text = vector[0].read_text(encoding="utf-8")
    assert ".role-surface" in text and ".role-edge" in text and "SvgwProjectFace" in text
    hooked = root / HOOKS[preset][0]
    hooked.write_text(hooked.read_text(encoding="utf-8").replace('label: str = "Card"', 'label: str = "Edited"'),
                      encoding="utf-8")
    project.build(["svg"])
    assert ">Edited<" in vector[0].read_text(encoding="utf-8")


def _contrasts(doc: svg.Document) -> dict[str, float]:
    """Each text's contrast with what is under it once animations end, from renders with and without it."""
    import numpy as np

    def color(pixels: np.ndarray) -> svg.Color:
        return svg.Color.from_string("#" + "".join(f"{round(float(v) * 255):02x}" for v in pixels))

    doc = svg.Document.from_string(doc.snapshot(60).to_string())   # every animation settled
    full = doc.rasterize(background="white")
    found: dict[str, float] = {}
    for text in doc.root.find_all(svg.Text):
        if not text.characters.strip():
            continue
        text.attributes["display"] = "none"
        bare = doc.rasterize(background="white")
        del text.attributes["display"]
        change = np.abs(full[..., :3] - bare[..., :3]).sum(-1)
        ink = change >= 0.8 * change.max()   # the glyphs' cores, past their anti-aliased edges
        found[text.characters] = color(full[..., :3][ink].mean(0)).contrast(color(np.median(bare[..., :3][ink], 0)))
    return found


@pytest.mark.slow
@pytest.mark.parametrize("theme", ["default", "dracula"])
@pytest.mark.parametrize("preset", list(OUTPUTS))
def test_every_preset_reads_in_light_and_dark(preset: str, theme: str, tmp_path: Path) -> None:
    # A chosen theme used to keep the preset's own palette: the dark social card kept its light background.
    project = svg.Project.new(tmp_path / preset, preset=preset, theme=theme)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pages = [path for path in project.build(["svg"]) if not path.name.endswith(".sprite.svg")]
        faint = {f"{path.name}: {text!r}": round(ratio, 2) for path in pages
                 for text, ratio in _contrasts(svg.Document.open(path)).items() if ratio < 3}
    assert pages and not faint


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
    theme = svg.Theme.open(project.root / "theme.toml")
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
    assert names == ["talk-Cover.png", "talk-Agenda.png", "talk-Stat.png", "talk-Quote.png", "talk-Closing.png"]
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
        assert 'id="first"' not in first.read_text(encoding="utf-8")   # the key names the file, not the drawing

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

