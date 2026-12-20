"""The invitation itself: the kicker, title and tagline on the sky, and the date panel under them."""

import svgwriter as svg


def header(title: str, *, date: str, time: str, place: str, display: svg.Typeface,
           family: svg.Typeface) -> svg.VStack:
    """A column of the kicker, *title*, tagline and a panel holding the date, time and place."""
    kicker = svg.text("YOU'RE INVITED", font_family=family, font_size=4.5, letter_spacing=1.1,
                      font_weight="bold").as_role("on_photo")
    heading = svg.text(title, font_family=display, font_style="italic",
                       font_variant_ligatures="normal").as_role("title")
    tagline = svg.text("Help keep our coast clean. All ages welcome.", font_family=family).as_role(
        "subtitle", "on_photo")
    when = svg.text(f"{date}  ·  {time}", font_family=family, font_weight="bold").as_role("subtitle", "on_photo")
    where = svg.text(place, font_family=family).as_role("caption", "on_photo")
    panel = svg.VStack(when, where, gap=2, padding=(5, 6), fill="panel", corner_radius=3)
    panel.interact.hover(opacity=0.9)
    return svg.VStack(kicker, heading, tagline, panel, gap=4, padding=(0, 1))
