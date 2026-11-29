# Demos

The [`demos/`](https://github.com/wzjoriv/svgwriter/tree/main/demos) folder holds complete design projects.
Each one is an ordinary project, as `svgwriter new` makes them: `svgwriter.toml`, `main.py`, `theme.toml`,
`components/`, `animations/` and `assets/`, and each uses several features together. Open a demo's folder
and run `svgwriter preview` to see it live (with its controls, where it has them), or `svgwriter build` to
write its outputs into `output/`. The [`examples/`](https://github.com/wzjoriv/svgwriter/tree/main/examples)
stay short scripts about one topic each; see {doc}`guides/projects` for how projects work.

Every demo also has a Jupyter notebook beside its `main.py`, named after the demo (`<name>/<name>.ipynb`), that
shows the code cell by cell with pictures, a panel for the demo's controls when run, and stills for other
values. `python scripts/dev.py svgwriter demo-notebooks build` writes them.

## Animal card

```{svg-figure} animal-card
:alt: An animal trading card
```

```{svg-figure} animal-card-sweep
:alt: The card sweeping through the animals
```

[`demos/animal-card`](https://github.com/wzjoriv/svgwriter/tree/main/demos/animal-card): a trading card for an
animal drawn from flat shapes, with a menu of ten animals (one drawing module and one CSV row each), swatches for the accent colour and a corner radius
slider (`@svg.widgets.controls`), a habitat badge, stat bars and a fun fact, and a sweep through the animals
written as a GIF. Outputs: SVG, PNG, PDF and GIF. [Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/animal-card/animal-card.ipynb).

## Keyboard kit

```{svg-figure} keyboard-kit
:alt: A mechanical keyboard; its keys type the badge's word
```

[`demos/keyboard-kit`](https://github.com/wzjoriv/svgwriter/tree/main/demos/keyboard-kit): a mechanical
keyboard from `VStack`, `HStack` and `Grid`, with the key layouts (60%, 65%, 75%, TKL, full-size, numpad,
ortholinear) read from CSV files in `assets/data/`, three theme files and controls for the theme, layout, ISO
or ANSI, keycap profile, accent keys and colour,
badge and typed word, legend font, weight, size and position, shifted legends, key size and gap, keycap and
case radius, case padding and backlight. Outputs: SVG (the keys type the badge's word) and PNG.
[Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/keyboard-kit/keyboard-kit.ipynb).

## Game title screen

```{svg-figure} game-title-screen
:alt: A retro game title screen with fire and metal title words and glowing menu buttons
```


[`demos/game-title-screen`](https://github.com/wzjoriv/svgwriter/tree/main/demos/game-title-screen): a retro game title screen
whose two title words carry their own effects (still selectable text), a blinking "Press start" and menu
buttons that glow and respond to hover and click, with controls for the title and each effect. Outputs: an
animated SVG and a GIF. [Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/game-title-screen/game-title-screen.ipynb).

## Solar System lesson

```{svg-figure} solar-system-lesson-Planets
:alt: The eight planets with their orbits to scale
```


[`demos/solar-system-lesson`](https://github.com/wzjoriv/svgwriter/tree/main/demos/solar-system-lesson): a four-slide
classroom lesson on the Solar System as `Scene` classes: a title slide with the lesson's goals, the planets'
orbits to scale, the Sun beside Betelgeuse with 100 Suns counted up, and a quiz whose answers appear when their
question is clicked. A shared `LessonSlide` base in `scenes/` gives every slide its size, background,
heading and time scale. Outputs: an animated SVG and a GIF per slide and one PowerPoint deck
(`pptx = { deck = true }`) with slide effects and click triggers for the quiz. [Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/solar-system-lesson/solar-system-lesson.ipynb).

## Hero banner

```{svg-figure} hero-banner
:alt: A website hero banner with gooey blobs
```


[`demos/hero-banner`](https://github.com/wzjoriv/svgwriter/tree/main/demos/hero-banner): a website hero banner: a headline
and a "Get started" button (hover and click in the SVG) beside metaballs that merge and split under the goo filter, moved by a project behaviour on a seamless loop, with controls for the number of blobs, their gooeyness, the speed, the headline and the button text. Outputs: GIF and animated SVG. [Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/hero-banner/hero-banner.ipynb).

## Beach clean-up poster

```{svg-figure} beach-cleanup-poster
:alt: An A4 poster inviting people to a beach clean-up
```


[`demos/beach-cleanup-poster`](https://github.com/wzjoriv/svgwriter/tree/main/demos/beach-cleanup-poster): an A4 print poster drawn in
millimetres: an invitation to a beach clean-up with gradients, patterns, a route with markers, drawn icons of what to bring and a schedule read from CSV, and controls for the theme, an accent hue shift and the event's title, date, time and place. Outputs: a true-size
PDF, a 300 dpi PNG and an SVG. [Notebook](https://github.com/wzjoriv/svgwriter/blob/main/demos/beach-cleanup-poster/beach-cleanup-poster.ipynb).

Each demo's `output/` folder holds its built SVG, PDF, PNG and PowerPoint files, so you can open the results
without running anything (`python scripts/dev.py svgwriter demo-outputs build` rebuilds them). The pictures on this page are built from the demos by `python scripts/dev.py svgwriter gallery`.
