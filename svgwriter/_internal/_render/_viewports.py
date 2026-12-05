"""
Nested ``<svg>`` viewports rewritten as placed, clipped groups, which skia's SVG renderer draws faithfully.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._constants import NESTED_VIEWPORT_ID, PERCENT, USE_GEOMETRY, VISIBLE_OVERFLOW

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix

__all__ = ["flatten_viewports", "viewport_matrix"]


def _length(element: Element, name: str, extent: float, default: str) -> float:
    from ...model.units.lengths import Length, Unit

    length = Length.parse(element.get(name, default))
    return length.value * extent / PERCENT if length.unit is Unit.PERCENT else float(length.to_user_units())


def _fit(element: Element, width: float, height: float) -> Matrix | None:
    """The ``viewBox`` mapping of *element* into its *width* by *height* viewport; None without a viewBox."""
    from ...model.attributes.viewbox import PreserveAspectRatio, ViewBox
    from ...model.transform.matrix import Matrix
    from ._layers import fit_box

    box = element.get("viewBox")
    box = box if isinstance(box, ViewBox) or box is None else ViewBox.parse(str(box))
    if box is None or not box.width or not box.height:
        return None
    ratio = element.get("preserveAspectRatio")
    ratio = ratio if isinstance(ratio, PreserveAspectRatio) else (
        PreserveAspectRatio.parse(str(ratio)) if ratio is not None else PreserveAspectRatio())
    return fit_box(width, height, box.width, box.height, ratio) @ Matrix.translate(-box.min_x, -box.min_y)


def viewport_matrix(nested: Element) -> Matrix:
    """The matrix from a nested ``<svg>``'s user space to its parent's: ``x``/``y`` placement and ``viewBox`` fit.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._viewports import viewport_matrix
    >>> doc = svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
    ...                                '<svg x="10" width="50" height="50" viewBox="0 0 5 5"/></svg>')
    >>> viewport_matrix(doc.root.children[0]).map(1, 1)
    Point(x=20.0, y=10.0)
    """
    from ...model.transform.matrix import IDENTITY, Matrix
    from ._layers import viewport_extent

    extent = viewport_extent(nested)
    fit = _fit(nested, _length(nested, "width", extent[0], "100%"), _length(nested, "height", extent[1], "100%"))
    return Matrix.translate(_length(nested, "x", extent[0], "0"), _length(nested, "y", extent[1], "0")) @ (fit or IDENTITY)


def flatten_viewports(root: Element) -> None:
    """Replace every nested ``<svg>`` under *root* by groups that place, fit and clip its content.

    The content keeps its identity (ids stay valid): it moves into a group carrying the
    ``viewBox`` mapping, inside a group translated to ``x``/``y`` and clipped to the viewport
    unless ``overflow`` shows it.

    Parameters
    ----------
    root : Element
        A render copy; it is changed in place.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._viewports import flatten_viewports
    >>> doc = svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
    ...                                '<svg x="2" width="5" height="5"><rect width="9" height="9"/></svg></svg>')
    >>> flatten_viewports(doc.root)
    >>> [e.tag for e in doc.root.iter()]
    ['svg', 'clipPath', 'rect', 'g', 'g', 'rect']
    """
    from ...model.elements import ClipPath, Group, Rect
    from .._tree import replace_in_parent
    from ._layers import viewport_extent

    nested_viewports = [e for e in root.iter() if e.tag == "svg" and e is not root]
    for serial, nested in enumerate(reversed(nested_viewports), start=1):
        if nested.parent is None:
            continue
        extent = viewport_extent(nested)
        width = _length(nested, "width", extent[0], "100%")
        height = _length(nested, "height", extent[1], "100%")
        children = list(nested.children)
        for child in children:
            if not isinstance(child, str):
                nested.remove(child)
        content = Group(*[child for child in children if not isinstance(child, str)])
        content.attributes.update((k, v) for k, v in nested.attributes.items()
                                  if k not in USE_GEOMETRY and k not in ("viewBox", "preserveAspectRatio", "overflow",
                                                                        "version", "baseProfile"))
        m = _fit(nested, width, height)
        if m is not None:
            content.attributes["transform"] = f"matrix({m.a} {m.b} {m.c} {m.d} {m.e} {m.f})"
        holder = Group(content)
        if nested.get("id") is not None:
            holder.attributes["id"] = nested.get("id")
        holder.attributes["transform"] = (f"translate({_length(nested, 'x', extent[0], '0')} "
                                          f"{_length(nested, 'y', extent[1], '0')})")
        parts: list[Element] = [holder]
        if str(nested.get("overflow", "hidden")) not in VISIBLE_OVERFLOW and width and height:
            clip = ClipPath(Rect(0, 0, width, height), id=f"{NESTED_VIEWPORT_ID}{serial}")
            holder.attributes["clip-path"] = f"url(#{clip.id})"
            parts.insert(0, clip)
        parent = nested.parent
        index = parent.children.index(nested)
        replace_in_parent(nested, parts[-1])
        if len(parts) > 1:
            parent.insert(index, parts[0])
