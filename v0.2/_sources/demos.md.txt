# Demos

The [`demos/`](https://github.com/wzjoriv/vecscript/tree/main/demos) folder holds complete design projects. Each
one is an ordinary project, as `vecscript new` makes them, and uses several features together. Open a demo's
folder and run `vecscript preview` to see it live with its controls, or `vecscript build` to write its outputs
into `output/`. Every demo also has a Jupyter notebook beside its `main.py` that walks through the code cell by
cell. See {doc}`guides/projects` for how projects work.

::::{container} demo-grid

:::{container} demo-card
(animal-card)=
**[Animal card](https://github.com/wzjoriv/vecscript/tree/main/demos/animal-card)**

```{svg-figure} animal-card-table
:alt: Animal trading cards in play on a 3D table: a play mat with marked zones, cards dealt to them, a hand fanned in front and the opponent's hand held up across the mat
```

The cards of a made-up trading card game, drawn from flat shapes: ten animals with a habitat icon, stat bars, a fun fact, a card number and a rarity shown by a plain, silver or gold foil border, with a glint that sweeps across the foil cards. The same cards then play on a 3D table, dealt one by one onto a marked play mat while they stay vector.

Outputs: SVG, PNG and PDF for the card and every card on its own, and the sweep and the table as GIF and animated SVG · [Notebook](https://github.com/wzjoriv/vecscript/blob/main/demos/animal-card/animal-card.ipynb)
:::

:::{container} demo-card
(keyboard-kit)=
**[Keyboard kit](https://github.com/wzjoriv/vecscript/tree/main/demos/keyboard-kit)**

```{svg-figure} keyboard-kit
:alt: A mechanical keyboard, flat and as a 3D product shot; its keys type the badge's word
```

A mechanical keyboard laid out with stacks and grids from CSV key layouts, in three themes, with controls for keycaps and backlight, and the same keyboard as a 3D product shot.

Outputs: SVG (the keys type a word) and PNG · [Notebook](https://github.com/wzjoriv/vecscript/blob/main/demos/keyboard-kit/keyboard-kit.ipynb)
:::

:::{container} demo-card
(game-title-screen)=
**[Game title screen](https://github.com/wzjoriv/vecscript/tree/main/demos/game-title-screen)**

```{svg-figure} game-title-screen
:alt: A retro knight adventure title screen: a moonlit castle, scrolling pines, a fire and metal title and a pixel knight beside the menu
```

The title screen of a made-up knight adventure: a parallax night with a castle and scrolling pines, a fire and metal title that stays selectable text, a pixel knight with a banner beside the menu and a blinking "Press start".

Outputs: animated SVG and GIF · [Notebook](https://github.com/wzjoriv/vecscript/blob/main/demos/game-title-screen/game-title-screen.ipynb)
:::

:::{container} demo-card
(solar-system-lesson)=
**[Solar System lesson](https://github.com/wzjoriv/vecscript/tree/main/demos/solar-system-lesson)**

```{svg-figure} solar-system-lesson-Orbits3D
:alt: The eight planets as shaded spheres on tilted orbit rings
```

A five-slide classroom lesson written as scenes: goals, the orbits to scale, the planets in 3D, the Sun beside Betelgeuse, and a quiz answered on click.

Outputs: animated SVG, GIF and PowerPoint · [Notebook](https://github.com/wzjoriv/vecscript/blob/main/demos/solar-system-lesson/solar-system-lesson.ipynb)
:::

:::{container} demo-card
(hero-banner)=
**[Hero banner](https://github.com/wzjoriv/vecscript/tree/main/demos/hero-banner)**

```{svg-figure} hero-banner
:alt: A product home page with a gooey animated hero
```

A website banner with a headline and a button beside blobs that merge and split under a goo filter, on a seamless loop.

Outputs: GIF and animated SVG · [Notebook](https://github.com/wzjoriv/vecscript/blob/main/demos/hero-banner/hero-banner.ipynb)
:::

:::{container} demo-card
(beach-cleanup-poster)=
**[Beach clean-up poster](https://github.com/wzjoriv/vecscript/tree/main/demos/beach-cleanup-poster)**

```{svg-figure} beach-cleanup-poster
:alt: An A4 poster inviting people to a beach clean-up
```

An A4 print poster in millimeters with gradients, patterns, a marked route, drawn icons and a schedule read from CSV.

Outputs: true-size PDF, 300 dpi PNG and SVG · [Notebook](https://github.com/wzjoriv/vecscript/blob/main/demos/beach-cleanup-poster/beach-cleanup-poster.ipynb)
:::

:::{container} demo-card
(weather-app)=
**[Weather app](https://github.com/wzjoriv/vecscript/tree/main/demos/weather-app)**

```{svg-figure} weather-app
:alt: A weather app concept: three phone screens with today's weather, the week ahead and a rain radar, above an hourly chart and a 3D map of the region colored by temperature
```

A weather app concept: phone screens with drawn icons, a week of temperature range bars and a rain radar, an hourly chart with rain on a second axis, and a 3D height-field map colored by temperature with its towns pinned on it. Rain falls and drifts on a seamless loop.

Outputs: animated SVG, web page (drag the radar's time line), GIF and PNG · [Notebook](https://github.com/wzjoriv/vecscript/blob/main/demos/weather-app/weather-app.ipynb)
:::

:::{container} demo-card
(sticker-pack)=
**[Sticker pack](https://github.com/wzjoriv/vecscript/tree/main/demos/sticker-pack)**

```{svg-figure} sticker-pack-showcase
:alt: Eight die-cut stickers with dashed cut lines, the same characters as emoji in running text, and a chat in a phone where two of them are sent as stickers
```

Eight original characters as a sticker pack: die-cut stickers whose white edge and cut line follow each drawing, a CMYK print sheet with the cut lines on their own layer, 512-pixel PNGs for chat apps, and a color emoji font that draws the cast on their emoji, all shown in a chat inside a phone.

Outputs: SVG and PNG showcase, PDF/X-4 print sheet, sticker PNGs, OTF and WOFF2 font · [Notebook](https://github.com/wzjoriv/vecscript/blob/main/demos/sticker-pack/sticker-pack.ipynb)
:::

::::

Each demo's `output/` folder holds its built files, so you can open the results without running anything.
The pictures on this page are built from the demos by `python scripts/dev.py vecscript gallery`.
