"""`LessonSlide`: what every slide shares, so each scene only draws its content."""

import svgwriter as svg

MARGIN = 80
TITLE_BASELINE = 62      # below the heading's top, for the theme's 64 px title
SUBTITLE_BASELINE = 112  # and its 26 px subtitle, 10 px under the title


class LessonSlide(svg.Scene):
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
        """A title over a subtitle, the block's top-left corner at (x, y), fading in.

        The lines sit on explicit baselines rather than in a `VStack`: the frame renderer drops a transform
        on a text element, so stacked text would overlap in the GIF and video.
        """
        block = svg.Group(svg.text(title, x=x, y=y + TITLE_BASELINE).as_role("title"),
                          svg.text(subtitle, x=x, y=y + SUBTITLE_BASELINE).as_role("subtitle"))
        block.animate.fade_in(0.8)
        return block
