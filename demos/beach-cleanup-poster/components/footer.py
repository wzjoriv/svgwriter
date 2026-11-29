"""The foot of the poster: a rule, the organiser's sign-up link and the credit link."""

import svgwriter as svg


def footer(organiser: str, *, signup: str, credit: str, width: float, y: float, margin: float,
           family: svg.Typeface) -> svg.Group:
    """A rule across *width* mm at *y*, *organiser* linking to *signup* on the left and the credit on the right."""
    group = svg.Group()
    group += svg.line(margin, y, width - margin, y, stroke_width=0.3).as_role("rule")
    group += svg.A(svg.text(organiser, x=margin, y=y + 7, font_family=family).as_role("caption"),
                   href=signup)   # clickable in the SVG and the PDF
    group += svg.A(svg.text("made with svgwriter", x=width - margin, y=y + 7, text_anchor="end",
                            font_family=family).as_role("caption"), href=credit)
    return group
