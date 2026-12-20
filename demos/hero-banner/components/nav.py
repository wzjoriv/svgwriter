"""The top bar: the logo and name at the left, the page links and a sign-up pill at the right."""

import svgwriter as svg

from .hero import cta_button

LINKS = ("Product", "Pricing", "Docs", "Blog")


def logo(name: str) -> svg.HStack:
    """A small drop mark beside the product *name*."""
    drop = svg.path("M0 -13 C10 -2 12 4 12 8 A12 12 0 0 1 -12 8 C-12 4 -10 -2 0 -13 Z").as_role("logo")
    return svg.HStack(drop, svg.text(name, font_size=26, font_weight="bold").as_role("title"), gap=12, align="center")


def nav(name: str, *, href: str, width: float) -> svg.HStack:
    """The bar *width* wide: *name* on the left, then links that brighten on hover, then a "Sign up" pill."""
    links = []
    for label in LINKS:
        link = svg.text(label, font_size=17).as_role("nav.link")
        link.link(f"{href}/{label.lower()}", target="_top")
        link.interact.hover(opacity=0.6)
        links.append(svg.Overlay(link, height=24, align="top_left"))
    home = logo(name)
    home.link(href, target="_top")
    return svg.HStack(home, svg.Spacer(), *links, cta_button("Sign up", href=f"{href}/signup", role="button.small",
                      height=40, size=16), width=width, padding=(22, 56), gap=34, align="center")
