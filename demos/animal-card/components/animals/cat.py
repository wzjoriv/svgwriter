"""The cat: a round gray face with pointed ears, a white muzzle and whiskers."""

import vecscript as vs

from ._colors import INK, WHITE
from ._parts import arc, pair, shade


def draw(doc: vs.Group) -> None:
    """Draw a cat's face: a round gray head with forehead stripes, pointed ears, slit-eyed green eyes, whiskers."""
    gray, stripe, pink, green = "#94a3b8", "#64748b", "#f9a8d4", "#84cc16"
    head = vs.circle(60, 66, 40)
    ear = vs.polygon([head.at(0.56), head.at(0.63) + (-head.r * 0.14, -head.r * 0.7), head.at(0.72)])
    ears = pair(ear.round_corners(2.5), head)
    inner = pair(ear.offset(-6) - head.offset(-6), head)
    stripes = head & vs.group(*(vs.rect(0, 0, 5, head.r * 0.45, rx=2.5).place(head.top_center + (dx, -2), at="top_center")
                                 for dx in (-11, 0, 11)))
    eye = vs.ellipse(head.center + (-head.r * 0.4, -head.r * 0.12), 8.5, 10)
    lens = eye.copy().update(rx=eye.ry)
    pupil = lens.copy().translate(eye.rx * 0.75, 0) & lens.copy().translate(-eye.rx * 0.75, 0)
    cheek = vs.circle(head.center + (-head.r * 0.17, head.r * 0.4), head.r * 0.22)
    muzzle = pair(cheek, head)
    nose = vs.polygon([(-5, 0), (5, 0), (0, 5)]).round_corners(1.5).place(muzzle.top_center + (0, 2), at="top_center")
    smile = vs.circle(cheek.center + (0, -cheek.r * 0.35), cheek.r * 0.55)
    whisker = vs.group(*(vs.line(*(cheek.center_left + (cheek.r * 0.3, dy * 0.3)),
                                   *(cheek.center_left + (-head.r * 0.6, dy)),
                                   stroke=WHITE, stroke_width=1.8, stroke_linecap="round") for dy in (-6, 3)))
    doc.add(vs.path(ears, fill=gray), vs.path(inner, fill=pink), head.update(fill=gray),
            vs.path(stripes, fill=stripe), shade(head, fill=stripe, fill_opacity=0.3),
            vs.path(muzzle, fill=WHITE), vs.path(pair(eye, head), fill=green),
            vs.path(pair(pupil, head), fill=INK),
            nose.update(fill=pink), arc(smile, 0.1, 0.4, INK, 1.8),
            arc(smile.copy().flip_x(about=head.center), 0.1, 0.4, INK, 1.8),
            whisker, whisker.copy().flip_x(about=head.center))
