# Color spaces and profiles

You will build: a gamut card that shows a screen color too vivid for most screens brought into range, and
bright screen colors beside how a printing press would show them, plus a color space of your own.

Run it from this folder with ``python color_spaces.py``, or open ``color_spaces.ipynb``.

```python
import numpy as np

import svgwriter as svg
```

A color space is a way of writing a color as numbers: sRGB as red, green and blue, OKLCH as lightness,
chroma and hue, CMYK as four inks. `svg.colors.spaces` lists every space svgwriter knows, and `get` tells you
a space's channels.

```python
print(svg.colors.spaces.list())
print(svg.colors.spaces.get("oklch").channels)
```

```text
['srgb', 'srgb-linear', 'display-p3', 'a98-rgb', 'rec2020', 'lab', 'oklab', 'xyz-d65', 'xyz-d50', 'hsl', 'hwb', 'lch', 'oklch', 'cmyk']
('l', 'c', 'h')
```

A small helper draws a labeled swatch, so the rest of the lesson can compare colors side by side.

```python
FONT = "Arial, Helvetica, sans-serif"


def swatch(color: svg.Color, label: str) -> svg.VStack:
    """A rounded chip of *color* with *label* and its hex value under it."""
    return svg.VStack(svg.rect(width=84, height=56, rx=8, fill=color),
                      svg.text(label, font_size=11, fill="#334155", font_family=FONT),
                      svg.text(color.hex, font_size=10, fill="#64748b", font_family=FONT),
                      gap=4, align="center")
```

Some colors lie outside sRGB, the space every screen and SVG file can show. This green comes from Display
P3, the wider space of newer phones and laptops. The color keeps its own space and exact numbers, and
`in_gamut` says it does not fit sRGB. Its `hex` simply clips each channel; `to_gamut()` instead lowers the
chroma until it fits, which keeps the hue and lightness.

```python
green = svg.Color.from_string("color(display-p3 0 1 0)")
print(green.space, green.in_gamut, green.to("oklch"))
fitted = green.to_gamut()
print(fitted.to_css("display-p3"), fitted.in_gamut)
svg.HStack(swatch(green, "clipped"), swatch(fitted, "to_gamut()"), gap=16)
```

```text
display-p3 False oklch(0.8488 0.3685 145.645)
color(display-p3 0.4515 0.9712 0.3319) True
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 1 of Color spaces and profiles" width="200"></p>

Print uses ink, not light. `to("cmyk")` gives the cyan, magenta, yellow and black amounts, and the color's
`hex` is then a preview of the printed ink. Bright screen colors come out duller on paper: the press cannot
reach them.

```python
screen = [svg.colors.dodgerblue, svg.colors.gold, svg.colors.orangered, svg.colors.magenta]
inks = [color.to("cmyk") for color in screen]
print(inks[0])
pairs = [svg.VStack(swatch(color, "screen"), swatch(ink, "press"), gap=10) for color, ink in zip(screen, inks, strict=True)]
press = svg.HStack(*pairs, gap=16)
press
```

```text
device-cmyk(0.9156 0.5114 0.0001 0)
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 2 of Color spaces and profiles" width="400"></p>

A press is described by an ICC profile. `svg.colors.profiles` lists the ones registered by name, and
`to(profile=...)` converts through one. `svg.registry.profile("press", "press.icc")` adds the profile your
printer gives you, and every `profile=` then takes its name.

```python
print(svg.colors.profiles.list())
proof = svg.colors.orangered.to(profile="coated-cmyk")
print(proof)
```

```text
['srgb', 'display-p3', 'coated-cmyk']
#eb4f23 icc-color(coated-cmyk-2a6145, 0.0013, 0.8533, 0.9998, 0)
```

## A color space of your own

`svg.registry.color_space` adds a space by saying how it converts to and from CIE XYZ, the space every
other one passes through. Here YCbCr, the brightness-plus-two-color-differences space of JPEG and video. The
functions take whole arrays, so one call converts a whole image.

```python
YCC = np.array([[0.299, 0.587, 0.114], [-0.169, -0.331, 0.5], [0.5, -0.419, -0.081]])


def ycc_to_xyz(values: np.ndarray) -> np.ndarray:
    """YCbCr channels to CIE XYZ."""
    return svg.colors.convert_array(values @ np.linalg.inv(YCC).T, "srgb", "xyz")


def xyz_to_ycc(values: np.ndarray) -> np.ndarray:
    """CIE XYZ to YCbCr channels."""
    return svg.colors.convert_array(values, "xyz", "srgb") @ YCC.T


svg.registry.color_space("ycc", to_xyz=ycc_to_xyz, from_xyz=xyz_to_ycc, channels=("y", "cb", "cr"),
                         ranges=[(0, 1), (-0.5, 0.5), (-0.5, 0.5)])
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 3 of Color spaces and profiles" width="200"></p>

The name now works anywhere a space does. Holding brightness `y` fixed and stepping the red difference `cr`
gives a row of colors that differ only in their red-green balance.

```python
steps = [svg.Color([0.6, 0.0, cr], space="ycc") for cr in np.linspace(-0.3, 0.3, 5)]
balance = svg.HStack(*(swatch(color, f"cr {color['cr']:+.2f}") for color in steps), gap=10)
balance
```

<p align="center"><img src="outputs/15-1.svg" alt="Figure 4 of Color spaces and profiles" width="476"></p>

Everything on one card. Next: [3.4 Themes](../04_themes/) restyles a whole drawing at once.

```python
card = svg.Document()
card += svg.VStack(svg.text("Gamut card", font_size=20, font_weight="bold", fill="#0f172a", font_family=FONT),
                   svg.HStack(swatch(green, "P3 clipped"), swatch(fitted, "P3 to_gamut()"), gap=16),
                   press, balance, gap=14, padding=20, align="start", fill="white", corner_radius=14)
card.save("03_gamut_card.svg")
card
```

<p align="center"><img src="outputs/17-1.svg" alt="Figure 5 of Color spaces and profiles" width="480"></p>

```python
svg.registry.color_space.unregister("ycc")
```

<p align="center"><img src="outputs/18-1.svg" alt="Figure 6 of Color spaces and profiles" width="200"></p>
