# Widgets: controls on a drawing

A drawing function with parameters becomes adjustable: `svg.explore` puts sliders, buttons and color
pickers beside the drawing, in a notebook or in a script's browser tab, `element.explore()` does the same
for one element's attributes, `svgwriter preview` shows the same controls as a form above a
project's outputs, and `svg.sweep` steps the parameters over time into an animation. All three read one
declaration, because a control is plain data.

## Controls

Declare the controls of a function with `@svg.controls`, one per parameter (also reachable as
`svg.widgets.controls`; `svg.control` turns one shorthand into its control). Calling the function
directly still works; the controls only describe its parameters.

```python
import svgwriter as svg

@svg.controls(
    size=svg.widgets.Slider(10, 80, label="size", format="{:.0f}px"),
    color=svg.widgets.SwatchPicker(["#0ea5e9", "#f43f5e", "#22c55e"]),
    shape=svg.widgets.Segmented(["box", "dot"]),
    outline=svg.widgets.Toggle(),
)
def badge(size=40, color="#0ea5e9", shape="box", outline=False):
    doc = svg.Document(100, 100)
    stroke = {"stroke": "black", "stroke_width": 3} if outline else {}
    if shape == "box":
        doc.rect(50 - size / 2, 50 - size / 2, size, size, fill=color, **stroke)
    else:
        doc.circle(50, 50, size / 2, fill=color, **stroke)
    return doc

badge(size=60, shape="dot")
```

| Control | Value | Input |
| --- | --- | --- |
| `Slider(min, max, step=None, value=None)` | a number (`integer=True` for whole numbers) | a slider with a readout |
| `RangeSlider(min, max)` | a `(low, high)` pair | a slider with two handles |
| `NumberInput(value, min=, max=)` | a typed-in number | a number field |
| `Toggle(value=None)` | `True` or `False` | a switch |
| `Segmented(options)` | one option | a row of buttons, every label visible (a menu past six) |
| `Dropdown(options)` | one option | a menu showing only the chosen label |
| `SwatchPicker(colors)` | one of the colors, as given | color chips, no text (labels as tooltips) |
| `MultiSelect(options)` | a tuple of options | a list to pick from |
| `ColorPicker(value=None)` | a `svg.Color` | a color picker |
| `ThemePicker()` | a `svg.Theme` from the project's `[themes]` | a row of buttons with the theme names |
| `TextInput(value=None)` | a string | a text field |

Options are a list, or a `{label: value}` mapping when the shown label differs from the value. Every
control takes `label=`; numeric ones also take `units=` and `format=` for the readout. A length unit
(`units="mm"`) makes the function receive a `svg.Length` in that unit. A control without a starting
`value` starts at the function's default for that parameter, else at the middle of a slider, the first
option, off, black or empty text.

**Which picker for one choice:** `Segmented` for two to six short labels you want seen at once (`light /
dark`, `S M L`); `Dropdown` for long lists (layouts, fonts, data sets) where buttons would wrap; `SwatchPicker`
for a fixed palette, where the color itself is the label; `ColorPicker` for any color at all.

### Defaults live in the function

The function's keyword defaults are the starting values, so a control only says how to edit the value:

```python
import svgwriter as svg

@svg.controls(size=svg.widgets.Slider(10, 80), glow=svg.widgets.Toggle(label="outer glow"),
                      ink=svg.widgets.ColorPicker())
def ring(doc, size=40, glow=False, ink="#0ea5e9"):
    doc.circle(50, 50, size, fill=ink)       # ink arrives as a svg.Color

print({name: c.initial for name, c in svg.explore(ring, backend=svg.widgets.Recorder()).controls.items()})
```

A control may still give `value=` (a parameter without a default needs one). If the parameter has a
default as well, the two must agree; a mismatch raises a `ValueError` naming both when the function is
decorated. Shorthands that are values themselves (`True`, `"#ff0000"`, `"Title"`) count as a given value.

`ColorPicker` hands the function a `svg.Color`, so `ink.shade(0.2)` or `ink.readable()` work at once; the
form, the readout and `.code()` show `#rrggbb`. `SwatchPicker` passes its options exactly as given (give it
`svg.Color` values to receive colors), and matches values by color, so `"#f00"` selects a `"red"` swatch.

