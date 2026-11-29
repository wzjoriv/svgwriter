# {{ project_name }}

A logo made with [svgwriter](https://github.com/wzjoriv/svgwriter), started from the `{{ preset }}` preset,
and every file a website or app needs from it.

```
svgwriter preview    # the logo in a browser page that redraws on every save
svgwriter build      # every file below, into output/
```

| File | Use |
|---|---|
| `{{ project_name }}.svg` | The logo itself; also a modern favicon |
| `{{ project_name }}-16.png`, `-32.png` | Small favicons |
| `{{ project_name }}-180.png` | `apple-touch-icon` |
| `{{ project_name }}-192.png`, `-512.png` | Web app icons, listed in the manifest |
| `{{ project_name }}.ico` | The classic favicon, 16, 32 and 48 pixels in one file |
| `{{ project_name }}.icns` | The macOS app icon |
| `{{ project_name }}.webmanifest` | The web app manifest: name, colours and icons |

In a web page's `<head>`:

```html
<link rel="icon" href="/{{ project_name }}.svg" type="image/svg+xml">
<link rel="icon" href="/{{ project_name }}.ico" sizes="any">
<link rel="apple-touch-icon" href="/{{ project_name }}-180.png">
<link rel="manifest" href="/{{ project_name }}.webmanifest">
```

## Layout

| Path | What it holds |
|---|---|
| `svgwriter.toml` | Entry (`main:logo`), the 512 x 512 square, theme and the outputs with their sizes |
| `main.py` | The entry, `logo(doc)` |
| `components/mark.py` | The mark, drawn in a square of any size; returns its parts |
| `theme.toml` | Palette, fonts and the `tile` and `monogram` roles |
| `output/` | Build results (not committed) |

## Changing it

- Colours: edit `theme.toml`; the manifest's `theme_color` and `background_color` follow it.
- Sizes: the `sizes` lists in `svgwriter.toml`.
- Manifest fields: add keys to `webmanifest = { ... }` in `svgwriter.toml`.
