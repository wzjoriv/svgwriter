# Animal card

![The animal-card demo's output](../../docs/_static/demos/animal-card.gif)

The cards of *Critter Codex*, a made-up trading card game: ten animals (fox, owl, turtle, cat, panda, penguin,
frog, whale, bee, hedgehog) drawn from flat shapes, each with its name, a habitat badge and icon, three stat bars,
a fun fact, its number in the set ("07/10") and a rarity printed in the foil of its border. The same cards then
play on a table in 3D.

What it builds:

- `animal-card-card`: the card with its controls, which deals itself in; on a rare or legendary card a glint of
  light sweeps across it every few seconds.
- `animal-card-fox`, `animal-card-owl`, ... and `animal-card-back`: every card as a flat file of its own, as
  printed, and the back they share. The PDF holds them all, one page each.
- `animal-card-sweep`: a GIF and an animated SVG stepping through five animals while the accent changes.
- `animal-card-table`: the cards in play. A table and play mat seen at a slant, with a zone for each pile and
  slot on both halves (deck, discard, active, habitat and a bench of three); the player's hand fanned in the
  foreground, the opponent's held up across the mat with the backs showing. The loop deals the cards from the
  decks one by one, turns the active card face up, lifts it and sends a glint across it.

What it shows:

- `@svg.widgets.controls` on a page function: `svgwriter preview` shows the controls as a form and redraws
  the card as they move; `svgwriter build` uses their starting values.
- A dict entry (`outputs` in `main.py`): each page is named by its key, so one project writes the card, a file
  per animal, the back and both animations.
- Drawings built the way a designer builds them: each animal is one module in `components/animals/` whose
  `draw(doc)` starts from one main shape (the fox's brow, the cat's head, the whale's body) and derives the rest
  from it. Ears and tufts stand on points of its outline (`shape.at(t)`), one side is mirrored into a pair
  (`flip_x`), and the parts come from boolean operations: the bee's stripes and the penguin's heart-shaped front
  are the body intersected (`&`) with bands and circles, the frog's head is the union (`|`) of its face and eye
  bumps, the shade on each body's far side is the body minus (`-`) a copy moved toward the light, and inner ears
  are the ear shrunk with `offset`. The hedgehog's spines are its back's outline zigzagged (`zigzag`), and smiles
  are pieces of circles (`between`). The package collects the modules into `DRAWINGS` by name. The habitat icons
  and the emblem on the back (four pointed leaves, each two circles intersected) are built the same way.
- Data in assets: the card text (habitat, rarity, stats, fun fact) is one row per animal in
  `assets/data/animals.csv`, read in `main.py`; the row order numbers the set. Adding an animal is one drawing
  module and one row.
- The card (`components/card/`) as nested layouts: the face is a `VStack` with its fill, stroke, corner radius
  and shadow; an `HStack` with a `Spacer` for the name and the badge (an `Overlay` around the habitat icon and
  its name); the drawing fitted into an `Overlay` panel; the fun fact as a `TextBlock` that wraps by measured
  width; the foil border as a `gradients.metallic` stroke, and the glint as a clipped band that `animate.translate`
  repeats forever. The back is drawn once, in `back.py`.
- The table (`components/table/`) in 3D: `svg.scene3d` renders the table, the mat and the deck piles once; every
  card, zone outline and label is drawn flat and mapped onto its spot in the world with an affine transform from
  `View3D.project`, so the cards stay vector. Shadows are the projected footprints, blurred. The opponent's
  fanned hand is an `Arc3D` of empty nodes, each card mapped onto where its node ends up.
- `svg.sweep` for both animations: the card stepped over its controls, and the table stepped over the clock of
  its timeline (`animations/table.py`). The table keeps the same elements on every frame and only moves them,
  so the animated SVG animates each card instead of storing every frame.
- The theme (card stock, ink, fonts and the `fine` role in `theme.toml`) and a project animation preset
  (`animations/deal.py`, built from `slide_in` and `fade_in`).

Controls: animal (a menu), accent color, corner radius and rarity (as printed, or common, rare, legendary); the
notebook adds `svg.explore` and stills of other cards.

Open the notebook, [animal-card.ipynb](animal-card.ipynb), to see the demo step by step with its pictures; run it
to get a panel for the controls.

```console
$ svgwriter preview    # the card with its controls, live
$ svgwriter build      # output/animal-card-{card,fox,...,back}.{svg,png}, animal-card.pdf,
                       # output/animal-card-sweep.{svg,gif,...} and output/animal-card-table.{svg,gif,...}
```
