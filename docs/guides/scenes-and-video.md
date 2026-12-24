# Scenes and video

Motion driven by Python rather than written as SMIL: scenes, per-frame updates, reusable per-frame animations, video
files in and out, and baking that motion back into SMIL so an SVG plays it in a browser. Element animation
itself (presets, easing, tweening) is in the [Animation guide](animation.md).

## Python updates and SMIL together

A scene can drive the same drawing from Python (`step`) and from SMIL. For each
frame at time `t`:

1. `step(t)` runs first and changes the document;
2. SMIL is then applied at `t` on a copy of the result (`doc.snapshot(t)`), and that copy is drawn.

Python and SMIL on different attributes simply combine. On the same attribute SMIL wins, since it is
applied last, unless the animation has `additive="sum"`, which adds to whatever `step` set (every
transform preset is additive, so `step` can move an element that a preset is spinning). The
duration defaults to the end of the last SMIL animation. Python does not run in a browser, so
`doc.save("x.svg")` keeps only the SMIL; a scene's `save("x.svg")` bakes the Python motion into SMIL
first (see [Baking](#baking-python-animation-into-smil)). Video, GIF, APNG and WebP exports include both,
and `scene.snapshot(t)` returns the frame at `t` with per-frame animations, `step` and SMIL applied.

```python
import svgwriter as svg

class Drift(svg.video.Scene):
    width, height, fps = 120, 120, 24     # duration: 2 s, the last SMIL end

    def build(self, doc):
        self.dot = doc.circle(60, 60, 10, fill="gold")
        self.dot.animate.fade_in(0.5).tween("r", 10, 30, duration=2)

    def step(self, seconds):
        self.dot.cx = 30 + 30 * seconds   # Python moves it
        self.dot.r = 5                    # ignored: the r tween wins

frame = Drift().snapshot(1.0)                   # cx 60 from Python, r 20 from SMIL, fully faded in
frame
```

## Video files

`to_video()` draws every frame and hands it to a video backend (ffmpeg, when it is installed), returning the
video as `svg.video.Footage`; `footage.save(path)` copies it out. A document plays its SMIL; a scene runs its
Python too:

```python
doc = svg.Document(100, 100)
doc.circle(50, 50, 20, fill="tomato").animate.fade_in(duration=1)

# doc.to_video(fps=30).save("fade.mp4")
# doc.save("fade.webm", fps=30)          # the same in one step: .mp4, .webm, .mov and .m4v
# Pulse().to_video(format="gif")         # a scene (below); also "webm", "mov", "m4v", "apng"
doc
```

Videos are kept in a cache by content: rendering the same drawing with the same settings again returns
the cached file at once, and any change to the drawing at any frame renders anew. The cache holds the 64
most recently used videos, up to 1 GB, and `svg.video.clear_cache()` empties it (`SVGWRITER_VIDEO_CACHE`
moves it); `to_video(cache=False)` skips it.

The built-in `"raster"` renderer returns raw RGBA frames. Any callable `renderer(document, seconds)` that
returns PNG bytes or a uint8 `(H, W, 4)` array works, as does a `"module:function"` name; a custom
renderer is known to the cache only by its name, so pass `cache=False` while changing one. With no backend
that can write the file, saving raises `FFmpegNotFoundError` before any rendering; GIF, APNG and numbered
PNG frames always work, through the built-in encoders. A stalled ffmpeg is stopped, with every process it
started, after two minutes without progress.

To work with frames rather than a video, `svg.video.frames(doc, fps=, renderer="raster")` yields each
`svg.video.Frame` without encoding; `frame.save("frame.png")` writes one as PNG, JPEG or WebP and
`frame.export("webp")` returns the file's bytes.

## Choosing a video backend

A video backend writes frames into video files, reads them back, or both. Four are built in, tried in this
order:

| Backend | Writes | Reads | Runs when |
|---------|--------|-------|-----------|
| `ffmpeg` | every container ffmpeg knows: `.mp4`, `.webm`, `.mov`, `.m4v`, `.mkv`, `.gif`, `.apng`, PNG frames | any video | the ffmpeg program is found (`SVGWRITER_FFMPEG`, else `PATH`) |
| `pyav` | `.mp4`, `.m4v`, `.mov`, `.mkv`, `.webm` | any video | the optional `av` package is installed (`pip install "pysvgwriter[video]"`) |
| `webcodecs` | `.mp4`, `.m4v`, `.mov`, `.webm` | the same | in the browser (Pyodide), through the page's `VideoEncoder` and `VideoDecoder` |
| `builtin` | `.gif`, `.apng`, PNG frames | nothing | always |

Each call takes the first backend that runs here and handles the file, so the same script makes MP4 with
ffmpeg on a desktop and with WebCodecs in a browser, and GIF anywhere. `svgwriter doctor` lists the
backends and marks the one in use. To pick one, pass it per call or for the session:

```python
doc.to_video(format="gif", encoder="builtin")              # this call only
svg.video.backends.use("builtin")                          # from now on
svg.video.backends.use(None)                               # automatic again
with svg.video.backends.use("builtin"):                    # inside the block only
    doc.to_video(format="apng")
# doc.save("fade.mp4", encoder="pyav")                     # also doc.save, scene.save, footage.save
# svg.video.Footage("clip.mp4", decoder="pyav")            # reading
```

Every API that writes video takes `encoder=` (`doc.to_video`, `doc.save` of a video file, `scene.to_video`,
`scene.save`, `footage.save`, `sweep.save`, `svgwriter animate --encoder`), and `Footage` takes `decoder=`. A chosen
backend that cannot handle the file raises a `ValueError` naming the ones that can. Settings live on the
backend: `svg.video.backends.ffmpeg.configure(executable="/opt/ffmpeg/bin/ffmpeg")` is an ffmpeg backend
that runs that program, usable wherever a name is. Earlier versions spelled this `ffmpeg="/path"`, which now
raises an error showing the new form.

Your own backend subclasses `svg.video.VideoBackend`, names the suffixes it writes and reads, and registers
with `svg.registry.video_backend.register(backend)`. Automatic selection tries it after the built-in ones,
except that a backend naming a suffix comes before one that takes any file.

## Scenes

A `svg.video.Scene` subclass is one animation: class attributes set `width`, `height`, `fps`, `duration` and
`renderer` (defaults 640 by 360, 30 fps, the SMIL length, `"raster"`), and `theme` the document's
[theme](themes.md) (`theme = svg.themes.get("one").dark`; default the current one), `build(doc)` draws into an empty
document of that size once, and `step(seconds)` sets the state for each frame. SMIL animations in
the drawing play as well, so a scene can use presets, Python, or both.

```python
class Pulse(svg.video.Scene):
    width, height, fps, duration = 120, 120, 24, 2.0

    def build(self, doc):
        doc.rect(0, 0, 120, 120, fill="midnightblue")
        self.dot = doc.circle(60, 60, 10, fill="gold")
        self.dot.animate.fade_in(0.5)

    def step(self, seconds):
        self.dot.r = 10 + 30 * seconds / self.duration

pulse = Pulse()
still = pulse.snapshot(1.0).export("png")  # PNG bytes of the frame at 1 s
pulse.snapshot(1.0)                    # the same frame as a Document
frames = list(pulse.frames())    # 48 frames, not encoded
frames[12].save("frame.png")    # one frame as an image; frames[12].export("webp") for bytes
# pulse.to_video()               # the video as svg.video.Footage, cached
# pulse.save()                   # Pulse.mp4; or save("pulse.gif"), save("pulse.png") for numbered frames
frames[12]
```

`build` receives the document rather than returning one, so the size is declared once, as class
attributes, and `build` holds only drawing code. It runs when the scene is created; keep the elements
that `step` changes on `self`. `step` gets absolute time, so frames can be drawn in any order. In a
notebook a scene displays as its animated SVG; once you move it yourself (`scene.step(t)`, `scene.snapshot(t)` or
`scene.time = t`) it shows that moment as a still, and `scene.time = None` plays it again. `svg.video.Scene(doc)`
animates an existing document as it is.

A file can hold any number of scenes. A class whose name starts with `_` is skipped, so a shared base
class stays out of the list. `svg.video.load_scenes` returns them, and the command line renders them:

```console
$ python -m svgwriter animate scenes.py --list            # print the scene names
$ python -m svgwriter animate scenes.py                   # every scene to <Name>.mp4
$ python -m svgwriter animate scenes.py Intro Outro --format gif
$ python -m svgwriter animate scenes.py:Intro -o intro.webm
$ python -m svgwriter animate mypackage.scenes:Intro      # an importable module
$ python -m svgwriter render scenes.py Intro --at 1.5   # one frame to Intro.png
```

`--fps`, `--duration` and `--renderer` override the scene's settings. An `.svg` file is accepted too and
plays its SMIL. See `tutorial/07_motion/03_scenes/scenes.py`.

## Per-frame animations

A per-frame animation is Python motion you can reuse: a function of the element and the time in seconds
that a scene runs before every frame. Register it with `@svg.registry.animation(per_frame=True)`, the
registry of the ready-made animations; the element and the time come first, and every option is
keyword-only with a default (checked when the function is decorated):

```python
import math

@svg.registry.animation(per_frame=True)
def sway(element: svg.types.Drawable, seconds: float, *, angle: float = 10, period: float = 2) -> None:
    """Rock about the anchor by up to *angle* degrees."""
    element.matrix = element.home.matrix
    element.rotate(angle * math.sin(2 * math.pi * seconds / period))


class Garden(svg.video.Scene):
    width, height, duration = 160, 100, 2.0

    def build(self, doc):
        stem = doc.rect(76, 30, 8, 60, fill="seagreen", anchor="bottom")
        stem.animate.sway(angle=15)                        # by name, once it is in the scene
        self.sun = self.attach(doc.circle(30, 25, 12, fill="gold"), svg.video.per_frame.bob, height=6)

    def step(self, seconds):
        self.sun.fill = svg.Color(1, 0.84 - 0.3 * seconds / self.duration, 0)

garden = Garden()
motion = garden.bake(loop=True)   # an SVG that plays the sway and the sun's color
svg.registry.animation.unregister("sway")
motion
```

`self.attach(element, function, **options)` is typed with the function's own options, so editors
complete and check them, and it returns the element; `element.animate.<name>(...)` does the same by
name once the element is in a scene's document (outside one it raises `ValueError`). There it shows only
the animation's options (`element.animate.bob(height=, period=)`), in editors and `inspect.signature` alike. They run in
the order they were attached, all before `step(seconds)`, so `step` sees their result.

`element.home` is a copy of the element taken when its first per-frame animation is attached. Start each frame
from it (`element.matrix = element.home.matrix`, then a relative move) rather than from the current state: the
motion is computed afresh every frame, so it never drifts and frames can be drawn in any order. The
built-in per-frame animations `wiggle`, `bob` and `breathe` (in `svg.video.per_frame`) work this way,
about the element's anchor. They share `svg.registry.animation` with the keyframe animations, so one
`list()`, one set of names and one unknown-name error cover both, and `name=` and `replace=True` work as
for any registry.

A per-frame animation whose second parameter is named `progress` gets 0..1 instead of seconds, over the
call's `duration=` (default: the scene's) from `begin=`, eased by `ease=`; it is 0 before and 1 after:

```python
@svg.registry.animation(per_frame=True)
def slide(element: svg.types.Drawable, progress: float, *, distance: float = 50) -> None:
    element.matrix = element.home.matrix
    element.translate(distance * progress, 0)


class Slider(svg.video.Scene):
    width, height, duration = 120, 30, 4.0

    def build(self, doc):
        doc.circle(10, 15, 8).animate.slide(distance=80, begin=1, duration=2, ease="ease-out")

middle = Slider().snapshot(progress=0.5)   # the scene's middle, 2 s; seconds and progress are exclusive
svg.registry.animation.unregister("slide")
middle
```

## Baking Python animation into SMIL

`scene.bake()` returns a copy of the document whose SMIL plays what the per-frame animations and `step` do, so
the animation runs anywhere SMIL does. Saving a scene as `.svg`, `.svgz`, `.html` or `.pptx` bakes it
automatically (no ffmpeg needed):

```python
frame = garden.bake().snapshot(1.0)             # bake() is a Document; garden.document keeps its Python state
                                          # the frame is the one the video shows at 1 s
# garden.save("garden.svg")               # plays in a browser like the video
# garden.save("garden.pptx")              # slide effects where PowerPoint has them
frame
```

A scene whose motion ends where it starts can loop forever: set `loop = True` on the class (or pass
`bake(loop=True)`) and the baked animations repeat indefinitely in browsers and notebooks.

The scene is sampled `fps` times a second (`bake(fps=...)` to change it) and every element is compared
from sample to sample:

| Change | Baked as |
|---|---|
| Numbers in attributes and properties (`x`, `r`, `opacity`, `stroke-width`, `points`, ...) | `<animate>` with `values`/`keyTimes`, interpolated |
| Colors | `<animate>` between colors, interpolated |
| Path `d` | interpolated while the commands keep their shape, switching where they change |
| Transforms | `<animateTransform>` for translate, then rotate, skew and scale about the element's center |
| `class`, keywords and other text values | `<set>` at each change |
| Text content | one copy of the text element per text, shown in turn with `visibility` sets |
| Elements added or removed | `visibility` sets |

Each channel keeps only the keyframes it needs: a straight run becomes two keyframes, and a curve keeps
as many as hold every sample within `tolerance` (default 0.01, in user units, degrees, scale factors or
color channels from 0 to 1). A property set in the inline `style` moves to an attribute, which SMIL
animates. The document's own SMIL is kept and plays on top of the baked animation, exactly as it plays
on top of `step` in the video. What SMIL cannot express (an element moving to another parent, an id
changing, CSS declarations that are not SVG properties, an attribute removed with no initial value) is
left out and listed in one warning. Baking runs `step` for every sample, so it leaves the scene at its
last moment.


## Video in

`svg.video.Footage(path)` reads a video lazily through a video backend (`decoder=` picks one, as above):
`footage[i]` is frame `i` as an `svg.Image`, `footage.frame(seconds)` the frame shown at that time, and
iterating streams every frame. Slices and `footage.trim(start, end)` (in seconds) are views of the same
frames, so cutting costs nothing until a frame is used; `footage.save(path)` writes a view as a new file.
`svg.video.Footage.from_array(frames, fps=)` makes footage from a `(count, height, width[, channels])` array
or a list of images.

In the browser, frames come from the page's WebCodecs decoder, which only answers asynchronously:
`footage = await svg.video.Footage("clip.mp4").load_async()` decodes every frame once, and the footage it
returns works like any other. Under JavaScript Promise Integration, `footage[i]` also works directly. MP4, MOV
(H.264, VP9) and WebM (VP8, VP9, H.264) files are read this way; the alpha channel of a transparent WebM
is not.

## Video in a drawing

`doc.video(source, x, y, width, height)` places an `svg.Video`: footage (or a video file) that plays with
the document. `doc.add(footage)` does the same at the origin.

```python
doc = svg.Document(320, 180)
clip = doc.video("footage.mp4", 0, 0, 320, 180, start=5, controls=True, loop=True)
doc.text("Live", x=16, y=32, fill="white")
doc.save("page.svg")      # plays in a browser
doc.save("overlay.mp4", duration=3)
doc
```

`start` is the second of footage shown when the document begins; at document time `t` the frame at
`start + t` shows, holding the last frame at the end unless `loop=True`. `time` picks the still frame (the
poster, `start` by default). `controls`, `autoplay` (on by default), `loop` and `muted` (on by default;
browsers only autoplay muted video) are the playback switches, and `src=` sets the address browsers play,
such as a URL for a published page.

What each output does with a video:

| Output | The video |
|--------|-----------|
| SVG, HTML | a live HTML `<video>` in a `<foreignObject>` over the poster `<image>`, so browsers play it and other viewers show the poster; `to_string(plain=True)` writes the poster alone |
| PNG, PDF, EPS and other stills | the poster; `doc.snapshot(t)` shows the frame at that moment |
| `to_video()`, `.mp4`, `.gif`, ... | the footage frame by frame in time with the document, through any filter on the video |
| PowerPoint | the file embedded as a movie, with the poster |
| Opening a saved SVG | an `svg.Video` again; a relative path is found next to the SVG file |

A filter on the video applies to every frame in every output, browsers included. Footage made with
`Footage.from_array` has no file to play, so it is written as its poster. With `autoplay=False` the
poster stays until `video.time` changes, so a scene's `step` can drive the footage by hand:

```python
class Overlay(svg.video.Scene):
    width, height, duration = 320, 180, 3.0

    def build(self, doc):
        self.backdrop = doc.video("footage.mp4", autoplay=False)

    def step(self, seconds):
        self.backdrop.time = 5 + seconds / 2   # half speed

# Overlay().to_video().save("overlay.mp4")
```
