# Animations, events and interpolators

What moves, what starts it, and how values blend between keyframes. {doc}`../animation` and
{doc}`../scenes-and-video` cover using them.

## Animations

`svg.registry.animation` holds two kinds of animation, both reached as `el.animate.<name>()` and sharing
one set of names, one `list()` and one unknown-name error.

A **keyframe animation** takes the element's `svg.types.Motion` and returns it. It writes SMIL, so it plays in
any browser:

```python
import svgwriter as svg


@svg.registry.animation
def rise(motion: svg.types.Motion, *, height: float = 8, duration: float = 1) -> svg.types.Motion:
    return motion.translate(0, -height, duration=duration / 2).translate(0, height, duration=duration / 2, begin=duration / 2)


dot = svg.circle(10, 10, 4)
dot.animate.rise(height=2).fade_out(begin=1)
dot
```

A **per-frame animation** (`per_frame=True`) is Python that a scene runs before every frame, with the
element and the time in seconds. Start from `element.home`, the element as it was when attached, so each
frame is computed afresh. Saving the scene as SVG or PowerPoint bakes it into keyframes; see
[Scenes and video](../scenes-and-video.md#per-frame-animations):

```python
@svg.registry.animation(per_frame=True)
def drift(element: svg.types.Drawable, seconds: float, *, speed: float = 20) -> None:
    element.matrix = element.home.matrix
    element.translate(speed * seconds, 0)


class Drifting(svg.video.Scene):
    width, height, duration = 100, 40, 2.0

    def build(self, doc):
        doc.circle(10, 20, 6).animate.drift(speed=30)


print(Drifting().bake().snapshot(1.0).root.find(svg.Circle).bbox.x)   # moved 30 to the right
print({"rise", "drift", "fade_in", "wiggle"} <= set(svg.registry.animation.list()))
svg.registry.animation.unregister("rise")
svg.registry.animation.unregister("drift")
```

Name the second parameter `progress` and the scene passes a number from 0 to 1 instead of seconds, so the
animation works for any length. It is 0 before the call's `begin=` (seconds, default 0) and 1 from
`begin + duration` on; `duration=` defaults to the scene's, and `ease=` shapes the curve (the keywords
are added to the animation's own options). `snapshot(progress=0.5)` shows the middle of the scene:

```python
@svg.registry.animation(per_frame=True)
def lengthen(element: svg.types.Drawable, progress: float, *, extra: float = 40) -> None:
    element.width = element.home.width + extra * progress


class Growing(svg.video.Scene):
    width, height, duration = 100, 20, 4.0

    def build(self, doc):
        doc.rect(0, 5, 10, 10).animate.lengthen(begin=1, duration=2, ease="ease-in-out")


print(Growing().snapshot(progress=0.5).root.find(svg.Rect).width)   # 2 s in: halfway, 30
svg.registry.animation.unregister("lengthen")
```

The decorator marks the function with `drift.per_frame = True`; a package that ships a per-frame
animation through the `svgwriter.animation` entry-point group sets that attribute itself.

## Events

Custom events register by name with the SVG 1.1 event they start on; see
[Animation](../animation.md#started-by-a-click-or-hover).

```python
svg.registry.event("longpress", svg_event="mousedown")
doc = svg.Document(60, 60)
doc.circle(30, 30, 20)
doc[0].animate.on("longpress").fade_out()
svg.registry.event.unregister("longpress")
doc
```

## Interpolators

Tweens, morphs, `svg.ops.interpolate` and baked scenes blend two values with an interpolator. svgwriter knows
numbers, points, colors, matrices and path data; register one for a value type of your own with `kind=`
(a class, whose instances match), or for one attribute with `attribute=`. Yours are tried before the
built-in ones:

```python
class Temperature:
    def __init__(self, celsius: float) -> None:
        self.celsius = celsius

    def __repr__(self) -> str:
        return f"Temperature({self.celsius})"


@svg.registry.interpolator(kind=Temperature)
def temperature(a: Temperature, b: Temperature, t: float) -> Temperature:
    return Temperature(a.celsius + (b.celsius - a.celsius) * t)


print(svg.ops.interpolate(Temperature(10), Temperature(30), 0.25))   # Temperature(15.0)


@svg.registry.interpolator(attribute="opacity")
def stepped_opacity(a: float, b: float, t: float) -> float:
    return round(a + (b - a) * t, 1)


faint, solid = svg.circle(10, 10, 5, opacity=0.1), svg.circle(10, 10, 5, opacity=0.9)
print(svg.ops.interpolate(faint, solid, 0.33).get("opacity"))   # blended with stepped_opacity
svg.registry.interpolator.unregister("temperature")
svg.registry.interpolator.unregister("stepped_opacity")
svg.show(faint, solid)
```

