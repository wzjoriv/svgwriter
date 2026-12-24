# Sticker pack

![The sticker pack demo's output](../../docs/_static/demos/sticker-pack.png)

*Pocket Pals*: eight original characters (a tiger cub, a cloud, a cup of coffee, a heart, a star, a moon, a
ghost and a cactus) made into a sticker pack four ways, and shown in a chat inside a phone.

What it shows:

- The cast built as a designer builds it (`components/characters.py`): each character starts from one main
  shape, circles and rectangles joined with `|` and cut with `-` and `&` (a crescent is a circle less a shifted
  circle, a ghost a dome, a skirt and a hem of bumps), and every other part is sized as a share of that shape
  and placed on it: on a point of its outline (`at(t)`, `frame_at(t)`), a named point of its bounds
  (`place(point, at="top_center")`, `right_of`), or one of its corners (`svg.ops.corners`, the moon's tips).
  One light shades them all: a shape less a copy moved toward the light is its shade. Faces they share
  (`components/faces.py`) are ellipses and arcs (`svg.paths.Arc`); every color is a palette entry of
  `theme.toml`.
- Die-cut stickers (`components/sticker.py`): the white edge and the cut line follow the drawing and its
  caption, `art.silhouette(holes=False).offset(border, join="round")`. The silhouette merges every fill and
  stroke, fills the holes, and turns its edges so that growing it gives one edge around the whole sticker.
- A print sheet (`components/sheet.py`): A5 in millimeters, the art on an `svg.Layer` named `Art` and the cut
  lines in pure magenta CMYK ink (`svg.Color([0, 1, 0, 0], space="cmyk")`) on a `CutContour` layer marked
  `operation="cut"`, saved as a PDF/X-4 in the press's CMYK, so a print-and-cut shop gets the art and the cut
  path apart.
- Home cutters, from the same sheet: `svg = { cutter = "print-then-cut" }` writes an SVG sized in millimeters
  whose stickers are each a group of a white cut path and the art on it (text outlined, strokes as shapes), so
  Cricut Design Space (select a sticker, Flatten) and Silhouette Studio print it and cut around it; the
  `fcm` format writes the cut lines as a Brother ScanNCut FCM file.
- Chat stickers: each sticker on its own 512-pixel square with a clear background, as messaging apps take them.
- A color emoji font (`components/font.py`): `svg.FontBuilder.icon(name, drawing, char=emoji)` puts each
  character on its emoji as a color (COLR) glyph. The font is registered by name and named last in the theme's
  fonts, so any text falls back to it for the emoji the other fonts lack, and the showcase SVG carries it embedded.
- The chat (`components/chat.py`): the built-in phone mockup, `svg.mockups.Phone`, around an app bar with an
  `svg.ui.Avatar`, messages as `svg.ui.ChatBubble`s (words whose emoji the font draws, emoji alone shown large,
  and stickers sent with no bubble), and a message field.
- Outputs per page: `svgwriter.toml` gives each page of the entry's dict its own formats under
  `[outputs.pages]`: the showcase as SVG and PNG, the sheet as a CMYK PDF, a print-then-cut SVG and an FCM file,
  the stickers as PNGs, and the `svg.FontBuilder` in the dict as OTF and WOFF2 files (with its cheatsheet as a
  PNG).
- The data in `assets/data/`: `stickers.csv` (each sticker's character, emoji and caption) and `chat.csv` (the
  conversation).

Controls (`svgwriter preview` shows them as a form): the width of the white edge, whether the dashed cut lines
show, and which sticker is sent first in the chat. The defaults give the showcase `svgwriter build` writes.

Open the notebook, [sticker-pack.ipynb](sticker-pack.ipynb), to see the demo step by step with its pictures; run
it to get a panel for the controls.

```console
$ svgwriter preview    # the showcase with its controls
$ svgwriter build      # output/: the showcase (.svg, .png), sticker-pack-sheet .pdf, .svg (print then cut) and .fcm, an .svg and a .png per sticker, the font (.otf, .woff2)
```
