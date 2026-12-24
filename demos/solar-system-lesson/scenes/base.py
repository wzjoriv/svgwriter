"""`LessonSlide`: what every slide shares, so each scene only draws its content."""

from components import starfield

import svgwriter as svg

MARGIN = 80


class LessonSlide(svg.video.Scene):
    """A 720p slide at 30 fps on a starry sky, with a fading heading kept in front.

    Subclasses set `title` and `subtitle` and draw their content in :meth:`draw`, placing it from `page` (the
    background, whose edges are the slide's) and `header` (the heading block); `speed` scales their clocks.
    """

    size = "video-720p"
    fps = 30
    title = ""
    subtitle = ""
    heading_top = MARGIN
    """How far below the slide's top edge the heading starts."""

    def __init__(self, speed: float = 1.0) -> None:
        self.speed = speed
        super().__init__()

    def build(self, doc: svg.Document) -> None:
        self.page = doc.rect(0, 0, self.width, self.height).as_role("background")
        doc += starfield(self.page)
        self.header = self.heading(self.title, self.subtitle)
        self.header.place(self.page.top_left + (MARGIN, self.heading_top), at="top_left")
        doc += self.header
        self.draw(doc)
        self.header.to_front()   # content drawn later must not cover the heading

    def draw(self, doc: svg.Document) -> None:
        """Draw the slide's content on *doc*, under the heading."""

    @staticmethod
    def heading(title: str, subtitle: str) -> svg.VStack:
        """A title over a subtitle, fading in."""
        block = svg.VStack(svg.text(title).as_role("title"), svg.text(subtitle).as_role("subtitle"), gap=10,
                           align="start")
        block.animate.fade_in(0.8)
        return block
