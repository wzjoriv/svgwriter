"""# Animal card

The cards of *Critter Codex*, a made-up trading card game: ten animals drawn from flat shapes, each with its
habitat, stats, a fun fact, a number in the set and a rarity printed in the foil of its border. The project
builds the card with its controls, every card as a flat file of its own, the card back, a sweep through the
animals, and the cards in play on a table in 3D.
"""

# %%
import csv
from collections.abc import Callable
from functools import cache
from pathlib import Path

from animations import deal
from animations import table as timeline
from components import DRAWINGS, MARGIN, RARITIES, Animal, card_back, card_face
from components.card import glint, is_foil
from components.table import FRAME, Deal, Hands, table_scene

import svgwriter as svg

DATA = svg.Project.current().asset("data/animals.csv")
"""The card data; ``asset`` finds it from the project folder whatever the current folder is."""
STATS = ("speed", "size", "smarts")


def load_animals(path: Path = DATA) -> dict[str, Animal]:
    """Read the card data, one row per animal, numbered in file order, with its drawing from ``components/animals``."""
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    return {row["name"]: Animal(row["habitat"], {stat: int(row[stat]) for stat in STATS}, row["fact"],
                                DRAWINGS[row["name"]], f"{index:02d}/{len(rows):02d}", row["rarity"])
            for index, row in enumerate(rows, start=1)}


ANIMALS = load_animals()

ACCENTS = {"teal": "#0d9488", "sky": "#0284c7", "violet": "#7c3aed", "rose": "#e11d48", "amber": "#d97706"}
ASPECT = 1.4
"""Trading cards are 63 x 88 mm."""
WIDTH = 240
HEIGHT = WIDTH * ASPECT
RADIUS = 16

# %% [markdown]
# The card is a function of its controls. The text of each card comes from `assets/data/animals.csv`; the
# drawings (one module per animal), the habitat icons, the stat bars, the foil and the face come from
# `components/card/`. The face is one `VStack`, so nothing is placed by hand. A rare card has a silver foil
# border and a legendary one a gold border; both get a holographic art panel and a glint of light that
# sweeps across the card every few seconds in the SVG. The glint joins after the page is fitted to the card,
# so the band waiting off the card's edge does not widen the page.

# %%
@svg.widgets.controls(
    animal=svg.widgets.Dropdown(list(ANIMALS)),
    accent=svg.widgets.SwatchPicker(ACCENTS),
    radius=svg.widgets.Slider(0, 24, step=1, label="corner radius"),
    rarity=svg.widgets.Dropdown(["as printed", *RARITIES]),
)
def card(doc: svg.Document, *, animal: str = "Fox", accent: str = "#0d9488", radius: float = RADIUS,
         rarity: str = "as printed") -> svg.Document:
    """Draw the card into *doc* and size the page to it, with a clear margin around it."""
    printed = ANIMALS[animal].rarity if rarity == "as printed" else rarity
    face = doc.add(svg.Group(card_face(animal, ANIMALS[animal], svg.Color.from_string(accent), width=WIDTH,
                                       height=HEIGHT, radius=radius, rarity=printed)))
    face.animate.pipe(deal)
    doc.fit_to_content(padding=MARGIN)
    if is_foil(printed):
        face.add(glint(WIDTH, HEIGHT, radius))
    return doc


# %% [markdown]
# Every card also comes out as a flat file of its own, as a printer would want it (still, without the glint):
# a page function per animal, plus the back that every card shares.

# %%
def flat_card(animal: str) -> Callable[[svg.Document], svg.Document]:
    """A page function that draws *animal*'s card as printed, with its own accent."""
    def page(doc: svg.Document) -> svg.Document:
        doc.add(card_face(animal, ANIMALS[animal], accent_of(animal), width=WIDTH, height=HEIGHT, radius=RADIUS,
))
        return doc.fit_to_content(padding=MARGIN)
    return page


def back(doc: svg.Document) -> svg.Document:
    """The card back, on a page sized to the card: its pattern runs past the edge, cut off by a clip."""
    doc.add(card_back(width=WIDTH, height=HEIGHT, radius=RADIUS).translate(MARGIN, MARGIN))
    doc.width, doc.height = WIDTH + 2 * MARGIN, HEIGHT + 2 * MARGIN
    return doc


def accent_of(animal: str) -> svg.Color:
    """The accent an animal's card is printed with: the swatches in turn, down the card list."""
    colors = list(ACCENTS.values())
    return svg.Color.from_string(colors[list(ANIMALS).index(animal) % len(colors)])


# %% [markdown]
# The table: a 3D table and play mat from `svg.scene3d`, seen at a slant. The cards stay vector: each one is
# drawn flat, then mapped onto its spot in the world with an affine transform taken from `View3D.project`, and
# its shadow is the projected footprint, blurred. The timeline in `animations/table.py` deals the cards from
# the decks one by one, turns the active card face up, lifts it and sends a glint across it.

# %%
DEALS = [Deal(False, "active", "Whale", False), Deal(True, "active", "Owl", False),
         Deal(False, "bench 1", "Fox", True), Deal(True, "bench 1", "Turtle", True),
         Deal(False, "bench 2", "Frog", True), Deal(True, "bench 2", "Cat", True),
         Deal(False, "bench 3", "Bee", True), Deal(True, "bench 3", "Hedgehog", True)]
TABLE_WIDTH = 960
"""Width of the table picture; it is drawn at the stage's size and scaled to this."""
HANDS = Hands(player=["Owl", "Panda", "Penguin", "Cat", "Turtle"], opponent_count=5, discards=("Hedgehog", "Frog"))


@cache
def _art(name: str) -> svg.Element:
    if name == "back":
        return card_back(width=WIDTH, height=HEIGHT, radius=RADIUS)
    return card_face(name, ANIMALS[name], accent_of(name), width=WIDTH, height=HEIGHT, radius=RADIUS,
                     shadow=None)


def art(name: str) -> svg.Element:
    """A fresh copy of a card's drawing: an animal's front, or ``"back"``."""
    return _art(name).copy()


def table(doc: svg.Document, *, t: float = timeline.LOOP) -> svg.Document:
    """The table *t* seconds into its loop, on a page of its own size (*doc* is not used)."""
    scene = table_scene(t, art, DEALS, HANDS, width=WIDTH, height=HEIGHT,
                        glint=lambda at: glint(WIDTH, HEIGHT, RADIUS, at=at))
    page = svg.Document(TABLE_WIDTH, TABLE_WIDTH * FRAME[1] / FRAME[0])
    page.add(scene.scale(TABLE_WIDTH / FRAME[0], about=(0, 0)))
    return page


# %% [markdown]
# The sweep steps through five of the animals while the accent color changes, and the table plays its loop;
# the project builds both as GIFs and animated SVGs next to the card pages.

# %%
sweep = svg.sweep(card, animal=["Fox", "Owl", "Panda", "Whale", "Penguin"], accent=list(ACCENTS.values()), duration=5,
                  fps=12, name="sweep")
table_loop = svg.sweep(table, t=(0, timeline.LOOP), duration=timeline.LOOP, fps=10, name="table")
outputs = {"card": card, **{name.lower(): flat_card(name) for name in ANIMALS}, "back": back,
           "sweep": sweep, "table": table_loop}

# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