Shorthands stand in for controls, as in the table below; `svg.widgets.control(spec)` shows what one
becomes.

| Shorthand | Control |
| --- | --- |
| `(0, 10)`, `(0, 1, 0.05)` | `Slider` (`integer=True` when every number is an int) |
| `(svg.mm(0), svg.mm(20))`, `svg.mm(5)` | `Slider` in millimeters |
| `40`, `0.5` | a slider from 0 to twice the value |
| `True`, `False` | `Toggle` |
| `"#ff6347"`, a `svg.Color` | `ColorPicker` |
| any other string | `TextInput` |
| `["a", "b"]` | `Segmented` with up to four options, `Dropdown` with more |
| `["#f00", "#0f0"]` | `SwatchPicker` |

```python
import svgwriter as svg

print(svg.widgets.control((0, 360)))
print(type(svg.widgets.control(["S", "M", "L", "XL", "XXL"])).__name__)   # Dropdown
print(svg.widgets.Slider(0, 1, format=".0%").text(0.25))                    # 25%
```

Values are checked: a slider refuses numbers outside its ends, an option control anything that is not an
option, with a `ValueError` naming the problem.

| Message | Fix |
| --- | --- |
| `ValueError: badge: control 'size' starts at 5.0 but the parameter defaults to 3; ...` | drop `value=` from the control, or change the default: the two must agree |
| `ValueError: 'c' is not one of ['a', 'b']` | an option of the control, as given |
| `TypeError: no control for <object ...>; pass a Control such as svg.widgets.Slider(...)` | the value is no [shorthand](#controls); give a control |


## Exploring a function

`svg.explore(fn)` shows the controls next to the drawing `fn(**values)` returns, a `Document` or an
element, and redraws it as they change. In a notebook the panel appears below the cell and needs the
`widget` extra. In a script's browser tab each `explore` gets its own tab with its own controls: selecting a
tab swaps the panel to its controls, and moving a control redraws that tab only:

::::{tab-set}
:sync-group: installer
:::{tab-item} pip
:sync: pip

```console
$ pip install "pysvgwriter[widget]"
```
:::
:::{tab-item} uv
:sync: uv

```console
$ uv add "pysvgwriter[widget]"
```
:::
::::

From a script, the controls are HTML inputs beside the picture in the same browser tab `doc.show()` uses
(see {doc}`documents`): sliders, color pickers, menus, text boxes and switches, nothing to install. The
script keeps serving them when it reaches its end, until Ctrl+C.

```python
import svgwriter as svg

view = svg.explore(badge)                       # a panel below the cell, or controls in the browser tab
view.update(size=70, color="#f43f5e")            # set values from code as well
print(view.values)
print(view.code())                               # badge(size=70.0, color='#f43f5e', shape='box', outline=False)
view.save("badge.svg")                           # the drawing for the current values
view.document
```

Where there is neither a notebook nor a display (a server, a container, or the build of this page),
`explore` prints a note saying so and still returns the view, so `values`, `update()`, `code()` and `save()`
work as above.

The panel looks like the preview page: the drawing on the left, the controls in a column on the right
(under the drawing when the cell is narrow), in the notebook's light or dark theme.

Controls are inferred from the function's parameters: a keyword default with a shorthand gives its control
(`size=40` a slider from 0 to 80, `glow=False` a switch, `"#ff6347"` a color picker), and a numeric
parameter without a default (`width: float`) a slider starting at 50, so `svg.explore(svg.rect)` gives `x`,
`y`, `width` and `height`. Declared controls and those given as keywords (`svg.explore(fn, size=(0, 100))`)
are added to the inferred ones and win where both name a parameter. A function whose first parameter is not
a control, such as a project's `build(doc, ...)`, receives a new document there.

Redraws wait until the controls have been still for 80 ms (`delay=` changes it), and values drawn before
come from a cache, so moving a slider back and forth stays smooth. When the function raises, the last
drawing stays and the traceback appears under it until a change draws again. `view.document` is the
drawing for the current values and `view.error` the last traceback.

The panel itself is a *backend*: `svg.widgets.Recorder()` is one that shows nothing and remembers every
drawing, and `recorder.set(name, value)` plays an edit. It runs anywhere, for tests and scripts:

```python
import svgwriter as svg

panel = svg.widgets.Recorder()
view = svg.explore(badge, backend=panel, delay=0)
panel.set("shape", 1)                            # option controls send the option's index
print(view.values["shape"], len(panel.drawings))  # dot 2
```

## Exploring an element

`element.explore()` works on any element or component you already have: it reads the element as it is now
and edits that element as the controls move, so a document holding it changes with it.

```python
import svgwriter as svg

doc = svg.Document(200, 120)
card = doc.rect(20, 20, 160, 80, rx=8, fill="teal", opacity=0.9)
view = card.explore(width=(40, 180))          # width gets the given range; the rest are inferred
print(view.code())  # Rect(fill='#008080', opacity=0.9, x=20, y=20, width=160, height=80, rx=8)
doc
```

| What the element holds | Control |
| --- | --- |
| a number (`x`, `r`, `stroke_width`) | a slider from 0 to twice the value (0 to 100 from 0) |
| `opacity`, `fill_opacity`, `stroke_opacity` | a slider from 0 to 1 |
| `fill`, `stroke`, `stop_color` and other paints | a color picker (`none` and `url(#...)` are left alone) |
| text it holds directly (`svg.text("Hi")`) | a text box named `text` |
| a component's parameters | one control per parameter, from its current value |

Keywords add controls or replace inferred ones, starting at the element's current value. `view.code()` is
the constructor call for the current state.

## Controls in the live preview

A project's entry declares controls the same way. `svgwriter preview` shows them as a form above the
outputs; each change is posted to the local server, which rebuilds with the new values and swaps the
outputs in place. `svgwriter build` uses the starting values, and `project.build(values={...})` others.

```python
import svgwriter as svg

@svg.controls(hue=(0, 360), corners=(0, 24))
def build(doc: svg.Document, hue=200, corners=12) -> None:
    doc.rect(10, 10, 200, 120, rx=corners, fill=svg.Color.from_hsl(hue, 0.7, 0.5))


page = svg.Document(220, 140)
build(page, hue=280, corners=24)                  # still a plain function, so it draws on any document
page
```

The form is plain HTML inputs and the server only the standard library. Editing `main.py` keeps the
values that still fit the edited controls. See {doc}`projects`.

## Sweeps

`svg.sweep(fn, param=(start, end), duration=2)` calls the function with parameters that change over time. A
pair of numbers, lengths or colors runs smoothly from one to the other, a list steps through its items,
and a control runs through its range or options; anything else is passed unchanged. The result is a
`svg.video.Scene`, so it saves like one:

```python
import svgwriter as svg

grow = svg.sweep(badge, size=(10, 80), color=["#0ea5e9", "#f43f5e"], duration=2, fps=12, ease="ease-in-out")
print(grow.values_at(1.0))
half = grow.snapshot(1.0)       # the drawing half way through
grow.save("badge.svg")          # baked SMIL: plays in a browser
grow.save("badge.gif")          # frame by frame, no ffmpeg needed
# grow.save("badge.mp4")        # through ffmpeg; .pptx works as well
svg.show(grow, half)
```

`fps=` sets how many frames a second the function is called for (the scene's default without it) and
`ease=` how the values move between the ends (`"linear"`, `"ease-in-out"`, an `svg.Ease`, ...).

Each frame redraws the function and carries the result over onto the scene's drawing: elements that
keep their place keep their identity and only take new attributes, so the baked SVG interpolates them
with a few keyframes instead of swapping whole copies. A function that returns an element gets a canvas
fitted to the content of the whole sweep.

A parameter named like one of the sweep's own options (`duration`, `fps`, `ease`, `name`) goes in
`params=`: `svg.sweep(card, name="cards", params={"name": ["Fox", "Owl"]})` steps the card's `name`
and names the output `cards`.
