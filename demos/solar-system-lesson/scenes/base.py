"""`LessonSlide`: what every slide shares, so each scene only draws its content."""

import svgwriter as svg

MARGIN = 80


class LessonSlide(svg.video.Scene):
    """A 720p slide at 30 fps on the theme's background, with a fading heading kept in front.

    Subclasses set `title` and `subtitle` and draw their content in :meth:`draw`; `speed` scales their clocks.
    """

    size = "video-720p"
    fps = 30
    title = ""
    subtitle = ""
    heading_top = MARGIN

    def __init__(self, speed: float = 1.0) -> None:
        self.speed = speed
        super().__init__()

    def build(self, doc: svg.Document) -> None:
        doc.rect(0, 0, self.width, self.height).as_role("background")
        header = self.heading(self.title, self.subtitle, y=self.heading_top)
        doc += header
        self.draw(doc)
        header.to_front()   # content drawn later must not cover the heading

    def draw(self, doc: svg.Document) -> None:
        """Draw the slide's content on *doc*, under the heading."""

    @staticmethod
    def heading(title: str, subtitle: str, *, x: float = MARGIN, y: float = MARGIN) -> svg.Group:
        """A title over a subtitle, the block's top-left corner at (x, y), fading in."""
        block = svg.VStack(svg.text(title).as_role("title"), svg.text(subtitle).as_role("subtitle"), gap=10,
                           align="start")
        block.place(x, y, at="top_left")
        block.animate.fade_in(0.8)
        return block
