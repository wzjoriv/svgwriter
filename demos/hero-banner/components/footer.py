"""The foot of the page: link columns, a rule and a line of small print."""

import svgwriter as svg

from .nav import logo

COLUMNS = {
    "Product": ("Features", "Pricing", "Changelog"),
    "Company": ("About", "Careers", "Contact"),
    "Learn": ("Docs", "Guides", "Community"),
}


def column(title: str, names: tuple[str, ...], *, href: str) -> svg.VStack:
    """A bold *title* over *names*, each a link under *href* that brightens on hover."""
    entries = []
    for name in names:
        entry = svg.text(name, font_size=16).as_role("nav.link")
        entry.link(f"{href}/{name.lower()}", target="_top")
        entry.interact.hover(opacity=0.6)
        entries.append(svg.Overlay(entry, height=20, align="top_left"))
    return svg.VStack(svg.text(title, font_size=16, font_weight="bold").as_role("text"), *entries, gap=10)


def footer(name: str, *, href: str, width: float, motto: str) -> svg.VStack:
    """The logo with *motto* and the link columns, a rule and the small print for *name*, *width* wide."""
    brand = svg.VStack(logo(name, size=22), svg.TextBlock(motto, width=260, font_size=15, line_height=1.5).as_role(
        "caption"), gap=14)
    links = svg.HStack(*(column(title, names, href=href) for title, names in COLUMNS.items()), gap=80)
    columns = svg.HStack(brand, svg.Spacer(), links, width=width, align="start")
    rule = svg.line(0, 0, width, 0).as_role("rule")
    small = svg.text(f"© 2026 {name}, Inc. A made-up product for a demo.", font_size=14).as_role("caption")
    small.link(href, target="_top")
    return svg.VStack(columns, rule, small, gap=28, align="stretch", width=width)
