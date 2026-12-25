"""The invitation itself: the kicker, title and tagline on the sky, and the date panel under them."""

import vecscript as vs


def header(title: str, *, date: str, time: str, place: str, display: vs.Typeface,
           family: vs.Typeface) -> vs.VStack:
    """A column of the kicker, *title*, tagline and a panel holding the date, time and place."""
    kicker = vs.text("YOU'RE INVITED", font_family=family, font_size=4.5, letter_spacing=1.1,
                      font_weight="bold").as_role("on_photo")
    heading = vs.text(title, font_family=display, font_style="italic",
                       font_variant_ligatures="normal").as_role("title")
    tagline = vs.text("Help keep our coast clean. All ages welcome.", font_family=family).as_role(
        "subtitle", "on_photo")
    when = vs.text(f"{date}  ·  {time}", font_family=family, font_weight="bold").as_role("subtitle", "on_photo")
    where = vs.text(place, font_family=family).as_role("caption", "on_photo")
    panel = vs.VStack(when, where, gap=2, padding=(5, 6), fill="panel", corner_radius=3)
    panel.interact.hover(opacity=0.9)
    return vs.VStack(kicker, heading, tagline, panel, gap=4, padding=(0, 1))
