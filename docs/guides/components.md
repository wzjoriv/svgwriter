# Components

Subclass any element class, save, open the file again: you get your class back, not a pile of shapes.

```python
import svgwriter as svg


class Badge(svg.Group):
    def __init__(self, label, *, size=24, **kwargs):
        super().__init__(**kwargs)
        self.add(svg.rect(0, 0, size, size, rx=4, fill="gold"))
        self.add(svg.text(label, x=size / 2, y=size * 0.65, text_anchor="middle"))


doc = svg.Document(100, 40)
doc.add(Badge("A")).translate(10, 8)
doc.save("badges.svg")

badge = svg.Document.open("badges.svg")[0]
print(type(badge).__name__)  # Badge
```

That is the whole recipe: no registration, no extra methods. Every program draws the file as an ordinary
`<g>` with a rect and a text; svgwriter also sees the `Badge`.

The same goes for svgwriter's own classes: layouts (`VStack`, `HStack`, `Grid`, `Overlay`, `TextBlock`,
`Spacer`) come back as live layouts, and the shape classes in `svg.paths` (`Star`, `Arc`, `RegularPolygon`,
`Gear`, `Arrow`, `Heart`, `Spiral`, `Wave`, `Callout`, `Cross`) come back with their parameters, ready to
edit:

```python
doc = svg.Document(120, 60)
doc.add(svg.VStack(svg.paths.Star(0, 0, 12, sides=5, fill="gold"), svg.TextBlock("Five tips"), gap=4))
doc.save("card.svg")

card = svg.Document.open("card.svg")[0]
star = card.slots[0]
star.sides = 7          # still a Star: it redraws with seven tips
card.gap = 10           # still a VStack: it lays out again
```

## What gets saved

Saving writes what the object draws, as plain SVG, plus the arguments it was built with. Your class's
constructor arguments are recorded when the object is made, and opening the file calls the class with them
again. Moving or restyling the object afterwards (`translate`, `fill=`, `as_role`) is kept as usual.

Before recording anything, saving rebuilds the object from its arguments and checks that it draws the
same. If you changed it after building it (added a child, edited a shape inside), it is saved as plain SVG
instead, so opening the file never loses your edits.

Arguments are saved as data: numbers, strings, booleans, None, lists, tuples, dicts with string keys, numpy
arrays, colours, lengths, and elements (the object's own children by position, others as SVG). An argument
that is not data (a function, an open file) saves the object as plain SVG with a warning naming the class
and the argument.

## Opening a file

`svg.Document.open(path)` rebuilds each component whose class is loaded in your program. Anything it
cannot rebuild opens as the plain SVG you saw, with one `svg.errors.ComponentWarning` saying what
happened and what to do:

- the class is not loaded: *"Badge isn't loaded; opened as a plain Group. Import mypkg.widgets before
  opening to get Badge back."* Opening never imports anything named in a file, so import the module that
  defines the class first;
- the class is not loaded but a parent class is: the parent is rebuilt with the arguments it takes, as long
  as it draws exactly the same (a `Pill(svg.VStack)` opens as a `VStack`);
- another program changed the object's drawing (moving or restyling it is fine), or the class draws
  differently now: plain SVG, exactly as drawn.

`svg.Document.open(path, plain=True)` (and `Document.from_string(text, plain=True)`) opens everything as
plain SVG elements. After opening, `element.plain()` returns a copy of one object made of plain elements and
`doc.plain()` a copy of the whole document; `doc.save(path, plain=True)` writes plain SVG without the
svgwriter data.

## Write your own component

Most classes need nothing beyond their constructor. Give a class `to_params()` (and `from_params()`) when
its constructor arguments are not the best record, for instance because the object stays editable after it
is made; `component="name"` sets a short name to save (the default is the module path, `"mypkg.widgets.Meter"`),
and `component=False` keeps a class plain.

```python
class Meter(svg.Group, component="meter"):
    def __init__(self, value, *, width=80):
        super().__init__()
        self.value, self.span = value, width
        self.add(svg.rect(0, 0, width, 8, fill="#ddd"))
        self.add(svg.rect(0, 0, width * value, 8, fill="teal"))

    def to_params(self):
        return {"value": self.value, "width": self.span}

    @classmethod
    def from_params(cls, params):
        return cls(params["value"], width=params["width"])


doc = svg.Document(100, 20)
doc.add(Meter(0.4))
print(type(svg.Document.from_string(doc.to_string())[0]).__name__)  # Meter
```

Exporters that know a native object for a format (a PowerPoint shape, a DXF block) look up a native writer
with `svg.registry.component.native_for(element, "pptx")`; attach one on the class line,
`class Meter(svg.Group, native={"pptx": write_meter})`, or later with
`svg.registry.component.native(Meter, "pptx", write_meter)`. Formats without one draw the plain SVG.

A package whose classes must be known before anything imports them adds an entry point in the
`svgwriter.component` group (`acme.Meter = "acme.widgets:Meter"`); opening a file that names `acme.Meter` loads
it. `svg.registry.component.list()` names every component class, and `svg.registry.component.describe(name)` says what
one takes.

## In the file

The data sits next to the plain SVG, in the svgwriter namespace (`xmlns:svgwriter=
"https://wzjoriv.github.io/svgwriter/ns/2"`, the last part being the format version), the way Inkscape keeps
its own data:

```xml
<g transform="translate(10 8)" svgwriter:component="mypkg.widgets.Badge"
   svgwriter:params="{&quot;label&quot;:&quot;A&quot;}" svgwriter:hash="3f2c9a0d81b7e645">
  <rect x="0" y="0" width="24" height="24" rx="4" fill="gold"/>
  <text x="12" y="15.6" text-anchor="middle">A</text>
</g>
```

- `svgwriter:component` is the saved class name; `svgwriter:bases` lists its component parent classes, nearest
  first, for opening when the class itself is missing;
- `svgwriter:params` holds the arguments as JSON;
- `svgwriter:hash` fingerprints what the object draws: its own geometry and everything inside it, with
  numbers rounded to two decimals and ids ignored, leaving out its own style, class and transform. A
  changed fingerprint means another program edited the drawing.

Documents without components are written exactly as before, without the namespace. A file saved in another
format version opens as plain SVG, with a `ComponentWarning` saying whether an older or newer svgwriter wrote it.
