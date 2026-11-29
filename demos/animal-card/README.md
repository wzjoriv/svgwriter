# Animal card

![The animal-card demo's output](../../docs/_static/demos/animal-card.png)

A trading card for an animal: one of ten (fox, owl, turtle, cat, panda, penguin, frog, whale, bee, hedgehog) drawn from flat shapes, its name, a habitat badge,
three stat bars and a fun fact on a rounded card.

What it shows:

- `@svg.widgets.controls` on a page function: `svgwriter preview` shows the controls as a form and redraws
  the card as they move; `svgwriter build` uses their starting values.
- Drawings from plain shapes: each animal is one module in `components/animals/` whose `draw(doc)` uses a few
  polygons, circles, ellipses and paths in a 120 x 120 box, placed and scaled into the card's panel with one
  group transform. The package collects the modules into `DRAWINGS` by name.
- Data in assets: the card text (habitat, stats, fun fact) is one row per animal in `assets/data/animals.csv`,
  read in `main.py`. Adding an animal is one drawing module and one row.
- The theme (card stock, ink and fonts in `theme.toml`) and a project animation preset (`animations/deal.py`).
- `svg.sweep`: the same function stepped over time, written as a GIF and an animated SVG.

Controls: animal (a menu), accent colour and corner radius; the notebook adds `svg.explore` and stills of other cards.

Open the notebook, [animal-card.ipynb](animal-card.ipynb), to see the demo step by step with its pictures; run it to get a panel for the controls.

```
svgwriter preview    # the card with its controls, live
svgwriter build      # output/animal-card.{svg,png,pdf,gif} and output/animal-card-sweep.{svg,gif,...}
```
