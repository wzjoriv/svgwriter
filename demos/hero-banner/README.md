# Hero banner

![The hero banner demo's output](../../docs/_static/demos/hero-banner.gif)

A website hero banner: a headline, a line of text and a "Get started" button beside gooey metaballs that
drift, stretch bridges when they come close, merge and split apart again, on a seamless four-second loop.
The SVG goes on the page (it loops by itself, and the button dims on hover and flashes when pressed); the GIF
is for previews and social posts.

What it shows:

- `svg.filters.goo` on a group: it blurs the circles together and sharpens the edge again.
- `drift`, a project behaviour in `animations/` (registered with `@svg.registry.behavior`, the registry
  `svg.registry.behavior`), attached with `self.attach`, which checks its options; each loop is a whole number of turns, so the animation repeats without a seam.
- A shared gradient in page units (`components/goo.py`), so every blob keeps its colour as it moves.
- Components: `components/goo.py` draws the blobs and their glint, `components/hero_copy.py` the headline
  block and the call-to-action button (`headline_block`, `cta_button`), so `main.py` only places them.
- The theme (`theme.toml`): palette entries (`accent`, `glint`, `on_accent`) and roles colour the button,
  its label and the glint, so `main.py` holds no colours.
- Baking: the SVG output turns the Python motion into SMIL and plays in a browser like the GIF.
- `button.interact.button()`: the call-to-action responds to the pointer without any script.

Controls (`svgwriter preview` shows them as a form): the number of blobs, how far they reach for each other (`gooeyness`, the goo filter's melt), the `speed` of the loop, and the `headline` and `button` text. The defaults give the five-blob, four-second loop.

Open the notebook, [hero-banner.ipynb](hero-banner.ipynb), to see the demo step by step with its pictures; run it to get a panel for the controls.

```
svgwriter preview    # the GIF and the animated SVG
svgwriter build      # output/hero-banner.gif and output/hero-banner.svg
```
