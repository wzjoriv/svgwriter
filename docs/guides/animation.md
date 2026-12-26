# Animation

To make something move, call a preset on its `animate` namespace. Presets chain, and `doc.snapshot(t)`
shows any moment as a still:

```python
import vecscript as vs

doc = vs.Document(160, 80)
ball = doc.circle(20, 40, 12, fill="tomato")
ball.animate.fade_in(0.5).translate(120, 0, duration=1.5, begin=0.5, ease="ease-in-out")
doc.save("ball.svg")      # plays in a browser
doc.snapshot(1.25)        # half a second into the slide
```

The animation is SMIL written into the SVG, so the file plays on its own in browsers, notebooks and
PowerPoint (as slide effects), and vecscript plays it for animated GIF, APNG, WebP and video. Still
formats such as PNG and PDF show the drawing as written, or one moment with `seconds=`. The
[export guide's format table](export.md#what-each-format-keeps) lists what each format keeps.

This page goes from the ready-made presets and their timing to animations started by clicks and
hovers, inspecting and saving the result, presets of your own and blending values. To move things from
Python instead, frame by frame (`step(t)`, per-frame animations, baking them into SMIL, video files), see
[Scenes and video](scenes-and-video.md); 3D turns of flat elements are in
[Geometry: 3D transforms](geometry.md#3d-transforms), and registering your own events and
interpolators in [Extending: motion](extending/motion.md).

## Presets

`element.animate` adds ready-made SMIL animations and chains:

```python
stage = vs.Document(100, 100)
stage.rect(30, 30, 40, 40, rx=6, fill="none", stroke="#ccc")          # where it starts, for comparison
logo = stage.rect(30, 30, 40, 40, rx=6, fill="teal")
logo.animate.fade_in(0.5).spin(2, begin=0.5)
stage.snapshot(0.8)       # faded in and part-way through the first spin
```

| Group | Presets |
|---|---|
| Appear / disappear | `appear(at=)`, `disappear(at=)` (at once), `fade_in`, `fade_out` (from 0 to the element's own opacity and back), `draw` (stroke draws on), `wipe_in(side, soft=)` and `wipe_out` (a hard or feathered edge, or a circle from the `"center"`), `typewriter` (text) |
| Create | `create` (outline draws on, then the fill fades in), `erase` (the reverse), `write` (text character by character, a group child by child) |
| Enter and exit | `zoom_in(scale=)` and `zoom_out` (fade while scaling from or to a size), `pop_in(overshoot=)` and `pop_out` (spring past full size), `drift_in(side, distance=)` and `drift_out` (fade while gliding a short way), `slide_out(side)` (the reverse of `slide_in`), `flip_in(axis=)` and `flip_out` (turn from or to edge-on, like a card) |
| Motion | `translate(dx, dy)`, `place(x, y)`, `slide_in(side)`, `follow(path)`, `bounce`, `shake`, `press(depth=)` (dip and spring back, like a key) |
| Turn, scale and skew | `rotate(degrees)`, `scale(factor)` (or `(sx, sy)`), `skew(x_degrees=, y_degrees=)`, `spin(turns=)`, `grow`, `shrink`, `pulse` (about the element's anchor, or `about=(x, y)`) |
| Turn in 3D | `rotate_x(degrees)`, `rotate_y(degrees)`, `rotate3d(x, y, z, degrees)`, `translate_z(dz)`, `perspective(distance)` (sampled, since SMIL has no 3D; see [Geometry: 3D transforms](geometry.md#3d-transforms)) |
| Emphasis | `heartbeat` (two beats and a rest, forever), `wobble(angle=)` (rocks to rest), `swing(angle=)` (hung from its top), `jello` (skews to rest), `rubber_band(amount=)` (stretches and snaps back), `levitate(height=)` (floats up and down, forever), `nod` (`shake` upright) |
| Color and any attribute | `blink`, `color_cycle(colors)`, `tween(attribute, start, end)` |
| Shape | `morph(target)` (a `<path>` turning into any shape, contours matched by `interpolate`) |
| Groups, text and paths | `stagger(preset, step=, by=)` (each child, or with `by="letter"`, `"word"` or `"line"` each part of a text, or with `by="subpath"` each piece of a path, starts `step` seconds after the last) |
| Per-frame (in a scene) | `wiggle(angle=, period=)`, `bob(height=, period=)`, `breathe(amount=, period=)` (Python motion run every frame; see [Per-frame animations](scenes-and-video.md#per-frame-animations)) |

Every preset but `appear` and `disappear` (which take only `at=`, a moment) takes `duration` and `begin`
in seconds and `ease=` (see [Easing](#easing)). A call that gives no duration takes the theme's motion
duration, 1 second unless the [theme](themes.md) sets `motion.duration`; `ease=` defaults to
`motion.easing` (linear) and a `stagger` step to `motion.stagger` (0.2 s). Presets that move, turn or
fade also take `repeat` (a count or `"indefinite"`) and keep their end state unless `freeze=False`.
Emphasis presets (`pulse`, `shake`, `bounce`, `heartbeat`, `wobble`...) and `blink` and `color_cycle`
return to where they started, so they have no `freeze`; `blink`, `pulse`, `color_cycle`, `heartbeat`
and `levitate` repeat forever by default. Entrances and exits (`create`, `write`, `zoom_in`, `pop_in`,
`drift_in`, `flip_in` and their pairs, `typewriter`) play once. They are plain SMIL, so they play in
browsers and in `doc.snapshot(t)`, video, animated GIF, APNG and WebP.

`follow(path)` turns the element along the path as it goes (`rotate=False` keeps it upright). A
misspelled preset raises `vs.errors.UnknownNameError` with the closest names (`el.animate.fade_inn`, read
as an attribute, raises its `UnknownMemberError` subclass, also an `AttributeError`).

The transform presets are relative and add up: each starts from wherever the element is, after its
own transform and any earlier preset, so `el.animate.rotate(30).rotate(30, begin=1)` ends at 60
degrees. They pivot like the static methods: `el.rotate(30)` and `el.animate.rotate(30)` both turn
about `el.anchor` (the bounding-box center unless set), and `about=(x, y)` takes a point in parent
coordinates (local ones with `local=True`). `translate` measures along the parent's axes unless
`local=True`.

`about=` also takes a name, read on the element's own box so it moves and resizes with the element:
`"center"`, `"top"`, `"bottom"`, `"left"`, `"right"`, `"top_left"`, `"top_right"`, `"bottom_left"`,
`"bottom_right"` (the names of `BBox.point`), `"origin"` for the local `(0, 0)` and, on text,
`"baseline"` for the start of the first baseline. The same names set the anchor itself, so every later
transform and preset pivots there; an unknown name raises `ValueError` listing the valid ones:

```python
stage = vs.Document(110, 100)
stage.rect(20, 20, 30, 60, fill="#ddd")        # the door at rest, for comparison
door = stage.rect(20, 20, 30, 60, fill="sienna")
door.animate.rotate(-30, about="left")        # swings on its hinge
needle = stage.rect(78, 20, 4, 40, fill="crimson", anchor="bottom")
needle.rotate(45)                              # turns about its base
needle.animate.spin(4, repeat="indefinite")    # and so does the animation
stage.snapshot(1.0)
```

```python
stage = vs.Document(160, 100)
stage.rect(20, 20, 60, 30, fill="none", stroke="#ccc")           # the start, for comparison
card = stage.rect(20, 20, 60, 30, fill="slateblue")
card.animate.rotate(90).scale(1.5, begin=1).skew(x_degrees=20, begin=2).translate(40, 0, begin=3)
stage.snapshot(4.0)       # the end of the chain
```

`create`, `erase` and `write` animate `stroke-dasharray`/`stroke-dashoffset` and `fill-opacity`.
A shape without a stroke is drawn with its fill color, every contour of a shape draws at once, and
`write` starts each character a little before the previous one finishes:

```python
stage = vs.Document(260, 100)
title = stage.text("Hello", x=10, y=70, font_size=48, fill="tomato")
title.animate.write(1.5)
badge = stage.circle(210, 50, 30, fill="teal", stroke="navy", stroke_width=3)
badge.animate.create(1).erase(1, begin=3)
vs.show(stage.snapshot(0.6),    # half written; the badge's outline drawn, its fill fading in
         stage.snapshot(1.6))    # written; the badge complete
```

### Soft wipes

`wipe_in(side)` reveals an element behind a hard edge. `soft=` feathers that edge, as a share of the
element's size, so the element fades in across its pixels; `side="center"` grows a soft circle from
the middle, and `wipe_out(side)` runs the wipe backwards to hide the element:

```python
stage = vs.Document(220, 100)
photo = stage.rect(10, 10, 90, 80, fill="steelblue")
photo.animate.wipe_in("left", 1, soft=0.3)
badge = stage.circle(160, 50, 40, fill="tomato")
badge.animate.wipe_in("center", 1, soft=0.5).wipe_out("center", 1, soft=0.5, begin=2)
stage.snapshot(0.5)       # both half revealed, through a feathered edge
```

A soft wipe is a mask holding a gradient-painted shape that moves (or a circle that grows), so it
plays in browsers and in frames, GIFs and video alike.

### Letters, words, lines and strokes

`stagger` runs a preset on each part in turn, `step` seconds apart. The parts are the child elements
unless `by=` asks for the `"letter"`s, `"word"`s or `"line"`s of a text (the lines of a `TextBlock`),
or the `"subpath"`s of a path (each piece that starts with a move). Spaces are not parts and take no
turn, so the rhythm stays even. Each part moves onto a small element of its own right after the
original, which stays hidden: a text part is live text holding just its characters, in their styles
and places, so any preset works, transforms included, and a long text stays small. An element that
cannot be split that way raises `TypeError` naming what it staggers by.
`typewriter` shows the characters one at a time in place, a space taking its turn like a key press,
and keeps styled ranges and range effects made before it:

```python
stage = vs.Document(260, 120)
title = stage.text("Hello there", x=10, y=40, font_size=28)
title.animate.stagger("fade_in", 0.08, by="letter", duration=0.4)
line = stage.text("Typed in place", font_size=28).below(title, gap=20, align="left")
line[9:14].fill = "tomato"
line.animate.typewriter(1.5)
stage.snapshot(0.5)       # half the title in; the first words typed
```

A handwritten word or an icon drawn as one path comes in stroke by stroke with
`path.animate.stagger("draw", 0.3, by="subpath")`.

A batch spreads its presets the same way with `stagger=`: `batch.animate.fade_in(1, stagger=0.05)`.

## SMIL in the document

Presets write ordinary SVG 1.1 animation elements, and you can write those yourself when no preset
fits: `vs.Animate`, `vs.AnimateTransform`, `vs.AnimateMotion`, `vs.Set` (a value switched at a time)
and `vs.MPath` (the path an `AnimateMotion` follows), also as the factories `vs.animate`,
`vs.animate_transform`, `vs.animate_motion`, `vs.set` and `vs.mpath`. `vs.Animate` animates colors too;
SVG 1.1's own `animateColor` is `vs.elements.AnimateColor`, for files that need it. Their keywords are the SMIL attributes in Python spelling (`attribute_name`,
`from_`, `to`, `values`, `key_times`, `dur`, `begin`, `repeat_count`, `fill="freeze"`, `additive`...):

```python
doc = vs.Document(100, 100)
ball = doc.circle(20, 50, 10, fill="tomato")
ball += vs.Animate(attribute_name="cx", from_=20, to=80, dur="2s", repeat_count="indefinite")
ball += vs.Set(attribute_name="fill", to="teal", begin="1s")
doc.snapshot(1.0)        # the ball halfway along, just turned teal
```

`+=` puts an animation inside the shape it animates (`ball.add(...)` does the same). Times are seconds
as numbers or SMIL clock strings (`"2s"`, `"500ms"`).

## Easing

Every preset with a duration (all but `appear` and `disappear`) and the `Animate`, `AnimateTransform`,
`AnimateColor` and `AnimateMotion` elements take `ease=`: a
timing curve for the whole animation. The named curves are the standard cubic béziers:

| `ease=` | Control points `(x1, y1, x2, y2)` | Feel |
|---|---|---|
| `"linear"` (default, unless a theme sets `motion.easing`) | `(0, 0, 1, 1)` | constant speed |
| `"ease"` | `(0.25, 0.1, 0.25, 1)` | quick start, long gentle stop |
| `"ease-in"` | `(0.42, 0, 1, 1)` | starts slowly |
| `"ease-out"` | `(0, 0, 0.58, 1)` | stops slowly |
| `"ease-in-out"` | `(0.42, 0, 0.58, 1)` | slow at both ends |
| `"step-start"`, `"step-end"`, `("steps", n)` | | jumps instead of gliding |

```python
race = vs.Document(200, 40)
race.rect(10, 18, 180, 4, fill="#ddd")                      # the track
box = race.rect(10, 10, 20, 20, fill="teal")
box.animate.place(180, 20, duration=1, ease="ease-in-out")
box.animate.fade_in(0.5, ease=(0.2, 0.9, 0.3, 1.0))         # a custom bézier
race
```

Any Python function from time to progress works too, overshoot included:

```python
def back_out(t):
    return 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2

entry = vs.Document(200, 40)
box = entry.rect(90, 10, 20, 20, fill="tomato")
box.animate.slide_in("left", ease=back_out)
entry.snapshot(0.5)       # sliding in, overshooting a little
```

The curve covers the whole timeline, so a preset with several `values` (`bounce`, `shake`, `pulse`,
`color_cycle`) moves through all of them along the one curve. Béziers are written as SMIL
`calcMode="spline"` with exact `keySplines` (one piece of the curve per value interval), steps as
`calcMode="discrete"`, and a function is sampled into 24 to 60 `values` at even times (more where it
bends more) played linearly; `vs.Ease(curve)(t)` evaluates any of them.

To give each step its own feel, pass a list with one name or bézier per interval between the values:

```python
hop = vs.Document(60, 60)
ball = hop.circle(30, 50, 6, fill="tomato")
ball.add(vs.Animate(attribute_name="cy", values=[50, 10, 50], dur=1, repeat_count="indefinite",
                        ease=["ease-out", "ease-in"]))     # slows at the top, speeds into the floor
hop
```

## Started by a click or hover

`element.animate.on(event)` gives the same presets, started by an event instead of the clock;
`begin` becomes a delay after the event. Events are `"click"`, `"hover"`, `"enter"`, `"leave"`, `"press"`,
`"release"`, `"focus"`, `"blur"` and `"double_click"`, any SVG 1.1 event name, the DOM events `"dblclick"`,
`"mouseenter"` and `"mouseleave"` (which, unlike `"mouseover"` and `"mouseout"`, ignore the pointer moving
between a group's children), or one you register; a second argument names another element to watch:

```python
doc = vs.Document(width=200, height=60)
key = doc.rect(10, 10, 40, 40, rx=6, fill="teal")
key.animate.on("click").pulse(0.3, repeat=1)            # the key bounces when clicked
lamp = doc.circle(150, 30, 12, fill="gold", opacity=0.3)
lamp.animate.on("click", key).tween("opacity", 0.3, 1, duration=0.4)  # the lamp lights up when the key is clicked
doc
```

A `"hover"` effect undoes itself: it plays while the pointer is over the element and plays back, from
wherever it got to, when the pointer leaves. `"enter"` plays once when the pointer arrives and stays:

```python
doc = vs.Document(width=120, height=60)
card = doc.rect(10, 10, 100, 40, rx=6, fill="teal", opacity=0.6, id="card")
card.animate.on("hover").tween("opacity", 0.6, 1, duration=0.2)  # brightens on hover, dims again on leave
card.animate.on("enter").pulse(0.3, repeat=1)           # bounces each time the pointer arrives
doc
```

In SVG the hover is `begin="card.mouseover"` plus a second animation with `begin="card.mouseout"` that
goes back to the start value; a `set`, a repeating animation or an additive one (`translate`) stops on
mouseout instead, the additive one playing its keyframes back from the end.

No script is involved: the file stays plain SVG 1.1 and plays in browsers and SVG viewers. PowerPoint
plays click, press and release starts as triggers on the clicked shape (and reading the deck back gives
click starts again); it has no hover or enter trigger. Still images, PDF, video and other formats without
events show the resting state.

Events live in `vs.registry.event`. Register one of your own with the SVG 1.1 event it starts on in SVG
and HTML, and with `back_event=` the event that plays it back (`"hover"` has `back_event="mouseout"`). Formats map
the events they support, and one a format can't express (an event registered without `svg_event=`, a hover in
PowerPoint) keeps the resting state and is listed in the export's loss warning:

```python
vs.registry.event("longpress", svg_event="mousedown")      # SVG and HTML start it on mousedown
key.animate.on("longpress").fade_out(0.5, begin=0.6)
start = key.find_all(vs.Animate)[-1].get("begin")
assert start is not None
print(start.event)                                   # longpress: your own format can map it
vs.registry.event.unregister("longpress")
key
```

A misspelled name raises `vs.errors.UnknownNameError` with the closest names. `vs.events.list()` lists the events,
and packages ship them through the `vecscript.event` entry-point group (see [Write an extension](extending/packages.md)).

For a style that holds only while the pointer is over an element, use `interact.hover` with presentation
properties; it is written as a CSS `:hover` rule. `fill`, `stroke`, `stroke_width`, `opacity`, `fill_opacity`,
`stroke_opacity` and `filter` are typed keywords, and any other presentation property passes by name:

```python
key.interact.hover(fill="darkcyan", stroke="white", stroke_width=2)
```

Interactions bundle these under a name: `el.interact.button()` dims an element under the pointer and
flashes it when pressed, `el.interact.highlight(stroke=...)` outlines it on hover, `elevate(level=)` floats it
on a deeper shadow, `lift(height=)` also raises it, `zoom(factor=)` grows it and `tilt(angle=)` turns it
slightly (each holds while the pointer stays and settles back when it leaves), `halo(color=)` makes it glow,
`brighten(amount=)` lightens a photo or tile, `underline()` styles a text like a link, and `trigger.interact.reveal(tooltip)` fades another element in while the pointer
is over the trigger (`el.interact("button")` takes the name as data):

```python
tip = doc.text("Saves the drawing", x=10, y=58, font_size=8)
save = doc.rect(10, 10, 40, 30, rx=6, fill="teal").interact.elevate().interact.reveal(tip)
doc
```

Register your own with `@vs.registry.interaction`:

```python
@vs.registry.interaction
def nudge(element: vs.Element, *, distance: float = 4) -> None:
    element.interact.hover(opacity=0.9)
    element.animate.on("click").translate(0, -distance, duration=0.15)


tile = doc.rect(80, 10, 40, 40, rx=6, fill="slateblue").interact.nudge(distance=6)
vs.registry.interaction.unregister("nudge")
doc
```

`vs.interactions.list()` lists the interactions, and packages ship them through the `vecscript.interaction`
entry-point group (see [Write an extension](extending/packages.md)).

### A time slider

`knob.interact.scrub(track)` makes any element the knob of a time slider: it travels along `track` as the
drawing plays, and dragging it moves the drawing to that moment. `steps=` makes it snap to that many stops (both
ends count), `axis="y"` runs it down a vertical track, `duration=` sets the seconds the track covers (by default up
to the end of the last animation), and `rest=` the moment still pictures show:

```python
doc = vs.Document(width=230, height=90)
ball = doc.circle(20, 30, 10, fill="tomato")
ball.animate.tween("cx", 20, 210, duration=2, repeat="indefinite")
track = doc.rect(0, 0, 200, 6, rx=3, fill="lightgray").below(ball, gap=24, align="left")
knob = doc.circle(0, 0, 8, fill="teal").align(track.center_left)
knob.interact.scrub(track, steps=9)
doc.save("player.html")  # drag the knob; arrow keys step and Space plays or pauses
doc
```

Each output does what it can. Web pages and notebooks add a small fixed script (you write none) that drags the
knob and sets the drawing's clock; a press on the track jumps there. The plain SVG has no script: clicking the
track jumps to the nearest stop and holds it, clicking the knob steps to the next one, and pressing shows the
file playing on its own clock. Still images, PDF and video show the knob at rest. `target=` limits the plain
SVG's stops to one animated part of the drawing, since each stop holds a copy of every animated value.

## Inspecting and saving

Saving keeps the animation where the format can play it: `.svg`, `.svgz` and `.html` keep the SMIL
elements, `.pptx` turns the presets PowerPoint has into slide effects (see
[Slide effects](office.md#slide-effects)), and `.gif` becomes an animated GIF of the whole animation
(`fps=`, `duration=`, `loop=`; no ffmpeg needed). `.png` and `.webp` become APNG and animated WebP with
`animate=True`, and `.mp4` and the other video formats need a video backend
([Video files](scenes-and-video.md#video-files)). Other still formats show one moment, chosen with
`seconds=`: `doc.save("end.png", seconds=2.0)`. A format that drops animations names them in one
`vs.errors.ExportLossWarning`.

```python
race.save("race.gif", fps=20)          # the whole animation, played by vecscript
race.save("end.png", seconds=1.0)      # the last moment as a still
print(vs.video.animation_duration(race))   # seconds until the last animation ends
race
```

`doc.snapshot(seconds)` returns a static copy with every animation applied at that moment, so SMIL can be
inspected, rasterized or exported frame by frame. It covers `animate`, `set`, `animateColor`,
`animateTransform` and `animateMotion` with clock timing, repeats, `fill="freeze"`, `values`/`keyTimes`,
every `calcMode` (discrete, linear, paced and spline with `keySplines`), `keyPoints` and `additive="sum"`, so
frames match what browsers play. The copy is a plain document: read its values, or show several moments
side by side:

```python
vs.show(race.snapshot(0.25), race.snapshot(0.5), race.snapshot(1.0))
```

Animations started by events play in `doc.snapshot` too once you say what the viewer did: `events=` lists
`(where, event, seconds)`, where *where* is an element, its id or a page point. A point goes to the topmost
element there that takes pointer events (as `pointer-events` and `visibility` allow) and moves the pointer,
so the element it leaves gets `mouseout` and the new one `mouseover`; an element under the pointer shows its
`interact.hover` style. Events bubble to ancestors, and a `"click"` also presses and releases:

```python
doc = vs.Document(width=200, height=60)
key = doc.rect(10, 10, 40, 40, rx=6, fill="teal", id="key")
lamp = doc.circle(0, 0, 12, fill="gold", opacity=0.3).right_of(key, gap=90)
lamp.animate.on("click", key).tween("opacity", 0.3, 1, duration=0.4)
lit = doc.snapshot(2.0, events=[(key.center, "click", 1.0)])   # clicked at 1 s: the lamp is on
print(lit[1].get("opacity"))
vs.show(doc, lit)
```

## Component parameters

A component's parameters animate through the same namespace: `gauge.animate.value(70, 1)` tweens the
`value` parameter and the component redraws itself along the way, written as SMIL on the parts that
change (or drawn frame by frame in a scene). Timing options, `animate.on(...)` and `tween("value", ...)`
work as for the presets above; see [Animating parameters](components.md#animating-parameters).

```python
bars = vs.charts.Bar([1, 4, 2])
bars.animate.data([3, 2, 4], 0.6, ease="ease-in-out")
bars
```

## Presets of your own

A reusable animation is a typed function decorated with `@vs.registry.animation`. Its first positional
parameter is the element's `Motion` (what `el.animate` returns), every option is keyword-only, and it
returns the motion so calls chain:

```python
@vs.registry.animation
def my_rise(motion: vs.types.Motion, *, height: float = 8, duration: float = 1, begin: float = 0,
        ease: vs.types.EaseLike | None = None) -> vs.types.Motion:
    """Rise by *height* and come back down."""
    half = duration / 2
    return motion.translate(0, -height, duration=half, begin=begin, ease=ease).translate(0, height, duration=half, begin=begin + half,
                                                                            ease=ease)


stage = vs.Document(100, 100)
dot = stage.circle(20, 40, 6, fill="teal")
dot.animate.pipe(my_rise, height=12).fade_out(begin=1)   # typed: editors complete and check the options
dot.animate.my_rise(begin=2)                              # by name, like the built-in presets
row = stage.group()
row += [vs.circle(20 + 20 * index, 80, 6, fill="tomato") for index in range(4)]
row.animate.stagger("my_rise", step=0.2, height=6)
print(vs.registry.animation.list()[-1])
vs.registry.animation.unregister("my_rise")
stage.snapshot(0.5)       # the dot at the top of its rise, the row part-way through its stagger
```

An option without a default is one the caller must give, and `**timing` collects the timing a preset only
passes on, so the built-in presets and the theme's motion defaults fill in the rest instead of values the
preset would have to repeat:

```python
from typing import Any


@vs.registry.animation
def my_flash(motion: vs.types.Motion, *, color: vs.types.ColorLike, **timing: Any) -> vs.types.Motion:
    """Turn the fill to *color*; duration, begin and ease are the caller's or the theme's."""
    return motion.tween("fill", motion.element.get("fill") or "black", color, **timing)


spot = vs.circle(10, 10, 6, fill="teal")
spot.animate.my_flash(color="gold", begin=1)
vs.registry.animation.unregister("my_flash")
spot
```

The shape is checked when the function is decorated, so a mistake fails at once with a `TypeError`
showing the expected signature. Returning None is accepted too; `pipe` returns the motion either way.
`@vs.registry.animation(name="hop")` registers under another name. A taken name raises `ValueError` naming
the function that owns it, built-in presets included; `replace=True` replaces one on purpose (a
replacement can still call the original as `vs.types.Motion.spin(motion, ...)`), and unregistering the
replacement brings the built-in back. `vs.registry.animation.list()` lists the built-in presets and
yours, and an unknown name in `el.animate.<name>` raises `vs.errors.UnknownNameError` suggesting the
closest ones.
`el.animate("spin", 2)` runs a preset whose name is data; `el.effect`, `el.path_effect` and `el.interact`
answer both forms the same way.
`Motion.pipe` also runs functions that are not registered at all. `vs.animations.list()` is the same list as
`vs.registry.animation.list()`, and packages ship presets through the `vecscript.animation` entry-point group (see [Write an extension](extending/packages.md)).

In a [project](projects.md), presets live in the `animations/` folder and are registered when it is
imported.

## Tweening and morphing

`vs.ops.interpolate(a, b, t)` returns the value a fraction `t` of the way from `a` to `b`: numbers, points,
colors, matrices (rotation, scale and skew blended separately, turning the short way), path data and
whole elements. Elements of the same kind blend their attributes and transform; different shapes morph
as outlines, and paint blends along the way. Outlines pair with outlines and holes with holes, nearest
first; a contour without a partner grows from (or shrinks to) its center, so a `B` with two holes can
become a ring with one. Each pair is resampled to the same number of points, keeping sharp corners, and
started where the points have least distance to travel, so the in-between shapes do not twist.

```python
start = vs.Polygon.regular(50, 50, 40, 5, fill="gold")
end = vs.circle(50, 50, 30, fill="teal")
frames = [vs.ops.interpolate(start, end, i / 10) for i in range(11)]
print(frames[5].tag, frames[5].get("fill"))
row = vs.Document(600, 100)              # the morph in six steps
row += vs.HStack(start, *frames[2:9:2], end, gap=20, padding=10, align="center")
row
```

In a scene's `step` this gives morphs and tweens per frame, for instance
`doc[0] = vs.ops.interpolate(start, end, seconds / self.duration)` (see
[Scenes and video](scenes-and-video.md#scenes)); `el.animate.morph(target)` writes the same morph as SMIL.

Attribute values inside elements that cannot blend (keywords such as `none`, font names, lists of different
lengths) switch halfway, as SMIL does. Called directly on two values it cannot blend, `interpolate` raises
`TypeError`.

Each kind of value blends with an interpolator from `vs.registry.interpolator`, a registry like the other
presets: `number`, `matrix`, `path`, `array`, `batch`, `element`, `sequence` (points and boxes too), `color`,
`length` (`"10px"` to `"20px"`, absolute units of different kinds in pixels) and `mapping` (dictionaries
key by key), tried in that order.
Register `f(a, b, t) -> value` for a type or predicate (`kind=`), for an attribute (`attribute=`), or both;
yours are tried first, and `replace=True` under a built-in's name changes how that kind blends. Attribute
interpolators reach every tween, morph and batch blend of that attribute. See
[Extending: interpolators](extending/motion.md#interpolators) for examples; packages ship interpolators
through the `vecscript.interpolator` entry-point group (see [Write an extension](extending/packages.md)).
