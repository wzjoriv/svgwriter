"""# Solar System lesson

A five-slide classroom lesson on the Solar System, written as `Scene` classes: a title slide with the lesson's
goals, "Eight planets" (the orbits to scale while each planet circles the Sun), "The planets in 3D" (`scene3d`
spheres on tilted rings, labeled through projected anchors), "700× wider" (the Sun beside
Betelgeuse with a row of 100 Suns counted up) and a quiz whose answers appear when their question is clicked.
The PowerPoint deck has one slide per scene, its animations as slide effects and the quiz answers on click
triggers; the video and the animated SVGs show the same slides.
"""

# %%
from scenes import Betelgeuse, Orbits3D, Planets, Quiz, TitleSlide

import svgwriter as svg

# %% [markdown]
# Each slide lives in `scenes/`: `LessonSlide` (`scenes/base.py`) holds what they share (the 720p size, the
# frame rate, the `speed` time scale, the starry background and a heading that fades in and stays in front), so
# every scene only draws its content, placed from the background's edges and the heading. The planets' orbits use
# the project's `orbit` per-frame animation, the planet table comes from `data.py` and the Betelgeuse slide counts
# Suns on `components.Counter`.
#
# `scenes` is the project's entry: one slide (and clip) each. Two controls, a time scale and which clip, drive the same
# scenes through a function that bakes the chosen one, which `svg.explore` shows in a notebook.

# %%
scenes = [TitleSlide, Planets, Orbits3D, Betelgeuse, Quiz]
CLIPS = {"Title": TitleSlide, "Eight planets": Planets, "In 3D": Orbits3D, "700× wider": Betelgeuse, "Quiz": Quiz}


@svg.widgets.controls(
    scene=svg.widgets.Segmented(list(CLIPS)),
    speed=svg.widgets.Slider(0.25, 4, step=0.25, label="time scale"),
)
def lesson(doc: svg.Document, *, scene: str = "Eight planets", speed: float = 1.0) -> svg.Document:
    """The chosen clip with its clock running *speed* times as fast, baked into an animated document."""
    return CLIPS[scene](speed).bake()

# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
