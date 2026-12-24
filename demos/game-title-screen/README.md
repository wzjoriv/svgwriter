# Game title screen

![The game title screen demo's output](../../docs/_static/demos/game-title-screen.gif)

The title screen of a made-up retro adventure, **Ember Keep**: a moonlit night drawn in parallax layers, a
castle on its hill, pines and grass scrolling past, and a pixel knight with a waving banner standing beside the
menu. The first word of the title burns and the second is polished metal, the cursor blinks by the chosen
entry, and "PRESS START" pulses forever.

What it shows:

- A project split like a real one: `components/layers/` (one module per parallax layer), `components/sprites/`
  (the knight and the cursor), `components/ui/` (title, menu, prompt) and `main.py`, which composes them.
- `svg.batch`: the stars are one `svg.batch.circles`, twinkling through `batch.animate` with a `stagger`
  and a per-star dimness; the sprites are `svg.batch.rects` built from rows of characters
  (`components/pixels.py`), and the pines one `svg.batch.polygons`.
- Pixel art built from shapes: the moon is a disc, its rim (the disc minus itself moved) and craters placed along
  its outline, turned into pixels by testing each pixel's center with `contains` (`pixelate` in
  `components/pixels.py`); the castle is a keep with walls and towers set `left_of` and `right_of` it, and every
  layer stands on one grass line given as a share of the panel height.
- `svg.effects` on ranges of a line: `line[start:end].effect("fire")` styles only those letters, and the
  title stays live, selectable text.
- Layout and placement: a `VStack` centers the title, the menu window and the prompt on the panel with
  `place(..., at="center")`; the knight keeps to the menu's left with `left_of(window, keep=True)` and stands on the grass, and the
  version tag sits at the panel's bottom-left with `place(frame.bottom_left + (24, -18), at="bottom_left")`.
- Project animation presets (`animations/`): `scroll` slides a tiled layer by whole periods so the loop has
  no seam (the ground runs three times as fast as the pines), `flip` swaps sprite frames, and `twinkle`
  dims and brightens. Everything is SMIL: the SVG plays in a browser and the same document renders to a GIF.
- The theme (`theme.toml`), whose roles color every layer and set the fonts of the title, tagline, menu and
  prompt.

Controls (`svgwriter preview` shows them as a form): the `title` text, dropdowns for the effect of the
`first word` and the `second word`, and the `banner` color.

Open the notebook, [game-title-screen.ipynb](game-title-screen.ipynb), to see the demo step by step with its pictures; run it to get a panel for the controls.

```console
$ svgwriter preview    # the animated SVG and the GIF
$ svgwriter build      # output/game-title-screen.svg and output/game-title-screen.gif
```

The GIF records one six-second loop at 8 frames a second, so a build takes about a minute.
