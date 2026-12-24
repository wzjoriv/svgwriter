"""Every project in ``demos/`` builds, and each output is a valid file of its kind."""

from __future__ import annotations

import importlib
import io
import re
import shutil
import struct
import sys
import warnings
import zipfile
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
import tomlkit

import svgwriter as svg
from tests.conftest import wellformed

DEMOS = Path(__file__).resolve().parents[2] / "demos"
NAMES = sorted(path.name for path in DEMOS.iterdir() if (path / "svgwriter.toml").is_file())
QUICK = {"gif": {"fps": 2, "scale": 0.25}, "mp4": {"fps": 4}, "svg": {"fps": 4}, "pptx": {"fps": 4}}
"""Small frame rates and sizes, so the animated outputs stay quick to build."""
MM_PER_POINT = 25.4 / 72
A4_MM = (210, 297)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _quick_copy(name: str, folder: Path) -> svg.Project:
    """The demo copied into *folder* with quick animation settings, and MP4 swapped for GIF without ffmpeg."""
    root = folder / name
    shutil.copytree(DEMOS / name, root, ignore=shutil.ignore_patterns("output", "__pycache__"))
    manifest = root / "svgwriter.toml"
    document = tomlkit.parse(manifest.read_text(encoding="utf-8"))
    outputs = document["outputs"]
    formats = [str(format) for format in outputs["formats"]]
    if shutil.which("ffmpeg") is None:
        formats = ["gif" if format == "mp4" else format for format in formats]
    outputs["formats"] = formats
    for format, options in QUICK.items():
        if format in formats and (format != "svg" or format in outputs):
            outputs[format] = {**dict(outputs.get(format, {})), **options}
    manifest.write_text(tomlkit.dumps(document), encoding="utf-8")
    return svg.Project.load(root)


OVERFLOWS: dict[str, list[str]] = {}
"""The layout overflow warnings each demo's build gave."""


@pytest.fixture(scope="session")
def built(tmp_path_factory: pytest.TempPathFactory) -> Callable[[str], tuple[svg.Project, list[Path]]]:
    """Each demo's quick copy, built once with every format; the detail tests check these outputs."""
    cache: dict[str, tuple[svg.Project, list[Path]]] = {}

    def build(name: str) -> tuple[svg.Project, list[Path]]:
        if name not in cache:
            project = _quick_copy(name, tmp_path_factory.mktemp("demos"))
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", svg.errors.LayoutOverflowWarning)
                cache[name] = project, project.build()
            OVERFLOWS[name] = [str(w.message) for w in caught if w.category is svg.errors.LayoutOverflowWarning]
            for other in caught:
                if other.category is not svg.errors.LayoutOverflowWarning:
                    warnings.warn_explicit(other.message, other.category, other.filename, other.lineno)
        return cache[name]

    return build


def _written(paths: list[Path], suffix: str) -> list[Path]:
    return [path for path in paths if path.suffix == suffix]


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data.startswith(PNG_SIGNATURE)
    return struct.unpack(">II", data[16:24])


def _pdf_pages_mm(path: Path) -> list[tuple[float, float]]:
    data = path.read_bytes()
    assert data.startswith(b"%PDF")
    boxes = re.findall(rb"/MediaBox \[([-\d. ]+)\]", data)
    sizes = []
    for box in boxes:
        x0, y0, x1, y1 = map(float, box.split())
        sizes.append(((x1 - x0) * MM_PER_POINT, (y1 - y0) * MM_PER_POINT))
    return sizes


def _check(path: Path) -> None:
    """Fail unless *path* is a valid, non-empty file of the kind its extension names."""
    assert path.is_file() and path.stat().st_size > 0, path
    kind = path.suffix.lower()
    if kind == ".svg":
        assert wellformed(path.read_text(encoding="utf-8")).tag.endswith("svg")
    elif kind == ".png":
        assert min(_png_size(path)) > 0
    elif kind == ".pdf":
        assert _pdf_pages_mm(path)
    elif kind == ".gif":
        assert path.read_bytes()[:6] in (b"GIF87a", b"GIF89a")
    elif kind == ".pptx":
        pptx = pytest.importorskip("pptx")
        assert len(pptx.Presentation(io.BytesIO(path.read_bytes())).slides) >= 1
    elif kind == ".mp4":
        assert b"ftyp" in path.read_bytes()[:32]
    else:
        assert zipfile.is_zipfile(path) or path.stat().st_size > 0


@pytest.mark.slow
@pytest.mark.parametrize("name", NAMES)
def test_demo_builds(name: str, built: Callable[[str], tuple[svg.Project, list[Path]]]) -> None:
    project, written = built(name)
    expected = set(project.config.output_formats)
    assert {path.suffix.lstrip(".") for path in written} == expected
    for path in written:
        _check(path)


