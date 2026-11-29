# Keyboard kit

![The keyboard-kit demo's output](../../docs/_static/demos/keyboard-kit.png)

A mechanical keyboard built from layout groups, with a control for every design decision: the theme (light,
dark, retro), the layout (60%, 65%, 75%, TKL, full-size with numpad, a
standalone numpad, ortholinear) in ANSI or ISO, the keycap profile (flat, low, high), the accent colour and
which keys take it (WASD, arrows, home row, modifiers), the badge text and the word the keys type, the
legend font, weight, size and position, the shifted legends, the key size and gap, the keycap and case
corner radius, the case padding, and a backlight with its colour.

What it shows:

- Data, not code: each layout is a CSV in `assets/data/` (row, legends, width and height in key units,
  kind, or `gap` for the space between clusters), so a new layout is a new file. The ISO toggle reshapes any
  ANSI layout in code: a two-row Enter, a `#` key and a short left Shift.
- `Grid` and stacks: the keys sit on a quarter-unit `Grid` (a 2.25u key spans nine columns, the numpad's
  `+` and `Enter` span two rows), each keycap is a one-cell `Grid` whose background is the cap's sides and
  whose child is the top face, a `VStack` of legends, so every cap stretches to its cell and keeps its
  shading. The case stacks the badge strip above the key well.
- `@svg.widgets.controls` with `ThemeChoice`, `Segmented`, `Dropdown`, `Swatches`, `Slider`, `Toggle`,
  `ColorPicker` and `Text`; the function's keyword defaults are the starting values, so no control repeats one.
- Theme files listed under `[themes]` in `svgwriter.toml` (`theme.toml`, `theme-dark.toml`, and
  `theme-retro.toml`, which extends `theme.toml`) for the case and keycap colours, a glow
  filter for the backlight, and a project animation preset (`animations/press.py`) that presses the keys
  of the typed word one after another in the SVG.

The badge name lives in one place, `BRAND` in `main.py`. Every parameter of `keyboard_kit` is a control,
so `svgwriter preview` and `project.explore` offer them all; the notebook also shows stills of other themes
and layouts.

Open the notebook, [keyboard-kit.ipynb](keyboard-kit.ipynb), to see the demo step by step with its
pictures; run it to get a panel for the controls.

```
svgwriter preview    # the keyboard with its controls, live
svgwriter build      # output/keyboard-kit.{svg,png}
```
