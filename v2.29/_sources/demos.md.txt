# Demos

The [`demos/`](https://github.com/wzjoriv/svgwriter/tree/main/demos) folder holds complete design projects. Each
one is an ordinary project, as `svgwriter new` makes them, and uses several features together. Open a demo's
folder and run `svgwriter preview` to see it live with its controls, or `svgwriter build` to write its outputs
into `output/`. Every demo also has a Jupyter notebook beside its `main.py` that walks through the code cell by
cell. See {doc}`guides/projects` for how projects work.

::::{container} demo-grid

:::{container} demo-card
**[Animal card](https://github.com/wzjoriv/svgwriter/tree/main/demos/animal-card)**

```{svg-figure} animal-card
:alt: An animal trading card
```

```{svg-figure} animal-card-sweep
:alt: The card sweeping through the animals
```

A trading card for an animal drawn from flat shapes, with a menu of ten animals, swatches for the accent
colour, a corner radius slider, stat bars and a fun fact, and a sweep through the animals as a GIF.
Outputs: SVG, PNG, PDF and GIF.
[Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/animal-card/animal-card.ipynb).
:::

:::{container} demo-card
**[Keyboard kit](https://github.com/wzjoriv/svgwriter/tree/main/demos/keyboard-kit)**

```{svg-figure} keyboard-kit
:alt: A mechanical keyboard; its keys type the badge's word
```

A mechanical keyboard built from `VStack`, `HStack` and `Grid`, with key layouts (60% to full-size, numpad,
ortholinear) read from CSV files, three themes and controls for the layout, keycaps, legends, sizes and
backlight. Outputs: SVG (the keys type the badge's word) and PNG.
[Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/keyboard-kit/keyboard-kit.ipynb).
:::

:::{container} demo-card
**[Game title screen](https://github.com/wzjoriv/svgwriter/tree/main/demos/game-title-screen)**

```{svg-figure} game-title-screen
:alt: A retro game title screen with fire and metal title words and glowing menu buttons
```

A retro title screen whose two title words carry their own effects (still selectable text), a blinking
"Press start" and menu buttons that glow and respond to hover and click. Outputs: animated SVG and GIF.
[Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/game-title-screen/game-title-screen.ipynb).
:::

:::{container} demo-card
**[Solar System lesson](https://github.com/wzjoriv/svgwriter/tree/main/demos/solar-system-lesson)**

```{svg-figure} solar-system-lesson-Planets
:alt: The eight planets with their orbits to scale
```

A four-slide classroom lesson written as `Scene` classes: goals, the orbits to scale, the Sun beside
Betelgeuse, and a quiz whose answers appear on click. Outputs: an animated SVG and a GIF per slide, and one
PowerPoint deck with slide effects and click triggers.
[Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/solar-system-lesson/solar-system-lesson.ipynb).
:::

:::{container} demo-card
**[Hero banner](https://github.com/wzjoriv/svgwriter/tree/main/demos/hero-banner)**

```{svg-figure} hero-banner
:alt: A website hero banner with gooey blobs
```

A website banner: a headline and a "Get started" button beside blobs that merge and split under a goo
filter on a seamless loop, with controls for the blobs, speed and text. Outputs: GIF and animated SVG.
[Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/hero-banner/hero-banner.ipynb).
:::

:::{container} demo-card
**[Beach clean-up poster](https://github.com/wzjoriv/svgwriter/tree/main/demos/beach-cleanup-poster)**

```{svg-figure} beach-cleanup-poster
:alt: An A4 poster inviting people to a beach clean-up
```

An A4 print poster drawn in millimetres, with gradients, patterns, a route with markers, drawn icons and a
schedule read from CSV. Outputs: a true-size PDF, a 300 dpi PNG and an SVG.
[Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/beach-cleanup-poster/beach-cleanup-poster.ipynb).
:::

::::

Each demo's `output/` folder holds its built files, so you can open the results without running anything.
The pictures on this page are built from the demos by `python scripts/dev.py svgwriter gallery`.
