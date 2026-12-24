# Interface components

`svg.ui` draws the small pieces of a screen: buttons, badges, switches, progress bars, tables, steps,
alerts and chat messages, for app mockups, dashboards, slides, docs figures and infographics. Each is real SVG text and shapes
with its top left corner at the origin, so you move it, place it next to another or put it in a layout like any
group:

```python
import svgwriter as svg

doc = svg.Document(360, 150)
form = doc.add(svg.VStack(
    svg.ui.Toggle("Email me about replies", checked=True),
    svg.ui.Checkbox("Remember this device"),
    svg.HStack(svg.ui.Button("Save", icon="ui.check"), svg.ui.Button("Cancel", variant="ghost"), gap=8),
    gap=14, padding=16,
))
doc
```

| Kind | Components |
| --- | --- |
| labels | `Badge`, `Button`, `Kbd`, `Avatar` |
| controls | `Toggle`, `Checkbox`, `Radio`, `Slider` |
| meters | `ProgressBar`, `ProgressRing`, `Rating` |
| data | `Table`, `KeyValueList`, `Stat`, `Timeline` |
| navigation | `Tabs`, `Breadcrumbs`, `Steps` |
| messages and containers | `Alert`, `ChatBubble`, `Divider`, `Card` |

Every component takes the same few choices: `tone=` picks a palette color (`"neutral"`, `"primary"`, `"info"`,
`"success"`, `"warning"`, `"error"`), `font_size=` the size (each measure follows it), and the colors come from
the theme, so a dark page or `color_scheme="dark"` draws them dark. `svg.ui.list()` names them all and
`svg.ui.list("control")` one kind.

## Labels

A `Badge` is a pill of text: a status, a tag or a count. `variant=` paints it `"soft"` (a tinted fill, the
default), `"solid"` or `"outline"`, and `icon=` puts an [icon](icons.md) before the text. A `Button` is the
larger plate to press, `"solid"` by default and also `"soft"`, `"outline"` or `"ghost"` (the label alone):

```python
doc = svg.Document(420, 100)
badges = doc.add(svg.HStack(
    svg.ui.Badge("New", tone="success"),
    svg.ui.Badge("Beta", tone="info", variant="outline"),
    svg.ui.Badge("3", tone="error", variant="solid", icon="communication.mail"),
    gap=6, align="center",
)).translate(16, 16)
buttons = doc.add(svg.HStack(
    svg.ui.Button("Download", icon="ui.download"),
    svg.ui.Button("Share", tone="neutral", variant="outline", icon="ui.share"),
    svg.ui.Button(icon="ui.settings", variant="soft"),
    gap=8, align="center",
)).below(badges, gap=14)
doc
```

`Kbd` draws keyboard keys: one key, a shortcut written with `+` or the keys as a list. `Avatar` shows a
picture (`image=`) or the initials of a name on a disc in a tone picked from the name, with an optional status
dot:

```python
doc = svg.Document(360, 70)
keys = doc.add(svg.ui.Kbd("Ctrl+Shift+P")).translate(16, 22)
people = doc.add(svg.HStack(
    svg.ui.Avatar("Ada Lovelace", status="online"),
    svg.ui.Avatar("Grace Hopper", status="away"),
    svg.ui.Avatar("Alan Turing", corner_radius=10),
    gap=8,
)).right_of(keys, gap=24)
doc
```

## Controls

`Toggle`, `Checkbox` and `Radio` take their text first and `checked=`; a checkbox with `checked=None` is
mixed. A `Slider` shows a value from 0 to 1 on a track `width` long:

```python
doc = svg.Document(260, 170)
settings = doc.add(svg.VStack(
    svg.ui.Toggle("Wi-Fi", checked=True),
    svg.ui.Checkbox("Select all", checked=None),
    svg.ui.Radio("Monthly", checked=True),
    svg.ui.Radio("Yearly"),
    svg.ui.Slider(0.7, width=200),
    gap=10,
)).translate(16, 16)
doc
```

## Meters

