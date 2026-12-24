"""# Sticker pack

*Pocket Pals*, eight original characters made into a sticker pack four ways. Each sticker is die-cut: its
white edge and its cut line follow the drawing and its caption, the drawing's silhouette (`silhouette()`)
grown with `offset()`. The print sheet is a CMYK PDF with the cut lines in magenta ink on a cut layer of their
own, for a print-and-cut shop, and the same sheet goes to home cutters: a print-then-cut SVG for Cricut Design
Space and Silhouette Studio and an FCM file for a Brother ScanNCut. Each sticker is also a 512-pixel PNG with a
clear background, as messaging apps take them; and `svg.FontBuilder` turns the cast into a color font that draws each character on its emoji, so
typing 🐯 shows the pack's tiger. The showcase puts it all in a chat inside the built-in phone mockup
(`svg.mockups.Phone`), its messages `svg.ui.ChatBubble`s.
"""

# %%
import csv
from collections.abc import Callable
from functools import cache

from components import FAMILY, Sticker, chat, grid, print_sheet, sticker, sticker_font

import svgwriter as svg

WIDTH = 1280
"""The showcase's width; its height follows what is on it."""
SIDE = 56
"""Margin around the showcase."""
GAP = 40
"""Room between the panels."""
CONTACT = "Masooma Zafar"
"""Who the chat is with."""
SAMPLE = "Running late ☕ save me a seat 💗 the quiz is a ghost 👻 town"
"""A line typed with the pack's emoji in it, for the font's panel."""
BORDER = 9.0
"""Width of a sticker's white edge, in the drawing's units (a character is about 100 across)."""


def rows(name: str) -> list[dict[str, str]]:
    """The rows of ``assets/data/<name>.csv``."""
    with svg.Project.current().asset(f"data/{name}.csv").open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


@cache
def palette() -> dict[str, svg.Color]:
    """The theme's colors by name, the cast's among them."""
    return dict(svg.Project.current().theme.palette)


def stickers(border: float = BORDER) -> dict[str, Sticker]:
    """Every sticker of ``assets/data/stickers.csv`` by name, with a white edge *border* wide."""
    return {row["name"]: sticker(row["character"], palette(), row["caption"], border=border)
            for row in rows("stickers")}


# %% [markdown]
# The font comes first: one color glyph per sticker, each on the emoji the sticker stands for
# (`assets/data/stickers.csv`). Registered under its family name, it is the last font the theme names, so any
# text in the project falls back to it for the emoji the other fonts lack, and the SVG carries it embedded.

# %%
FONT = sticker_font(rows("stickers"), palette())
svg.registry.font(FONT.to_bytes("otf"), name=FAMILY, replace=True)


# %% [markdown]
# The showcase is a function of its controls: how wide the white edge is, whether the dashed cut lines show,
# and which sticker is sent first in the chat. The stickers, the font, the chat and the sheets come from
# `components/`; the showcase only lays them out.

# %%
def panel(title: str, note: str, body: svg.Element, *, width: float) -> svg.VStack:
    """A rounded card with a heading and a line under it above *body*."""
    return svg.VStack(svg.text(title, font_size=22, font_weight="bold").as_role("sheet.title"),
                      svg.text(note, font_size=14).as_role("sheet.note"), body, gap=8, width=width, padding=24,
                      corner_radius=28, fill="panel")


@svg.widgets.controls(
    border=svg.widgets.Slider(4, 16, step=1, label="white edge"),
    cut_lines=svg.widgets.Toggle(label="cut lines"),
    sent=svg.widgets.Dropdown([row["name"] for row in rows("stickers")], label="sticker sent"),
)
def showcase(doc: svg.Document, *, border: float = BORDER, cut_lines: bool = True,
             sent: str = "tiger") -> svg.Document:
    """The pack on one sheet: the stickers, the font's characters and the chat in a phone."""
    backdrop = doc.rect(0, 0, WIDTH, doc.height).as_role("background")
    pack = stickers(border)
    messages = [dict(row, content=sent) if row["kind"] == "sticker" and index == 1 else row
                for index, row in enumerate(rows("chat"))]
    phone = chat(messages, pack, contact=CONTACT)
    inner = WIDTH - 2 * SIDE - phone.bbox.width - GAP
    body = inner - 48
    stickers_panel = panel("Die-cut stickers", "A white edge and a cut line that hug each drawing and its caption",
                           grid(list(pack.values()), columns=4, size=(body - 3 * 24) / 4, gap=24, cut_lines=cut_lines),
                           width=inner)
    emoji = " ".join(row["emoji"] for row in rows("stickers"))
    font_panel = panel("The emoji font", f"{FAMILY}.otf draws the cast on their emoji: type them and they show up",
                       svg.VStack(svg.text(emoji, font_size=46).as_role("sheet.emoji"),
                                  svg.text(SAMPLE, font_size=22).as_role("sheet.emoji"), gap=14),
                       width=inner)
    title = svg.VStack(svg.text(FAMILY, font_size=40, font_weight="bold").as_role("sheet.title"),
                       svg.text("A sticker pack drawn with svgwriter: stickers, a print sheet, chat PNGs and a "
                                "color emoji font", font_size=16).as_role("sheet.note"), gap=6)
    page = svg.VStack(title, svg.HStack(svg.VStack(stickers_panel, font_panel, gap=GAP), phone, gap=GAP,
                                        align="start"),
                      gap=32, width=WIDTH, padding=(40, SIDE))
    doc += page
    doc.height = backdrop.height = page.bbox.bottom + 16
    doc.embed_fonts()
    return doc


# %% [markdown]
# The other pages: the print sheet (A5, in millimeters), one 512-pixel page per sticker for the messaging
# apps, and the font itself. `svgwriter.toml` gives each its own formats under `[outputs.pages]`: the sheet
# as a PDF/X-4 in CMYK, as a print-then-cut SVG (`cutter="print-then-cut"`: sized in millimeters, every sticker
# a group of its white cut path and its art, ready to flatten in Cricut Design Space) and as a ScanNCut FCM
# file of the cut lines; the stickers as PNGs, the font as OTF and WOFF2 files.

# %%
def sheet(doc: svg.Document) -> svg.Document:
    """The A5 print sheet: every sticker, the art on one layer and the cut lines on a cut layer."""
    page = svg.Document(size="a5")
    page.theme = doc.theme
    return print_sheet(page, list(stickers().values()), title=f"{FAMILY} stickers",
                       note="Cut along the magenta lines on the CutContour layer", margin=8, gap=4)


def app_sticker(name: str) -> Callable[[svg.Document], svg.Document]:
    """A page function drawing the sticker *name* on a 512 square with a clear background, as chat apps take
    stickers: 16 units of room around it."""
    def page(doc: svg.Document) -> svg.Document:
        square = svg.Document(512, 512)
        square.theme = doc.theme
        drawing = square.add(stickers()[name].drawing(shadow=False))
        box = drawing.bbox
        drawing.scale(480 / max(box.width, box.height), about=box.center)
        drawing.align(square, "center")
        return square
    return page


outputs = {"showcase": showcase, "sheet": sheet, **{f"sticker-{row['name']}": app_sticker(row["name"])
                                                    for row in rows("stickers")}, "font": FONT}

# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
