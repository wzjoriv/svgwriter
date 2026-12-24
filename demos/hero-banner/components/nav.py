"""The top bar: the logo and name at the left, the page links and a sign-up pill at the right."""

import svgwriter as svg

from .hero import cta_button

LINKS = ("Product", "Pricing", "Docs", "Blog")


def drop(radius: float) -> svg.Path:
    """A drop: a circle of *radius* joined by a square standing on one corner at its center, pointing up."""
    body = svg.circle(0, 0, radius)
    tip = svg.rect(0, 0, radius, radius).rotate(-135, about=(0, 0))
    return body | tip


def logo(name: str, *, size: float = 26) -> svg.HStack:
    """A small drop mark beside the product *name*, set *size* units tall."""
    mark = drop(size * 0.42).as_role("logo")
    return svg.HStack(mark, svg.text(name, font_size=size, font_weight="bold").as_role("title"), gap=size * 0.45,
                      align="center")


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
