# Keyboard kit

![The keyboard-kit demo's output](../../docs/_static/demos/keyboard-kit.png)

A mechanical keyboard built from layout groups, with a control for every design decision: the theme (light,
dark, retro), the layout (60%, 65%, 75%, TKL, full-size with numpad, a
standalone numpad, ortholinear) in ANSI or ISO, the keycap profile (flat, low, high), the accent color and
which keys take it (WASD, arrows, home row, modifiers), the badge text and the word the keys type, the
legend font, weight, size and position, the shifted legends, the key size and gap, the keycap and case
corner radius, the case padding, and a backlight with its color. Below the flat layout, a 3D product shot
shows the same keyboard from above and to the left, on a soft shadow.

What it shows:

- Data, not code: each layout is a CSV in `assets/data/` (row, legends, width and height in key units,
  kind, or `gap` for the space between clusters), so a new layout is a new file. The ISO toggle reshapes any
  ANSI layout in code: a two-row Enter, a `#` key and a short left Shift.
- `Grid` and stacks: the keys sit on a quarter-unit `Grid` (a 2.25u key spans nine columns, the numpad's
  `+` and `Enter` span two rows), each keycap is a one-cell `Grid` whose background is the cap's sides and
  whose child is the top face, a `VStack` of legends, so every cap stretches to its cell and keeps its
  shading. The case stacks the badge strip above the key well. Legends that would not fit their cap
  are set smaller, and in the top-left position every cap keeps the same inset, so a row's first lines
  share one baseline.
- 3D with `scene3d` (`components/product.py`): each keycap is two rounded, tapered blocks (a `Mesh` built
  from a ring of corner points) on a plate in a rounded case, tilted to a typing angle and seen through a
  `PerspectiveCamera`. The legends are the flat keyboard's own `legends` stacks, mapped onto each cap's top
  face with `View3D.project`, which also places the badge text and the blurred contact shadow. The three
  status lights are a `Stack3D` row.
- `@svg.widgets.controls` with `ThemePicker`, `Segmented`, `Dropdown`, `SwatchPicker`, `Slider`, `Toggle`,
  `ColorPicker` and `TextInput`; the function's keyword defaults are the starting values, so no control repeats one.
- Theme files listed under `[themes]` in `svgwriter.toml` (`theme.toml`, `theme-dark.toml`, and
  `theme-retro.toml`, which extends `theme.toml`) for the case and keycap colors, a glow
  filter for the backlight, and the built-in `press` animation preset, which presses the keys
  of the typed word one after another in the SVG (the PNG and PDF show the keyboard at rest).

The badge name lives in one place, `BRAND` in `main.py`. Every parameter of `keyboard_kit` is a control,
so `svgwriter preview` and `project.explore` offer them all; the notebook also shows stills of other themes
and layouts.

Open the notebook, [keyboard-kit.ipynb](keyboard-kit.ipynb), to see the demo step by step with its
pictures; run it to get a panel for the controls.

```console
$ svgwriter preview    # the keyboard with its controls, live
$ svgwriter build      # output/keyboard-kit.{svg,png}
```