@pytest.mark.slow
@pytest.mark.parametrize("name", NAMES)
def test_demo_layouts_fit(name: str, built: Callable[[str], tuple[svg.Project, list[Path]]]) -> None:
    built(name)
    assert OVERFLOWS[name] == []


def test_every_demo_has_a_readme_and_the_project_layout() -> None:
    assert len(NAMES) >= 6
    for name in NAMES:
        root = DEMOS / name
        for part in ("README.md", "theme.toml", "components", ".gitignore"):
            assert (root / part).exists(), f"{name}: no {part}"
        for folder in ("animations", "assets", "scenes"):
            if (root / folder).is_dir():
                assert any(path.is_file() and path.name not in {"__init__.py", ".gitkeep"}
                           for path in (root / folder).rglob("*")), f"{name}: {folder}/ holds nothing; remove it"
        assert (root / "main.py").is_file() or (root / "main.ipynb").is_file()


@pytest.mark.slow
def test_beach_cleanup_poster_is_true_a4_and_300_dpi(built: Callable[[str], tuple[svg.Project, list[Path]]]) -> None:
    _, written = built("beach-cleanup-poster")
    (pdf,), (png,) = _written(written, ".pdf"), _written(written, ".png")
    (width, height), = _pdf_pages_mm(pdf)
    assert (round(width), round(height)) == A4_MM
    dots = 300 / 25.4
    assert _png_size(png) == pytest.approx((A4_MM[0] * dots, A4_MM[1] * dots), abs=3)


def test_beach_cleanup_poster_invitation_shows_its_details(tmp_path: Path) -> None:
    project = _quick_copy("beach-cleanup-poster", tmp_path)
    assert {"title", "date", "time", "place"} <= set(project.controls())
    values = {"title": "Dune Planting", "date": "Sunday 5 April 2026", "place": "North end"}
    text = project.build(["svg"], values=values)[0].read_text(encoding="utf-8")
    assert all(value in text for value in values.values()) and "What to bring" in text


@pytest.mark.slow
def test_solar_system_lesson_writes_one_deck_with_a_quiz_trigger(
    built: Callable[[str], tuple[svg.Project, list[Path]]],
) -> None:
    pytest.importorskip("pptx")
    (deck,) = _written(built("solar-system-lesson")[1], ".pptx")
    slides = sorted(name for name in zipfile.ZipFile(deck).namelist()
                    if name.startswith("ppt/slides/slide") and name.endswith(".xml"))
    assert deck.name == "solar-system-lesson.pptx" and len(slides) == 5
    assert "interactiveSeq" in zipfile.ZipFile(deck).read(slides[-1]).decode()


@pytest.mark.slow
def test_animal_card_has_controls_flat_cards_a_sweep_and_a_table(
    built: Callable[[str], tuple[svg.Project, list[Path]]], tmp_path: Path,
) -> None:
    _, written = built("animal-card")
    names = [path.name for path in _written(written, ".gif")]
    assert {"animal-card-card.gif", "animal-card-sweep.gif", "animal-card-table.gif"} <= set(names)
    flat = {path.name for path in _written(written, ".svg")}
    assert {"animal-card-fox.svg", "animal-card-hedgehog.svg", "animal-card-back.svg"} <= flat
    project = _quick_copy("animal-card", tmp_path)
    assert {"animal", "accent", "radius", "rarity"} <= set(project.controls())
    fox, turtle = (project.build(["svg"], values={"animal": animal})[0].read_text(encoding="utf-8")
                   for animal in ("Fox", "Turtle"))
    assert "Forest" in fox and "Pond" in turtle
    assert "01/10" in fox and "03/10" in turtle


def test_light_outputs_are_committed() -> None:
    """Each demo keeps its SVG, PDF, PNG and PPTX outputs in output/ so readers can open them."""
    light = {"svg", "pdf", "png", "pptx", "otf", "ttf", "woff", "woff2"}
    for name in NAMES:
        formats = set(svg.Project.load(DEMOS / name).config.output_formats) & light
        present = {path.suffix[1:] for path in (DEMOS / name / "output").glob("*")}
        assert formats <= present, f"{name}: run `python scripts/dev.py svgwriter demo-outputs build`"


KEYBOARD_LAYOUTS = ("60%", "65%", "75%", "TKL", "full-size", "numpad", "ortholinear")