`ProgressBar` and `ProgressRing` fill to a value from 0 to 1; `text=` takes a format field for the value
(`"{:.0%}"`, the ring's default). `Rating` fills stars up to its value, a fraction of a star in part:

```python
doc = svg.Document(340, 90)
upload = doc.add(svg.ui.ProgressBar(0.62, width=180, text="{:.0%}")).translate(16, 20)
ring = doc.add(svg.ui.ProgressRing(0.8, size=56, tone="success")).right_of(upload, gap=24)
stars = doc.add(svg.ui.Rating(3.5)).below(upload, gap=18)
doc
```

Every value is a parameter, so setting it draws the meter again and `animate` runs it: the bar fills over two
seconds wherever SMIL plays (see [Animating parameters](components.md#animating-parameters)):

```python
doc = svg.Document(220, 30)
bar = doc.add(svg.ui.ProgressBar(0.0, text="{:.0%}")).translate(10, 10)
bar.animate.value(1.0, 2, ease="ease-out")
doc
```

## Data

`Table` writes rows of cells as real text: rows of values, rows as dicts (their keys are the header), a dict of
columns or a data frame. Numbers line up at the end of their column, every other row is striped, and `format=`
writes the numbers:

```python
doc = svg.Document(360, 140)
plans = doc.add(svg.ui.Table(
    [{"Plan": "Starter", "Seats": 3, "Price": 9}, {"Plan": "Team", "Seats": 20, "Price": 49},
     {"Plan": "Business", "Seats": 100, "Price": 199}],
    format="${:,}",
)).translate(16, 16)
doc
```

`format=` applies to every number, seats too; give the cells as text where a column needs its own format.
`KeyValueList` lines up names and values in two columns, and `Stat` is a figure with its title and change,
green or red by whether the change is good (`good="down"` for costs and errors). A `Timeline` puts dated
events on a line, down the page or across, the ones up to `current` done:

```python
doc = svg.Document(460, 210)
specs = doc.add(svg.ui.KeyValueList({"Weight": "1.2 kg", "Battery": "18 h", "Ports": "2 × USB-C"},
                                    dividers=True)).translate(16, 16)
errors = doc.add(svg.ui.Stat(14, title="Open bugs", change="-5", good="down", note="this week")).right_of(
    specs, gap=40)
story = doc.add(svg.ui.Timeline([("2019", "Founded"), ("2022", "First release", "Version 1.0"),
                                 ("2025", "1M users")], direction="horizontal", spacing=130, current=1))
story.below(specs, gap=28)
doc
```

## Navigation

`Tabs` marks the selected tab with a line under it or a tinted pill (`variant="pills"`). `Breadcrumbs` shows
the path to a page, and `Steps` numbers the steps of a process, the ones before `current` checked:

```python
doc = svg.Document(420, 170)
tabs = doc.add(svg.ui.Tabs(["Overview", "Activity", "Settings"], selected=1)).translate(16, 16)
path = doc.add(svg.ui.Breadcrumbs(["Home", "Projects", "Poster"])).below(tabs, gap=16)
order = doc.add(svg.ui.Steps(["Cart", "Shipping", "Payment", "Done"], current=2)).below(path, gap=20)
doc
```

## Alerts, dividers and cards

An `Alert` is a message on a tinted panel with a stripe, an icon and a title; it wraps to its `width`. A
`Divider` is a rule with optional text in it. A `Card` is a raised panel stacking a title, a subtitle and any
content: a [`VStack`](layout.md#stacks) on the theme's `card` role, so it takes every stack option and sizes to
what it holds:

```python
doc = svg.Document(400, 330)
note = doc.add(svg.ui.Alert("Your trial ends in 3 days. Add a card to keep your projects.",
                            title="Heads up", tone="warning")).translate(16, 16)
rule = doc.add(svg.ui.Divider("This month", width=360)).below(note, gap=18)
tiles = doc.add(svg.HStack(
    svg.ui.Card(svg.ui.Stat("$48.2k", title="Revenue", change=0.12, note="vs last month")),
    svg.ui.Card(svg.ui.Stat("1,284", title="Signups", change=-0.03)),
    gap=12,
)).below(rule, gap=18)
doc
```

## Chat messages

A `ChatBubble` is one message of a chat thread: words or any element in a rounded bubble with a tail. It is a row
as wide as the thread (`width=`, 320 by default), so a `VStack` of them is the thread: `side="start"` puts a
message received at the start of its row in a soft neutral bubble, `side="end"` puts one sent at the end in a
solid primary one. Words wrap to the share of the row a bubble may take; `time=` adds a muted line under the
bubble. An element is drawn at its own size inside the bubble, and `variant="ghost"` shows it with no bubble at
all, as chat apps show stickers:

```python
doc = svg.Document(352, 250)
thread = doc.add(svg.VStack(
    svg.ui.ChatBubble("Are we still on for the picnic?", time="11:58"),
    svg.ui.ChatBubble("Yes! I'm bringing the lemonade", side="end"),
    svg.ui.ChatBubble(svg.paths.star(0, 0, 40, 18, fill="gold"), side="end", variant="ghost", time="12:01"),
    gap=10, padding=16,
))
doc
```

`tone=` and `variant=` (`"soft"`, `"solid"`, `"outline"`, `"ghost"`) restyle a bubble as they do a button, and
`tail=False` drops the tail, for the second of several messages in a row.

## Colors and dark components

Each part takes a theme role, so every built-in theme draws the components in its palette, and a theme can
restyle any of them ({doc}`themes`):

| Role | Paints |
| --- | --- |
| `ui.text`, `ui.muted` | text in the foreground color and muted text (names, dates, inactive tabs) |
| `ui.<tone>` | full fills in the tone: a solid badge or button, a switch that is on, a checked box, bars and done steps |
| `ui.<tone>.on` | text and marks on a full fill (`on_primary` for the primary tone, else what reads best) |
| `ui.<tone>.soft` | tinted fills: soft badges and buttons, alerts, avatars, the selected pill tab |
| `ui.<tone>.ink` | text and icons in the tone, readable on the background and on the soft fill |
| `ui.<tone>.edge` | outlines in the tone |
| `ui.track`, `ui.control` | the empty track of a bar, ring, slider or timeline, and a switch that is off |
| `ui.knob`, `ui.field` | a switch's or slider's knob, and an empty checkbox or radio button |
| `ui.line`, `ui.stripe` | rules and dividers, and a table's striped rows |
| `ui.key`, `ui.key.edge` | a key cap and its bottom edge |
| `ui.star`, `ui.star.empty` | filled stars (the palette's accent) and empty ones |

The tones are the palette's `muted`, `primary`, `secondary`, `success`, `warning` and `error` colors.
`color_scheme="dark"` draws one component in the dark side of the theme on a light page (see
[Part of a drawing in another theme](themes.md#part-of-a-drawing-in-another-theme)):

```python
doc = svg.Document(320, 70)
light = doc.add(svg.ui.Button("Light", icon="ui.check")).translate(16, 16)
panel = doc.add(svg.HStack(svg.ui.Button("Dark", icon="ui.check"), svg.ui.Toggle("On", checked=True),
                           gap=10, padding=8, fill="background", color_scheme="dark", align="center"))
panel.right_of(light, gap=16)
doc
```

## Editing and saving

Every component is a component in the `"ui"` category ({doc}`components`): `ui.button`, `ui.table`, ... Its
arguments are parameters, and setting one draws it again; `component.parts` names its pieces, and edits to a
part survive the redraw and the saved file:

```python
toggle = svg.ui.Toggle("Dark mode")
toggle.checked = True                          # drawn again, knob at the right
toggle.parts.knob.opacity = 0.9                # kept through redraws and saving
doc = svg.Document(200, 40)
doc.add(toggle).translate(10, 10)
again = svg.Document.from_string(doc.to_string())[0]
print(type(again).__name__, again.checked)     # Toggle True
doc
```

Building one of your own on the same roles keeps it in step with the theme: give its parts
`as_role("ui.track")`, `as_role("ui.success.soft")` and the rest, and its text `ui.text` or `ui.muted`.
