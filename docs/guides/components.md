# Reusable components

Subclass any element class, save, open the file again: you get your class back, not a pile of shapes.

```python
import vecscript as vs


class Badge(vs.Group):
    def __init__(self, label, *, size=24, **kwargs):
        super().__init__(**kwargs)
        plate = self.add(vs.rect(0, 0, size, size, rx=4, fill="gold"))
        self.add(vs.text(label)).center = plate.center


doc = vs.Document(100, 40)
doc.add(Badge("A")).translate(10, 8)
doc.save("badges.svg")

reopened = vs.Document.open("badges.svg")[0]
print(type(reopened).__name__)  # Badge
vs.show(doc, reopened)
```

That is the whole recipe: no registration, no extra methods. Every program draws the file as an ordinary
`<g>` with a rect and a text; vecscript also sees the `Badge`.

There are two levels:

- **every element subclass** (a `Group`, an `Image`, a layout...) saves and reopens as itself, under its
  import path (`"mypkg.widgets.Badge"`), while its module is loaded. It stays unlisted;
- **`@vs.component`** also registers it: `vs.components.list()`, `get` and `swatches()` show it, it can
  have a short saved name and a category, and a class draws itself from typed parameters
  ([below](#draw-from-typed-parameters)). Functions that return an element become components the same way.

## Shapes, icons, mockups and components

Four kinds of ready-made drawing sound alike; each answers a different question.

| kind | what it is | made with | sized by |
|---|---|---|---|
| shape | geometry you size and style: one path | `vs.paths.heart(cx, cy, size)` | its arguments |
| icon | a reusable symbol on a 24-unit grid, in the current color | `vs.icon("heart")` | `size=` |
| mockup | a device or window drawn around *one* piece of content | `vs.mockups.Phone(content)` | the screen |
| layout | a group that arranges *several* children by rules | `vs.VStack(a, b, c)` | its children |

- **Shapes** are plain geometry: a heart is one `<path>` exactly where and as big as you ask, ready for
  boolean operations, measurement and path effects ([paths](paths.md#ready-made-shapes)).
- **Icons** are drawings meant to be placed many times. The first `vs.icon("rain")` in a document defines
  one `<symbol>`; every placement is a `<use>` of it, colored by `color=` through `currentColor`
  ([icons](icons.md)). The shapes are icons too, in the `shapes.` set, drawn from the same geometry:
  `vs.icon("shapes.heart")` is the symbol, `vs.paths.heart(12, 12, 18)` the path it is drawn from.
- **Mockups** wrap one piece of content in fixed decoration (a bezel, a status bar, tabs) and fit it to the
  screen, with the same rule as `element.fit` ([mockups](mockups.md)).
- **Layouts** arrange several children (stacks, grids, boxes) and re-flow them when one changes
  ([layout](layout.md)). A mockup is a layout too, with one slot; the mockup decorates one child, the
  other layouts place many.

Everything above with a name and parameters is also a **component**: `vs.paths.Star`, the layouts,
`vs.mockups.Phone` (saved as `mockups.phone`) and `icon` reopen from a saved file as themselves, as the classes and functions on this page do.
The interface pieces of `vs.ui` (`Button`, `Badge`, `Table`, `Card`, ...) are ready-made components drawn
from typed parameters, in the `"ui"` category ([Interface components](ui.md)).

`arrow` shows the difference in one word. `vs.paths.arrow(x1, y1, x2, y2)` is a line with a head, sized by
its ends; `marker_end="arrow"` (or `vs.markers.arrow()`) puts a head on the end of any line and grows with
its stroke; `vs.icon("arrows.right")` is the interface arrow, the same at every placement. Any element can be
a marker too: `marker_end=vs.icon("heart")` draws the icon at the end of the line, in its stroke color.

```python
doc = vs.Document(300, 60)
doc.add(vs.paths.arrow(10, 30, 80, 30, fill="none", stroke="teal", stroke_width=2))
doc.line(110, 30, 170, 30, stroke="teal", stroke_width=2, marker_end="arrow")
doc.add(vs.icon("arrows.right", size=32, color="teal")).translate(190, 14)
doc.line(240, 30, 280, 30, stroke="crimson", stroke_width=2,
         marker_end=vs.icon("heart", filled=True))
doc
```

## A shape with a property

A subclass may add plain Python properties. A square is a rectangle whose `size` keeps its sides equal:

```python
import vecscript as vs


class Square(vs.Rect):
    def __init__(self, x=0, y=0, size=10, **attributes):
        super().__init__(x, y, size, size, **attributes)

    @property
    def size(self):
        return self.width

    @size.setter
    def size(self, value):
        self.width = self.height = value


tile = Square(10, 10, 40, fill="gold")
tile.size = 60            # width and height are both 60
print(tile.width, tile.height)
tile
```

`tile.explore(size=(10, 200))` gives a slider that edits the square through its property: `element.explore()`
makes controls for the attributes an element holds, and a keyword naming a property edits through the
property ([Exploring an element](widgets.md#exploring-an-element)).

## Function components

A function that returns an element becomes a component with `@vs.component`. Calling it returns the
element; the call is recorded, so saving and opening the file calls the function again:

```python
@vs.component("brand.badge", preview={"text": "New"})
def badge(text: str, color: str = "teal") -> vs.Group:
    plate = vs.rect(0, 0, 60, 20, rx=10, fill=color)
    label = vs.text(text, fill="white")
    label.center = plate.center
    return vs.group(plate, label)


doc = vs.Document(140, 30)
doc.add(badge("New")).translate(5, 5)
doc.add(badge("Sale", color="crimson")).place(75, 5, at="top_left")
doc.save("labels.svg")

opened = vs.Document.open("labels.svg")   # each badge is badge("New") and badge("Sale", color=...) again
opened
```

`@vs.component` without a name saves the function's module path (`"mypkg.labels.badge"`);
`@vs.component("brand.badge")` sets a shorter one. The returned element is an ordinary `Group`; what makes
it a component is the recorded call. Editing it after the call (adding a child) saves it as plain SVG,
like a class.

Return a mapping instead to name the pieces: the call gives one group whose `parts` are those names, and
edits to them are saved with the call (see [Editing a component](#editing-a-component)):

```python
@vs.component("brand.tag", preview={"text": "New"})
def tag(text: str) -> dict:
    plate = vs.rect(0, 0, 60, 20, rx=10, fill="teal")
    label = vs.text(text, fill="white")
    label.center = plate.center
    return {"plate": plate, "label": label}


sale = tag("Sale")
sale.parts.plate.fill = "crimson"     # saved and reopened with the call
sale
```

The same goes for vecscript's own classes: layouts (`VStack`, `HStack`, `Grid`, `Overlay`, `Cascade`, `TextBlock`,
`Spacer`, `Callout`) come back as live layouts, and the shape classes in `vs.paths` (`Star`, `Arc`, `RegularPolygon`,
`Gear`, `Arrow`, `Heart`, `Spiral`, `Wave`, `Cross`, `RoundedRect`) come back with their parameters, ready to
edit:

```python
doc = vs.Document(120, 60)
doc.add(vs.VStack(vs.paths.Star(0, 0, 12, tips=5, fill="gold"), vs.TextBlock("Five tips"), gap=4))
doc.save("card.svg")

card = vs.Document.open("card.svg")[0]
star = card.slots[0]
star.tips = 7          # still a Star: it redraws with seven tips
card.gap = 10           # still a VStack: it lays out again
vs.show(doc, card)
```

## What gets saved

Saving writes what the object draws, as plain SVG, plus the arguments it was built with. Your class's
constructor arguments are recorded when the object is made, and opening the file calls the class with them
again. Moving or restyling the object afterwards (`translate`, `fill=`, `as_role`) is kept as usual.

Before recording anything, saving rebuilds the object from its arguments and checks that it draws the
same. If you changed it after building it (added a child, edited a shape inside), it is saved as plain SVG
instead, so opening the file never loses your edits.

Arguments are saved as data: numbers, strings, booleans, None, lists, tuples, dicts with string keys, numpy
arrays, colors, lengths, and elements (the object's own children by position, others as SVG). An argument
that is not data (a function, an open file) saves the object as plain SVG with a warning naming the class
and the argument.

## Opening a file

`vs.Document.open(path)` rebuilds each component whose class is loaded in your program. Anything it
cannot rebuild opens as the plain SVG you saw, with one `vs.errors.ComponentWarning` saying what
happened and what to do:

- the class or function is not loaded: *"Badge isn't loaded; opened as a plain Group. Import mypkg.widgets
  before opening to get Badge back."* Opening never imports anything named in a file, so import the module
  that defines it first. When the package itself is not installed the warning says so and names it; for
  one defined in a script it says to run the script first;
- the class is not loaded but a parent class is: the parent is rebuilt with the arguments it takes, as long
  as it draws exactly the same (a `Pill(vs.VStack)` opens as a `VStack`);
- another program changed the object's drawing (moving or restyling it is fine), or the class draws
  differently now: plain SVG, exactly as drawn.

`vs.Document.open(path, plain=True)` (and `Document.from_string(text, plain=True)`) opens everything as
plain SVG elements. After opening, `element.plain()` returns a copy of one object made of plain elements and
`doc.plain()` a copy of the whole document; `doc.save(path, plain=True)` writes plain SVG without the
vecscript data.

## Draw from typed parameters

`@vs.component` on a class makes its annotated class attributes its parameters (a default makes one
optional). Return the content from `draw()`; setting a parameter draws it again, and the next save keeps
the new value:

```python
@vs.component("brand.gauge", category="meters")
class Gauge(vs.Group):
    value: float = 50
    width: float = 80

    def draw(self):
        return [vs.rect(0, 0, self.width, 8, rx=4, fill="#e2e8f0"),
                vs.rect(0, 0, self.width * self.value / 100, 8, rx=4, fill="teal")]


gauge = Gauge(30)
gauge.value = 70          # redrawn now
doc = vs.Document(100, 20)
doc.add(gauge)
doc.save("gauge.svg")     # opens as Gauge(value=70, width=80)
doc
```

A class without its own `__init__` gets a constructor taking the parameters in order or by name, plus the
element's attributes by name (`Gauge(30, opacity=0.8)`). Type checkers see only the parameters as the
constructor's: they check each one and report an element attribute, because the typing rules for generated
constructors have no `**attributes`. In type-checked code, set attributes afterwards
(`Gauge(30).update(opacity=0.8)`), or give the class its own `__init__` that takes `**attributes: Any` and passes
them to `super().__init__`. `draw()` returns an element, several, or None after adding them with `self.add`.
`Gauge.parameters` names the parameters and `gauge.redraw()` draws again by hand. Subclasses add their own annotated parameters after the inherited ones.

It works on any element class. An element that holds no children sets its own attributes in `draw()`:

```python
@vs.component("brand.thumb")
class Thumb(vs.Image):
    size: float = 32

    def draw(self):
        self.width = self.height = self.size


thumb = Thumb(48)
thumb.href = "logo.png"
thumb.size = 64           # width and height follow
thumb
```

On a layout, `draw()` fills it while its box stays. Give the class a constructor that takes its
parameters and passes the rest on, so the layout's own options (`padding`, `fill`, `offset`...) go through
and type checkers see both:

```python
@vs.component("brand.deck")
class Deck(vs.Cascade):
    count: int = 3

    def __init__(self, count: int = 3, **options):
        super().__init__(**options)
        self.count = count

    def draw(self):
        return [vs.rect(0, 0, 40, 56, rx=4, fill="white", stroke="#94a3b8") for _ in range(self.count)]


deck = Deck(4, offset=(6, 3), padding=4, fill="#f1f5f9")
deck.count = 5            # five cards, same box
deck
```

A component with its own constructor draws once that constructor returns, and saves its current
parameters. Without one, the generated constructor also accepts the layout's options at run time, but type
checkers read it from the annotations alone (that is how `dataclass_transform` works) and flag them.

## Editing a component

A component stays live while you change it through its parameters and its parts:

- **parameters**: `gauge.value = 70`, `chart.data = [...]`, `stack.gap = 8`. It draws again and the next
  save keeps the new values;
- **parts**: `draw()` names its pieces by returning a mapping (`{"track": ..., "bar": ...}`), and
  `component.parts.track` is that piece. Edit it like any element (`fill`, `opacity`, `stroke`, a
  transform) and the change is re-applied after every redraw and saved with the file. vecscript's charts
  name `x_axis`, `y_axis` and `series`; layouts name their `box`; a `Callout` names `bubble` and `content`.
  `parts.reset()` undoes the edits. Parts can't be deleted: leave a piece out through a parameter where
  the component has one (`x_label=None` drops a chart's axis title);
- **anything else** (deleting a child, `del chart[0]`, adding one, editing a child by position) is undone by
  the next redraw, and the component saves as plain SVG. For free edits, take a plain copy first:
  `element.plain()` returns ordinary elements that no longer redraw.

```python
@vs.component("meter", preview={"value": 0.4})
class Meter(vs.Group):
    value: float = 0.5
    width: float = 80

    def draw(self):
        return {"track": vs.rect(0, 0, self.width, 8, rx=4, fill="#e2e8f0"),
                "bar": vs.rect(0, 0, self.width * self.value, 8, rx=4, fill="teal")}


meter = Meter(0.4)
meter.parts.bar.fill = "crimson"   # an edit to a part: kept
meter.value = 0.8                  # redrawn, still crimson
doc = vs.Document(100, 20)
doc.add(meter)
print(type(vs.Document.from_string(doc.to_string())[0]).__name__)  # Meter, value 0.8, crimson bar

flat = meter.plain()               # plain elements: edit freely, it no longer redraws
del flat[0]
vs.show(doc, flat)
```

`parts.reset("bar")` undoes the edits of one part. Asking for a part the component doesn't name raises an
`AttributeError` listing the parts it has; `list(meter.parts)` names them.

## Animating parameters

On `element.animate`, every parameter of a component is a method too: `meter.animate.value(0.9, 1)` runs
`value` to 0.9 over one second and the component draws itself along the way. It takes `duration`, `begin`,
`ease` and `freeze` like the other presets, plus `start=` (by default the value the parameter has when the
tween begins, so tweens chain), and `animate.tween("value", 0.2, 0.9, duration=1)` does the same by name.
Numbers, points, numeric lists and colors blend; an `int` parameter stays whole; text and other values
switch halfway. A preset of the same name (`scale`, `rotate`...) keeps the name, and `tween` still reaches
the parameter:

```python
@vs.component("docs.load", preview={"value": 0.4})
class Load(vs.Group):
    value: float = 0.2
    width: float = 80

    def draw(self):
        return {"track": vs.rect(0, 0, self.width, 8, rx=4, fill="#e2e8f0"),
                "bar": vs.rect(0, 0, self.width * self.value, 8, rx=4, fill="teal"),
                "label": vs.text(f"{self.value:.0%}", x=self.width + 4, y=8, font_size=8)}


doc = vs.Document(120, 20)
load = doc.add(Load(0.2))
load.parts.bar.fill = "crimson"                      # part edits stay through the animation
load.animate.value(0.9, 1, ease="ease-out").value(0.5, 0.5, begin=1.5)
print(doc.snapshot(1.0).root.find_all(vs.Rect)[1].width)  # 72.0: the end of the first tween
chart = vs.charts.Bar([3, 1, 2])
chart.animate.data([1, 2, 3], 0.8)                   # the bars grow and shrink into place
vs.show(doc, chart)
```

Outside a scene the component is drawn 30 times a second and only what changes is written as SMIL on
those parts: a bar's `width` becomes one `<animate>` with as few keyframes as keep it exact, and a label
whose text changes becomes one copy per text, each shown in turn. So the animation plays wherever SMIL
plays: `.svg`, `.svgz` and `.html` in browsers, `doc.snapshot(t)`, GIF, APNG, WebP and video. PowerPoint plays
the visibility switches but not changes of geometry, which the export lists in its loss warning. The
parameters keep their values at the start (`load.value` is still 0.2), and the file saves as plain SVG
with SMIL, since the drawing no longer matches one set of parameters. Setting a parameter afterwards
redraws the component without the animation, and the next tween starts a new one.

`animate.on(event)` starts parameter tweens on a click or hover too, and a hover plays back when the pointer
leaves. One component animates its parameters either on the clock or after one event:

```python
card = doc.add(Load(0.3))
card.animate.on("hover").value(1.0, 0.4)             # fills while the pointer is over it
doc
```

In a [scene](scenes-and-video.md) that owns the component, the scene redraws it every frame instead, so
`scene.snapshot(t)` and video are exact and `scene.meter.value` follows the scene's time; saving the scene as
SVG, HTML or PowerPoint bakes it into SMIL the same way. Setting a parameter in `step` bakes the same:

```python
class Fill(vs.video.Scene):
    width, height, duration = 120, 20, 1.0

    def build(self, doc):
        self.meter = doc.add(Load(0.0))
        self.meter.animate.value(1.0, 1)


print(Fill().snapshot(0.5).root.find_all(vs.Rect)[1].width)    # 40.0: drawn at value 0.5
```

## Native writers

Exporters that know a native object for a format (a PowerPoint shape, a DXF block) look up a native writer
with `vs.registry.component.native_for(element, "pptx")`; attach one on the class line,
`class Meter(vs.Group, native={"pptx": write_meter})`, or later with
`vs.registry.component.native(Meter, "pptx", write_meter)`. Formats without one draw the plain SVG.

## Categories and browsing

`vs.components` browses every component like the other catalogs: `list()` names them, `get(name)`
returns the class or function, and `swatches()` draws a sheet of them, one section per category; both take a
category and `tag=` to show one group. Only `@vs.component` classes and functions are listed. A component is listed under its qualified name (`avatar.parts.face`, or `__main__.dot` in a script), and
`vs.registry.component.unregister(name)` removes it. A name another component already has raises an error
naming its owner, and `replace=True` takes the name over. `@vs.component` takes the category and a small
preview for the sheet:

```python
@vs.component("brand.pill", category="labels", preview={"text": "Draft"})
def pill(text: str) -> vs.Group:
    return vs.group(vs.rect(0, 0, 50, 16, rx=8, fill="#e2e8f0"), vs.text(text, x=25, y=12, text_anchor="middle"))


print(vs.components.list("labels"))             # ['brand.pill']
print(vs.components.categories())
print(vs.registry.component.describe("brand.pill"))
vs.components.swatches("labels")               # one category; swatches() draws every one
```

The preview is a function returning an element, or the arguments to call the component with: a dict of
keywords (`preview={"text": "Draft"}`) or a tuple of positional ones. Without one the sheet calls the
component with no arguments. vecscript's own shape classes are listed under `"shapes"`, the layouts
under `"layout"` and the interface pieces under `"ui"`; components that declare no category are under
`"other"`. `tags=` sorts components finer within a category: the mockups are tagged `"device"` or
`"window"`, and `vs.components.list("mockups", tag="device")` names the devices.
`vs.registry.component.describe(name)` says what one takes.

Every component is also an attribute, under its name or its class name: `vs.components.vstack` and
`vs.components.VStack` are `vs.VStack`, and dotted names nest, so `vs.components.charts.Bar` is the bar
chart and `vs.components.mypkg.badge` a package's badge. Tab completion lists them, and editors know the
type of every built-in one.

`doc.components` reads the same names and adds what it makes where the document is building, returning it;
every group has it too:

```python
doc = vs.Document(240, 160)
chart = doc.components.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9})
star = doc.components.Star(200, 30, 20, fill="gold")
doc
```

A component can be as small as a styled shape, but `vs.paths.dot` and `dashed_line` are plain functions that
return a `Circle` and a `Line`, so a saved file opens them as those classes, not as components.

## Components from packages

A package ships components through the `vecscript.component` entry-point group, and every name it brings
in starts with the package's import name and a dot, so two packages never clash:

```toml
[project.entry-points."vecscript.component"]
"avatar.face" = "avatar.parts:face"
```

The entry point loads the first time a name is looked up and not found, or when the components are listed:
opening a file that names `avatar.face` loads it. A name without the prefix is skipped with a warning. The
simplest way to follow the rule is to leave the name out (the module path, `"avatar.parts.face"`, already
starts with it) or to spell it `@vs.component("avatar.face")`. A file whose package is not installed
opens as plain SVG with a warning naming the package: *"face comes from the avatar package, which isn't
installed; opened as a plain Group. Install the package that provides avatar and open the file again to
get face back."* [Write an extension](extending/packages.md) has a complete package template.

## When a component complains

| Message | Fix |
| --- | --- |
| `ValueError: component 'brand.pill' is already registered by __main__.pill; ...` | another class or function has the name: pick another, pass `replace=True` to take it over, or `vs.registry.component.unregister("brand.pill")` first. Running the same definition again (a notebook cell) is fine |
| `UnknownNameError: unknown component 'brand.pil'; did you mean 'brand.pill'?` | `vs.components.get` and `doc.components` take a listed name; `vs.components.list()` names them |
| `UnknownKeywordError: Gauge() got an unknown attribute keyword 'nope'` | a generated constructor takes the parameters and the element's attributes only |
| `TypeError: Gauge takes 2 parameters, got 3` | too many positional arguments; pass the rest by name |
| `AttributeError: Gauge has no part 'needle' (parts: ...)` | `list(component.parts)` names the parts |
| `ComponentWarning: f(cb=...) can't be saved as a component (functions aren't data); ...` | the argument isn't [data](#what-gets-saved): pass plain values, or give the class a `to_params()` that returns them |
| `ComponentWarning: Badge isn't loaded; opened as a plain Group. ...` | import the module that defines it before opening ([Opening a file](#opening-a-file)) |

The [components reference](../reference/components.md) lists `vs.component`, the catalog and the registry.

## In the file

The data sits next to the plain SVG, in the vecscript namespace (`xmlns:vecscript=
"https://wzjoriv.github.io/vecscript/ns/2"`, the last part being the format version), the way Inkscape keeps
its own data:

```xml
<g transform="translate(10 8)" vecscript:component="mypkg.widgets.Badge"
   vecscript:params="{&quot;label&quot;:&quot;A&quot;}" vecscript:hash="3f2c9a0d81b7e645">
  <rect x="0" y="0" width="24" height="24" rx="4" fill="gold"/>
  <text x="12" y="15.6" text-anchor="middle">A</text>
</g>
```

- `vecscript:component` is the saved class name; `vecscript:bases` lists its component parent classes, nearest
  first, for opening when the class itself is missing;
- `vecscript:params` holds the arguments as JSON;
- `vecscript:hash` fingerprints what the object draws: its own geometry and everything inside it, with
  numbers rounded to two decimals and ids ignored, leaving out its own style, class and transform. A
  changed fingerprint means another program edited the drawing.

Documents without components are written exactly as before, without the namespace. A file saved in another
format version opens as plain SVG, with a `ComponentWarning` saying whether an older or newer vecscript wrote it.
