"""The foot of the poster: a rule, the organizer's sign-up link and the credit link."""

import vecscript as vs


def footer(organizer: str, *, signup: str, credit: str, width: float, family: vs.Typeface) -> vs.VStack:
    """A rule and, under it, *organizer* linking to *signup* on the left and the credit on the right, *width* mm wide."""
    rule = vs.line(0, 0, width, 0, stroke_width=0.3).as_role("rule")
    signup_link = vs.A(
        vs.text(organizer, font_family=family).as_role("caption"), href=signup, target="_top"
    )
    credit_link = vs.A(
        vs.text("made with vecscript", font_family=family).as_role("caption"), href=credit, target="_top"
    )
    return vs.VStack(
        rule,
        vs.HStack(signup_link, vs.Spacer(), credit_link, width=width),
        gap=4,
        align="stretch",
        width=width,
    )
