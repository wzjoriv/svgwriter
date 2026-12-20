"""The foot of the poster: a rule, the organizer's sign-up link and the credit link."""

import svgwriter as svg


def footer(organizer: str, *, signup: str, credit: str, width: float, family: svg.Typeface) -> svg.VStack:
    """A rule and, under it, *organizer* linking to *signup* on the left and the credit on the right, *width* mm wide."""
    rule = svg.line(0, 0, width, 0, stroke_width=0.3).as_role("rule")
    signup_link = svg.A(
        svg.text(organizer, font_family=family).as_role("caption"), href=signup, target="_top"
    )
    credit_link = svg.A(
        svg.text("made with svgwriter", font_family=family).as_role("caption"), href=credit, target="_top"
    )
    return svg.VStack(
        rule,
        svg.HStack(signup_link, svg.Spacer(), credit_link, width=width),
        gap=4,
        align="stretch",
        width=width,
    )
