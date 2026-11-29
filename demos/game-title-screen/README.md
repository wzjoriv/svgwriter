# Game title screen

![The game title screen demo's output](../../docs/_static/demos/game-title-screen.gif)

A retro game title screen: **Star Drift** in big letters, the first word on fire and the second in polished
metal, a glowing "Press start" prompt that blinks forever, and a menu of glowing buttons that dim under the pointer and
flash when clicked (in the SVG).

What it shows:

- `svg.effects` on ranges of a line: `title[start:end].effect("fire")` styles only those letters, and the
  title stays live, selectable text.
- `element.effect("neon")` on shapes: each menu button, the effect sized to the button; and the attribute
  form, `prompt.effect.glow(3)`, for a soft filter glow on the prompt.
- `button.interact.button()` for hover and click, and the project's `twinkle` animation for the blinking
  prompt and the stars (`stars.animate.stagger("twinkle")`, each star on its own beat).
- SMIL animation: the SVG plays in a browser, and the same document renders to a GIF.
- A `VStack` laying out the title, tagline, prompt and menu, centred on the page.
- The theme (`theme.toml`, whose roles colour the stars, the prompt and the button labels), components
  (`components/starfield.py`, the starry backdrop with its credit link, and `components/menu.py`) and a
  project animation preset (`animations/twinkle.py`).

Controls (`svgwriter preview` shows them as a form): the `title` text, and dropdowns for the effect of the
`first word`, the `second word` and the `buttons`, picked from `svg.effects`.

Open the notebook, [game-title-screen.ipynb](game-title-screen.ipynb), to see the demo step by step with its pictures; run it to get a panel for the controls.

```
svgwriter preview    # the animated SVG and the GIF
svgwriter build      # output/game-title-screen.svg and output/game-title-screen.gif
```

The GIF renders every frame with filters, so it takes a minute or so; lower `fps` in `svgwriter.toml` for
a quicker draft.
