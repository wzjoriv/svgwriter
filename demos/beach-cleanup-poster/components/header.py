"""The invitation itself: the title block on the sky and the date panel under it."""

import svgwriter as svg


def header(title: str, *, date: str, time: str, place: str, x: float, width: float,
           display: svg.Typeface, family: svg.Typeface) -> svg.Group:
    """The kicker, *title* and tagline at *x* mm, then a panel *width* mm wide with the date, time and place."""
    group = svg.Group()
    group += svg.text("YOU'RE INVITED", x=x + 1, y=26, font_family=family, font_size=4.5, letter_spacing=2.2,
                      font_weight="bold").as_role("on_photo")
    group += svg.text(title, x=x, y=50, font_family=display, font_style="italic").as_role("title")
    group += svg.text("Help keep our coast clean. All ages welcome.", x=x + 1, y=62,
                      font_family=family).as_role("subtitle", "on_photo")
    when = svg.rect(x, 70, width, 18).as_role("panel")
    when.interact.hover(opacity=0.9)
    group += when
    group += svg.text(f"{date}  ·  {time}", x=x + 5, y=78, font_family=family,
                      font_weight="bold").as_role("subtitle", "on_photo")
    group += svg.text(place, x=x + 5, y=84.5, font_family=family).as_role("caption", "on_photo")
    return group
