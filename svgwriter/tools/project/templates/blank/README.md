# {{ project_name }}

A design made with [svgwriter](https://github.com/wzjoriv/svgwriter), started from the `{{ preset }}` preset.

```
svgwriter preview    # a browser page that redraws on every save
svgwriter build      # writes every output listed in svgwriter.toml into output/
```

## Layout

| Path | What it holds |
|---|---|
| `svgwriter.toml` | Size, theme, entry and outputs |
| `main.py` (or `main.ipynb`) | The entry: arranges the pieces, nothing more |
| `theme.toml` | Palette, fonts and role styles; extends a built-in theme |
| `components/` | Reusable pieces: functions that take options and return what they made |
| `animations/` | Animation presets of this project (`@svg.registry.animation`) |
| `assets/fonts/` | Font files, registered before every build |
| `assets/images/`, `assets/data/` | Pictures and data the drawing reads (paths are relative to this folder) |
| `output/` | Build results (not committed) |

## Changing it

- Colours and fonts: edit `theme.toml`, never the code. Shapes and text take a role
  (`.as_role("accent")`), and the theme decides what each role looks like; add your own under `[roles.name]`.
- Size and outputs: edit `svgwriter.toml`; `svgwriter sizes` lists the named sizes, and
  `svgwriter build --format pdf` writes one format.
- Fonts: drop `.ttf` or `.otf` files into `assets/fonts/` and use their family name in `theme.toml`.
- Pieces: add a function to `components/` that returns the elements it made (a group, or a small named
  tuple of the parts a caller may animate), and export it from `components/__init__.py`.
- Motion: add a function to `animations/`, decorate it with `@svg.registry.animation`, and call it with
  `element.animate.apply(fn, ...)` or by name, `element.animate.<name>(...)`.
