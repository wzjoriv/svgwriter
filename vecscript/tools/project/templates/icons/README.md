# {{ project_name }}

An icon set made with [vecscript](https://github.com/wzjoriv/vecscript), started from the `{{ preset }}`
preset: four line icons on a 24 x 24 grid, written one SVG each and as a sprite.

```
vecscript preview    # every icon in a browser page that redraws on every save
vecscript build      # output/{{ project_name }}-home.svg, ..., {{ project_name }}.sprite.svg and PNG previews
```

Use the sprite in a web page:

```html
<svg width="24" height="24"><use href="{{ project_name }}.sprite.svg#home"/></svg>
```

## Layout

| Path | What it holds |
|---|---|
| `vecscript.toml` | Entry (`main:icons`), the 24 x 24 grid, theme and outputs |
| `main.py` | The entry: `icons`, a dict naming each icon |
| `components/icons.py` | One function per icon, drawing on the grid |
| `theme.toml` | The `icon` role: stroke color, width and round ends for every icon |
| `output/` | Build results (not committed) |

## Changing it

- A new icon: add a function to `components/icons.py`, export it from `components/__init__.py` and add it
  to `icons` in `main.py` under its name.
- Stroke weight or color: the `icon` role in `theme.toml`, once for the whole set.
