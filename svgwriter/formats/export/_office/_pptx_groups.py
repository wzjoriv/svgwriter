"""
PowerPoint group shapes out: the drawing's groups and layers as named groups of the shapes drawn from them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ._constants import A_NS, GROUP_KEY, P_NS
from ._xfrm import alt_texts, name_of

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.core import Element

__all__ = ["SlideGroups", "mark_groups"]

_SHAPE_TAGS = frozenset(f"{{{P_NS}}}{tag}" for tag in ("sp", "pic", "cxnSp", "graphicFrame", "grpSp"))


def mark_groups(document: Document) -> None:
    """Tag every ``<g>`` of *document* (a copy) so the shapes drawn from its flattened copies know their groups.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._pptx_groups import mark_groups
    >>> doc = svg.Document(10, 10)
    >>> group = doc.add(svg.Group(svg.Rect(0, 0, 1, 1)))
    >>> mark_groups(doc)
    >>> group.get("data-svgwriter-group")
    '1'
    """
    for number, element in enumerate((e for e in document.root.iter() if e.tag == "g"), start=1):
        element.attributes[GROUP_KEY] = str(number)


@dataclass
class SlideGroups:
    """The groups around each shape of a slide, gathered while drawing and written as group shapes at the end.

    Every ``<g>`` that two or more shapes were drawn from, and every :class:`~svgwriter.Layer`, becomes a
    PowerPoint group, except a group around every shape of the slide that has no label or title: it would
    only make each click select the whole slide. Each group is named like the element (:func:`~._xfrm.name_of`), with its title and alt text. A
    hidden layer's group is hidden, as PowerPoint's selection pane shows it. Shapes keep their paint
    order: a group whose shapes are not next to each other becomes one group per run of them.

    Examples
    --------
    >>> import io, pptx
    >>> import svgwriter as svg
    >>> doc = svg.Document(60, 40)
    >>> house = doc.add(svg.Group(id="house"))
    >>> _ = house.rect(0, 10, 20, 20, fill="tan")
    >>> _ = house.polygon([(0, 10), (10, 0), (20, 10)], fill="brown")
    >>> _ = doc.circle(50, 10, 5, fill="gold")
    >>> shapes = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0].shapes
    >>> [(shape.name, len(getattr(shape, "shapes", ()))) for shape in shapes]
    [('house', 2), ('Rectangle 3', 0)]
    """

    chains: dict[int, tuple[Element, ...]] = field(default_factory=dict)
    shapes: list[Any] = field(default_factory=list)

    def note(self, shape: Any, source: Element | None) -> None:
        """Remember the groups around *source*, the element *shape* was drawn from."""
        if shape is None:
            return
        chain = []
        node = source
        while node is not None:
            if node.attributes.get(GROUP_KEY) is not None:
                chain.append(node)
            node = node.parent
        self.chains[id(shape._element)] = tuple(reversed(chain))
        self.shapes.append(shape._element)

    def write(self, slide: Any) -> None:
        """Gather the shapes of *slide* into their group shapes, keeping their order."""
        counts: dict[str, int] = {}
        for chain in self.chains.values():
            for node in chain:
                key = str(node.attributes[GROUP_KEY])
                counts[key] = counts.get(key, 0) + 1
        everything = len(self.chains)
        named = {str(node.attributes[GROUP_KEY]) for chain in self.chains.values() for node in chain
                 if node.label or any(getattr(child, "tag", None) == "title" for child in node.children)}
        kept = {key for key, count in counts.items() if count > 1 and (count < everything or key in named)}
        tree = slide.shapes._spTree  # noqa: SLF001 - python-pptx builds no group around existing shapes
        next_id = max((int(node.get("id", 0)) for node in tree.iter(f"{{{P_NS}}}cNvPr")), default=0) + 1
        open_groups: list[tuple[str, Any]] = []
        made: list[Any] = []
        for child in [node for node in tree if node.tag in _SHAPE_TAGS]:
            chain = [node for node in self.chains.get(id(child), ())
                     if str(node.attributes[GROUP_KEY]) in kept or _layer(node)]
            keys = [str(node.attributes[GROUP_KEY]) for node in chain]
            shared = 0
            while shared < min(len(keys), len(open_groups)) and open_groups[shared][0] == keys[shared]:
                shared += 1
            del open_groups[shared:]
            for key, node in zip(keys[shared:], chain[shared:], strict=True):
                group = _group_shape(tree, node, next_id)
                next_id += 1
                (open_groups[-1][1] if open_groups else tree).append(group)
                open_groups.append((key, group))
                made.append(group)
            (open_groups[-1][1] if open_groups else tree).append(child)
        for group in reversed(made):
            _fit_extents(group)


def _layer(node: Element) -> bool:
    return node.attributes.get("inkscape:groupmode") == "layer"


def _group_shape(tree: Any, node: Element, number: int) -> Any:
    """An empty ``<p:grpSp>`` named after *node*, hidden when *node* is a hidden layer."""
    from lxml import etree  # type: ignore[attr-defined]

    title, description = alt_texts(node)
    name = name_of(node) or f"Group {number}"
    properties = {"id": str(number), "name": name}
    if title:
        properties["title"] = title
    if description:
        properties["descr"] = description
    if _layer(node) and not getattr(node, "visible", True):
        properties["hidden"] = "1"
    group = tree.makeelement(f"{{{P_NS}}}grpSp", {})
    names = etree.SubElement(group, f"{{{P_NS}}}nvGrpSpPr")
    etree.SubElement(names, f"{{{P_NS}}}cNvPr", properties)
    etree.SubElement(names, f"{{{P_NS}}}cNvGrpSpPr")
    etree.SubElement(names, f"{{{P_NS}}}nvPr")
    shape = etree.SubElement(group, f"{{{P_NS}}}grpSpPr")
    transform = etree.SubElement(shape, f"{{{A_NS}}}xfrm")
    for tag in ("off", "ext", "chOff", "chExt"):
        etree.SubElement(transform, f"{{{A_NS}}}{tag}")
    return group


def _fit_extents(group: Any) -> None:
    """Size a group to the boxes of its members, its child space equal to its own (no scaling)."""
    boxes = [_box(child) for child in group if child.tag in _SHAPE_TAGS]
    boxes = [box for box in boxes if box is not None]
    left, top = (min((box[i] for box in boxes), default=0) for i in (0, 1))
    right, bottom = (max((box[i] for box in boxes), default=0) for i in (2, 3))
    transform = group.find(f"{{{P_NS}}}grpSpPr/{{{A_NS}}}xfrm")
    for tag in ("off", "chOff"):
        node = transform.find(f"{{{A_NS}}}{tag}")
        node.set("x", str(left))
        node.set("y", str(top))
    for tag in ("ext", "chExt"):
        node = transform.find(f"{{{A_NS}}}{tag}")
        node.set("cx", str(max(right - left, 0)))
        node.set("cy", str(max(bottom - top, 0)))


def _box(shape: Any) -> tuple[int, int, int, int] | None:
    """The left, top, right and bottom of a shape's or group's own box, in EMU, or None without one."""
    transform = next((node for node in shape.iter(f"{{{A_NS}}}xfrm", f"{{{P_NS}}}xfrm")), None)
    if transform is None:
        return None
    offset, extent = transform.find(f"{{{A_NS}}}off"), transform.find(f"{{{A_NS}}}ext")
    if offset is None or extent is None:
        return None
    x, y = int(offset.get("x", 0)), int(offset.get("y", 0))
    return x, y, x + int(extent.get("cx", 0)), y + int(extent.get("cy", 0))
