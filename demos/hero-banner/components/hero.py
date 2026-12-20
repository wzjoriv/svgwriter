"""The hero's words: the headline with its tagline and a call-to-action button."""

import svgwriter as svg


def cta_button(label: str, *, href: str, role: str = "button", height: float = 52, size: float = 18) -> svg.Overlay:
    """A pill button linking to *href* that dims on hover and flashes when pressed, in the theme's *role*."""
    text = svg.text(label, font_size=size, font_weight="bold").as_role(f"{role}.label")
    pill = svg.Overlay(text, padding=(0, height * 0.55), height=height, corner_radius=height / 2, fill=role)
    pill.link(href, target="_top")
    pill.interact.button()
    return pill


def hero_copy(headline: str, tagline: str, action: str, *, href: str, learn: str) -> svg.VStack:
    """The bold *headline*, *tagline* and two buttons (the *action* pill and the *learn* link) in a column."""
    title = svg.TextBlock(headline, font_size=58, font_weight="bold", line_height=1.1).as_role("title")
    lead = svg.TextBlock(tagline, font_size=20, line_height=1.45).as_role("subtitle")
    more = svg.text(f"{learn}  →", font_size=18, font_weight="bold").as_role("link")
    more.link(f"{href}/docs", target="_top")
    more.interact.hover(opacity=0.7)
    buttons = svg.HStack(cta_button(action, href=f"{href}/start"), more, gap=28, align="center")
    return svg.VStack(title, lead, buttons, gap=24, width=540)
