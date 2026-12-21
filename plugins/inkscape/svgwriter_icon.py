"""Inkscape effect: insert one of svgwriter's built-in icons.

The icon is centered on the selection, or on the page when nothing is selected,
and painted in the chosen color.
"""

from __future__ import annotations

from svgwriter_extension import fail, parser, run

__all__ = ["inkscape_color", "main"]

OPAQUE = 255


def inkscape_color(value: str) -> tuple[str, float]:
    """A color from Inkscape's color picker as a hex color and an opacity.

    Parameters
    ----------
    value : str
        The picker's value: an RGBA integer (``"255"`` is opaque black), or any
        color svgwriter reads.

    Returns
    -------
    tuple of (str, float)
        The color and its opacity from 0 to 1.

    Examples
    --------
    >>> inkscape_color("4278190335")
    ('#ff0000', 1.0)
    >>> inkscape_color("tomato")
    ('tomato', 1.0)
    """
    text = value.strip()
    number = int(text, 0) if text.lstrip("-").isdigit() or text.lower().startswith("0x") else None
    if number is None:
        return text, 1.0
    number &= 0xFFFFFFFF
    return f"#{number >> 8:06x}", round((number & OPAQUE) / OPAQUE, 3)


def main(argv: list[str] | None = None) -> None:
    """Add the icon named by ``--name`` and print the drawing."""
    import svgwriter as svg
    from svgwriter.tools import host

    arguments = parser("Insert an svgwriter icon into an Inkscape drawing.")
    arguments.add_argument("--name", default="ui.star", help="icon name, as svg.icons.list() gives it")
    arguments.add_argument("--size", type=float, default=24.0, help="width and height in user units")
    arguments.add_argument("--color", default="255", help="color, as Inkscape's color picker gives it")
    arguments.add_argument("--filled", default="false", help="true for the solid variant")
    options, _ = arguments.parse_known_args(argv)
    doc = host.load(options.input_file)
    if options.size <= 0:
        fail("Size must be greater than 0.")
    color, opacity = inkscape_color(options.color)
    try:
        icon = svg.icon(options.name.strip(), size=options.size, filled=options.filled.lower() == "true", color=color)
    except (LookupError, ValueError) as error:
        fail(str(error).strip("'\""))
    icon.label = options.name.strip()
    if opacity < 1:
        icon.opacity = opacity
    boxes = [box for box in (element.bbox for element in host.selected(doc, options.ids)) if box is not None]
    if boxes:
        left = min(box.x for box in boxes)
        top = min(box.y for box in boxes)
        right = max(box.x + box.width for box in boxes)
        bottom = max(box.y + box.height for box in boxes)
    else:
        view = doc.root.view_box
        left, top = (view.min_x, view.min_y) if view else (0.0, 0.0)
        right = left + (view.width if view else float(doc.width or 0))
        bottom = top + (view.height if view else float(doc.height or 0))
    doc.add(icon).translate((left + right - options.size) / 2, (top + bottom - options.size) / 2)
    host.write(doc)


if __name__ == "__main__":
    run(main)
