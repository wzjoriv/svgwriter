"""The sticker pack demo: each cut line is one edge around the whole sticker, the font draws every emoji, and the
print sheet keeps its cut lines on their own cut layer in magenta ink, and the cutter files hold one piece per
sticker."""

from __future__ import annotations

import csv
import importlib
import io
import sys
import warnings
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.model.theme import Palette

DEMO = Path(__file__).resolve().parents[2] / "demos" / "sticker-pack"
STICKERS = list(csv.DictReader((DEMO / "assets" / "data" / "stickers.csv").open(encoding="utf-8")))


@pytest.fixture
def parts(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(DEMO))
    monkeypatch.delitem(sys.modules, "components", raising=False)
    yield importlib.import_module("components")
    for name in [name for name in sys.modules if name == "components" or name.startswith("components.")]:
        del sys.modules[name]


@pytest.fixture
def palette() -> Palette:
    return svg.Theme.open(DEMO / "theme.toml").palette


@pytest.mark.parametrize("row", STICKERS, ids=[row["name"] for row in STICKERS])
def test_the_cut_line_is_one_edge_around_the_whole_sticker(parts, palette, row: dict[str, str]) -> None:
    sticker = parts.sticker(row["character"], palette, row["caption"], border=9)
    assert len(sticker.cut.subpaths()) == 1
    art, cut = svg.ops.silhouette(sticker.art).bbox, sticker.cut.bbox
    assert art is not None and cut is not None
    assert cut.x == pytest.approx(art.x - 9, abs=0.1) and cut.y == pytest.approx(art.y - 9, abs=0.1)
    assert cut.width == pytest.approx(art.width + 18, abs=0.1)
    assert cut.height == pytest.approx(art.height + 18, abs=0.1)


def test_the_font_draws_every_emoji_in_color(parts, palette) -> None:
    ttLib = pytest.importorskip("fontTools.ttLib")
    font = ttLib.TTFont(io.BytesIO(parts.sticker_font(STICKERS, palette).to_bytes("otf")))
    cmap = font.getBestCmap()
    assert all(ord(row["emoji"]) in cmap for row in STICKERS)
    assert "COLR" in font and font["name"].getDebugName(1) == parts.FAMILY


def test_the_print_sheet_keeps_its_cut_lines_on_their_own_layer(parts, palette) -> None:
    stickers = [parts.sticker(row["character"], palette, row["caption"]) for row in STICKERS]
    page = parts.print_sheet(svg.Document(size="a5"), stickers, title="Pack", note="Cut", margin=8, gap=4)
    layers = {layer.label: layer for layer in page.root.iter() if isinstance(layer, svg.Layer)}
    assert set(layers) == {"Art", "CutContour"}
    assert (layers["Art"].operation, layers["CutContour"].operation) == (None, "cut")
    cuts = list(layers["CutContour"])
    assert len(cuts) == len(STICKERS)
    assert all(str(svg.Color.from_string(str(cut.get("stroke"))).space) == "cmyk" for cut in cuts)
    art = [element for element in layers["Art"].iter() if element.get("id", "").startswith("sticker-")]
    for drawing, cut in zip(art, cuts, strict=True):
        assert cut.bbox.x <= drawing.to_page(drawing.local_bbox.top_left).x + 1e-9


def test_the_print_sheet_fills_the_page_inside_its_margin(parts, palette) -> None:
    stickers = [parts.sticker(row["character"], palette, row["caption"]) for row in STICKERS]
    page = parts.print_sheet(svg.Document(size="a5"), stickers, title="Pack", note="Cut", margin=8, gap=4)
    cuts = [layer for layer in page.root.iter() if isinstance(layer, svg.Layer) and layer.label == "CutContour"][0]
    boxes = [cut.bbox for cut in cuts]
    assert min(box.x for box in boxes) == pytest.approx(8, abs=0.01)
    assert max(box.x + box.width for box in boxes) == pytest.approx(148 - 8, abs=0.01)
    assert max(box.y + box.height for box in boxes) <= 210 - 8 + 0.01
    heights = [box.height for box in boxes]
    assert min(heights) > 0.6 * max(heights)


def test_the_cutter_files_hold_one_piece_per_sticker(parts, palette) -> None:
    from svgwriter.errors import ExportLossWarning
    from svgwriter.formats.export._plotter._fcm_read import parse_fcm

    stickers = [parts.sticker(row["character"], palette, row["caption"]) for row in STICKERS]
    doc = svg.Document(size="a5", theme=svg.Theme.open(DEMO / "theme.toml"))
    page = parts.print_sheet(doc, stickers, title="Pack", note="Cut", margin=8, gap=4)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExportLossWarning)
        ready = svg.Document.from_string(page.to_string(cutter="print-then-cut"))
        data = page.export("fcm")
    pieces = [child for child in ready.root if isinstance(child, svg.Element)]
    assert [piece.get("id") for piece in pieces] == [f"piece-{n}" for n in range(1, len(STICKERS) + 1)]
    assert (str(ready.root.get("width")), str(ready.root.get("height"))) == ("148mm", "210mm")
    assert isinstance(data, bytes)
    assert len({path.piece for path in parse_fcm(data)[1]}) == len(STICKERS)