@pytest.mark.slow
def test_keyboard_kit_has_every_layout_and_its_controls(tmp_path: Path) -> None:
    project = _quick_copy("keyboard-kit", tmp_path)
    controls = set(project.controls())
    assert {"theme", "layout", "iso", "accent", "highlight", "brand", "typed", "backlight", "shot"} <= controls
    assert len(controls) >= 15
    pictures = {layout: project.build(["svg"], values={"layout": layout})[0].read_text(encoding="utf-8")
                for layout in KEYBOARD_LAYOUTS}
    assert len(set(pictures.values())) == len(KEYBOARD_LAYOUTS)
    assert pictures["full-size"].count("<text") > pictures["TKL"].count("<text") > pictures["60%"].count("<text")
    assert pictures["full-size"].count("<text") > pictures["numpad"].count("<text")


@pytest.mark.slow
def test_keyboard_kit_iso_brand_and_theme_change_the_picture(tmp_path: Path) -> None:
    project = _quick_copy("keyboard-kit", tmp_path)

    def drawn(**values: object) -> str:
        return project.build(["svg"], values=values)[0].read_text(encoding="utf-8")

    plain = drawn()
    assert drawn(iso=True) != plain
    assert "Acme" in drawn(brand="Acme") and "Acme" not in plain
    assert len({drawn(theme=theme) for theme in ("light", "dark", "retro")}) == 3


@pytest.mark.parametrize("position", ["top-left", "center"])
def test_keyboard_kit_legends_fit_their_caps(monkeypatch: pytest.MonkeyPatch, position: str) -> None:
    monkeypatch.syspath_prepend(str(DEMOS / "keyboard-kit"))
    monkeypatch.delitem(sys.modules, "components", raising=False)
    parts = importlib.import_module("components")
    Style, keycap = parts.Style, parts.keycap
    ink = svg.Color("black")
    style = Style(size=54, radius=6, profile="high", font="sans-serif", weight=500, legend=24, position=position,
                  shifted=True, glow=None)
    for label, shift, width in (("1", "!", 1), ("Enter", "", 1), ("Backspace", "", 2), ("[", "{", 1)):
        cap = keycap(label, shift, top=ink, side=ink, ink=ink, style=style, width=width)
        cap.settle()
        face = cap.children[-1]
        frame = face.bbox
        assert frame is not None and frame.height == pytest.approx(54 * (1 - 0.04 - 0.2))
        for legend in (child for child in face.children if isinstance(child, svg.Text)):
            box = legend.bbox
            assert box is not None
            assert box.x >= 0 and box.y >= 0, label
            assert box.x + box.width <= frame.width and box.y + box.height <= frame.height, label
    monkeypatch.delitem(sys.modules, "components", raising=False)


@pytest.mark.slow
@pytest.mark.parametrize("gap", [0, 6])
def test_keyboard_kit_caps_fit_their_cells_at_any_key_gap(tmp_path: Path, gap: float) -> None:
    project = _quick_copy("keyboard-kit", tmp_path)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", svg.errors.LayoutOverflowWarning)
        for layout in KEYBOARD_LAYOUTS:
            project.build(["svg"], values={"layout": layout, "gap": gap, "shot": False})
    assert [str(w.message) for w in caught if w.category is svg.errors.LayoutOverflowWarning] == []


@pytest.mark.parametrize("path", sorted(DEMOS.glob("*/output/*.svg")), ids=lambda path: path.name)
def test_every_id_in_a_committed_picture_is_unique(path: Path) -> None:
    ids = Counter(str(element.get("id")) for element in wellformed(path.read_text(encoding="utf-8")).iter()
                  if element.get("id") is not None)
    assert sorted(name for name, count in ids.items() if count > 1) == []


@pytest.mark.parametrize("path", sorted(DEMOS.glob("*/output/*.svg")), ids=lambda path: path.name)
def test_links_leave_the_embedded_picture(path: Path) -> None:
    """Every link names a target, so a click in a picture shown inside a docs page opens the whole page."""
    text = path.read_text(encoding="utf-8")
    links = re.findall(r"<a\b[^>]*>", text)
    assert [link for link in links if "target=" not in link] == []


@pytest.mark.parametrize("path", sorted(DEMOS.glob("*/output/*.svg")), ids=lambda path: path.name)
def test_a_committed_picture_reopens_as_it_reads_as_plain_markup(path: Path) -> None:
    """Rebuilt components draw what the file holds: filters, clips, masks, gradients, markers and patterns.

    Both copies show their opening frame, so an animated file compares as a still.
    """
    text = path.read_text(encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # components of the demo's own code open as plain groups here
        rebuilt = svg.Document.from_string(text).rasterize()
    plain = svg.Document.from_string(text, plain=True).rasterize()
    assert rebuilt.shape == plain.shape
    assert (np.abs(rebuilt - plain).max(axis=-1) > 0.1).mean() < 1e-3
