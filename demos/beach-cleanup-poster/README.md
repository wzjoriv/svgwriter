# Beach clean-up poster

![The beach clean-up poster demo's output](../../docs/_static/demos/beach-cleanup-poster.png)

*Beach clean-up*: an A4 print poster inviting people to a beach clean-up, drawn in millimeters. `size = "a4"`
makes every coordinate a millimeter, so the PDF prints at true size (210 x 297 mm) and the PNG comes out at
300 dpi.

What it shows:

- Gradients (`sunset`, `ocean`) for the sky and the sea, the `waves` pattern sized in millimeters, a sand band whose surf line gets the `roughen` path effect (`components/landscape.py`); the title block and date panel as a `VStack` (`components/header.py`, with ligatures on the display title) and the footer as a `VStack` and `HStack` with a `Spacer` holding the sign-up and credit links (`components/footer.py`).
- A route along the sand (`components/route.py`) with markers at every stop, sized in stroke widths.
- Drawn icons of what to bring in an `HStack` (`components/bring.py`), each on a themed badge, and the
  morning's plan as a `Grid` with `auto` and `1fr` columns read from `assets/data/schedule.csv` (`components/schedule.py`).
- `svg.Typeface` for the title and label faces, and the theme with its sizes in millimeters; every color is a
  palette entry or role in `theme.toml` (`sun`, `on_photo` for text on the sky, `route.marker`, `rule`).

Controls (`svgwriter preview` shows them as a form): the color `theme` (a `ThemePicker` over the `[themes]` in `svgwriter.toml`: `day`, `night`, `blueprint` or `mint`), an accent `hue` shift of the theme's primary, secondary and accent colors, and the event's `title`, `date`, `time` and `place`. The defaults give the poster `svgwriter build` writes.

Open the notebook, [beach-cleanup-poster.ipynb](beach-cleanup-poster.ipynb), to see the demo step by step with its pictures; run it to get a panel for the controls.

```console
$ svgwriter preview    # the poster as PDF, PNG and SVG
$ svgwriter build      # output/beach-cleanup-poster.pdf (A4), .png (300 dpi) and .svg
```

The faces are the installed `serif` and `sans-serif` families. To use a font of your own, drop its OFL
`.ttf` or `.otf` files into `assets/fonts/` (registered before every build) and name the family in
`main.py`, for example `svg.Typeface("Fraunces")`.
