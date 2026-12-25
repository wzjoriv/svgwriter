# {{ project_name }}

A slide deck made with [vecscript](https://github.com/wzjoriv/vecscript), started from the `{{ preset }}`
preset: five 16:9 slides (a cover, an agenda, a big number, a quote and a thank-you) whose
animations become PowerPoint effects.

```
vecscript preview              # every slide in a browser page that redraws on every save
vecscript build                # output/{{ project_name }}.pptx and .pdf
vecscript build --format pdf   # one format only
```

## Layout

| Path | What it holds |
|---|---|
| `vecscript.toml` | Entry (`main:slides`), theme and outputs |
| `main.py` | The entry: `slides`, the scenes in order |
| `scenes/base.py` | `Slide`, the shared base: size, background (light or `dark`), label, heading |
| `scenes/*.py` | One slide each: a class on `Slide` that draws its content in `draw` |
| `components/` | `title_block`, used by the base and the cover |
| `animations/` | `rise`, the cover product's animation |
| `theme.toml` | Palette, fonts and role styles: every slide takes its look from here |
| `assets/` | `fonts/` (registered before every build), `images/`, `data/` |
| `output/` | Build results (not committed) |

## Changing it

- A new slide: copy `scenes/closing.py`, rename the class, export it from `scenes/__init__.py` and add it to
  `slides` in `main.py`.
- Something on every slide (a logo, a footer): draw it once in `Slide.build`.
- Colors and fonts: edit `theme.toml`; the code only names roles.
