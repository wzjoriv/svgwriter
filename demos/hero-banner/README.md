# Hero banner

![The hero banner demo's output](../../docs/_static/demos/hero-banner.gif)

A home page for a made-up product, Driftwell: a nav bar, a hero with a headline, a line of text and a "Get started"
button beside gooey metaballs, three feature cards, a strip of numbers beside a chart, two quotes over a closing
call to action, and a footer. The blobs drift, stretch bridges when they come close, merge and split apart again,
on a seamless four-second loop. The HTML page opens in a browser with real links and hover effects; the SVG goes
on another page (it loops by itself); the GIF is for previews and social posts.

What it shows:

- Layouts composing a whole page: `VStack` for the page and its sections, `HStack` for the nav and the card
  rows, `Overlay` for the pill buttons and the hero band, `TextBlock` for wrapped text, `Callout` for the quotes.
- `element.link(...)` on the nav, the cards, the buttons and the footer, so the HTML output is clickable; the
  GIF cannot link or react to the pointer, which `expected_losses` says.
- `svg.filters.goo` on a group: it blurs the circles together and sharpens the edge again.
- `drift`, a project per-frame animation in `animations/` (registered with
  `@svg.registry.animation(per_frame=True)`), attached with `self.attach`, which checks its options; each loop is a
  whole number of turns, so the animation repeats without a seam.
- A shared gradient in page units (`components/goo.py`), so every blob keeps its color as it moves; around the
  large blob, orbit rings (a circle minus a smaller one) carry small moons placed on their outlines with `at`,
  and the glint sits halfway in from the blob's upper-left rim. The logo's drop is a circle joined (`|`) with a
  square standing on one corner at its center, and the footer reuses the logo beside the link columns.
- Components, one file per section: `nav.py`, `hero.py`, `goo.py`, `features.py`, `stats.py` (with `svg.charts.Area`),
  `testimonials.py` and `footer.py`; `main.py` only stacks them.
- The theme (`theme.toml`): palette entries and roles (`card`, `panel`, `band`, `button`, `nav.link`, ...) hold every
  color, so `main.py` and the components hold none.
- Baking: the SVG output turns the Python motion into SMIL and plays in a browser like the GIF.
- `interact.button()` and `interact.hover()`: buttons, links and cards respond to the pointer without any script.

Controls (`svgwriter preview` shows them as a form): the number of blobs, how far they reach for each other
(`gooeyness`, the goo filter's melt), the `speed` of the loop, and the `headline`, `button` and `product` text.

Open the notebook, [hero-banner.ipynb](hero-banner.ipynb), to see the demo step by step with its pictures; run it to get a panel for the controls.

```console
$ svgwriter preview    # the page, the animated SVG and the GIF
$ svgwriter build      # output/hero-banner.html, .svg and .gif
```
