"""
DrawingML placement and naming: a shape's flips and rotation and a group's child space in, names, titles and alt text both ways.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from ...._internal._constants import HALF_TURN
from ._constants import A_NS, ANGLE_UNIT, EMU_PER_UNIT

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.core import Element
    from ....model.transform.matrix import Matrix

__all__ = ["alt_texts", "child_text", "describe_package", "group_matrix", "name_of", "name_shape", "read_names", "read_package",
           "shape_matrix", "text_angle"]

_AUTO_NAME = re.compile(r"^.+ (\d+)$")


def shape_matrix(element: Any, left: float, top: float, width: float, height: float) -> Matrix | None:
    """The placement of a shape's own drawing inside its box: its flips, then its rotation, about the box center.

    Parameters
    ----------
    element : lxml element
        The shape (``<p:sp>``, ``<p:pic>``, ``<p:cxnSp>``, ...).
    left, top, width, height : float
        The shape's box, in user units.

    Returns
    -------
    Matrix or None
        None when the shape is neither flipped nor rotated.

    Examples
    --------
    >>> from lxml import etree
    >>> from svgwriter.formats.export._office._xfrm import shape_matrix
    >>> sp = etree.fromstring('<p:sp xmlns:p="urn:p" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    ...     '<p:spPr><a:xfrm flipH="1"/></p:spPr></p:sp>')
    >>> shape_matrix(sp, 0, 0, 10, 4).map(0, 0)
    Point(x=10.0, y=0.0)
    """
    from ....model.transform.matrix import Matrix

    transform = _xfrm(element)
    if transform is None:
        return None
    flip_x, flip_y = _flag(transform, "flipH"), _flag(transform, "flipV")
    turn = int(transform.get("rot", 0)) / ANGLE_UNIT
    if not (flip_x or flip_y or turn):
        return None
    center = (left + width / 2, top + height / 2)
    flipped = (Matrix.translate(*center) @ Matrix.scale(-1.0 if flip_x else 1.0, -1.0 if flip_y else 1.0)
               @ Matrix.translate(-center[0], -center[1]))
    return Matrix.rotate(turn, about=center) @ flipped


def text_angle(element: Any) -> float:
    """The angle, in degrees, PowerPoint turns a shape's text by: its rotation, plus a half turn when flipped upside down.

    Text is never mirrored; a vertical flip turns it over instead.

    Examples
    --------
    >>> from lxml import etree
    >>> from svgwriter.formats.export._office._xfrm import text_angle
    >>> sp = etree.fromstring('<p:sp xmlns:p="urn:p" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    ...     '<p:spPr><a:xfrm rot="600000" flipV="1"/></p:spPr></p:sp>')
    >>> text_angle(sp)
    190.0
    """
    transform = _xfrm(element)
    if transform is None:
        return 0.0
    return int(transform.get("rot", 0)) / ANGLE_UNIT + (HALF_TURN if _flag(transform, "flipV") else 0.0)


def group_matrix(element: Any) -> Matrix | None:
    """The transform of a group shape: its child space (``chOff``, ``chExt``) onto its box, flipped and rotated.

    Parameters
    ----------
    element : lxml element
        The ``<p:grpSp>``.

    Returns
    -------
    Matrix or None
        None when the children are drawn where their coordinates say.

    Examples
    --------
    >>> from lxml import etree
    >>> from svgwriter.formats.export._office._xfrm import group_matrix
    >>> sp = etree.fromstring('<p:grpSp xmlns:p="urn:p" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    ...     '<p:grpSpPr><a:xfrm><a:off x="95250" y="0"/><a:ext cx="190500" cy="95250"/>'
    ...     '<a:chOff x="0" y="0"/><a:chExt cx="95250" cy="95250"/></a:xfrm></p:grpSpPr></p:grpSp>')
    >>> group_matrix(sp).map(10, 10)
    Point(x=30.0, y=10.0)
    """
    from ....model.transform.matrix import Matrix

    transform = _xfrm(element)
    if transform is None:
        return None
    parts = {}
    for name, first, second in (("off", "x", "y"), ("ext", "cx", "cy"), ("chOff", "x", "y"), ("chExt", "cx", "cy")):
        found = transform.find(f"{{{A_NS}}}{name}")
        if found is None:
            return None
        parts[name] = (int(found.get(first, 0)) / EMU_PER_UNIT, int(found.get(second, 0)) / EMU_PER_UNIT)
    (x, y), (width, height) = parts["off"], parts["ext"]
    (child_x, child_y), (child_width, child_height) = parts["chOff"], parts["chExt"]
    scale_x = width / child_width if child_width else 1.0
    scale_y = height / child_height if child_height else 1.0
    fitted = Matrix.translate(x, y) @ Matrix.scale(scale_x, scale_y) @ Matrix.translate(-child_x, -child_y)
    placed = shape_matrix(element, x, y, width, height)
    matrix = fitted if placed is None else placed @ fitted
    return None if matrix.is_identity else matrix


def read_names(target: Element, element: Any) -> None:
    """Copy a shape's own name, title and alt text onto *target*, and hide it when the shape is hidden.

    The name becomes the element's :attr:`~svgwriter.Element.label` unless it is the numbered name
    PowerPoint gives every new shape (``Rectangle 3``); the title becomes a ``<title>`` and the alt
    text, when it says more than the title, a ``<desc>``.

    Parameters
    ----------
    target : Element
        The element read from the shape.
    element : lxml element
        The shape.

    Examples
    --------
    >>> from lxml import etree
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._xfrm import read_names
    >>> sp = etree.fromstring('<p:sp xmlns:p="urn:p"><p:nvSpPr><p:cNvPr id="4" name="Logo" descr="Company logo"/>'
    ...                       '</p:nvSpPr></p:sp>')
    >>> rect = svg.Rect(0, 0, 5, 5)
    >>> read_names(rect, sp)
    >>> rect.label, [child.tag for child in rect.children]
    ('Logo', ['desc'])
    """
    from ....model.elements.structure import Desc, Title

    properties = _properties(element)
    if properties is None:
        return
    name = str(properties.get("name", "")).strip()
    if name and not _automatic(name, properties.get("id")):
        target.label = name
    title = str(properties.get("title", "")).strip()
    description = str(properties.get("descr", "")).strip()
    if title:
        target.insert(0, Title(title))
    if description and description != title:
        target.insert(1 if title else 0, Desc(description))
    if _flag(properties, "hidden"):
        target.set("display", "none")


def name_of(source: Element | None) -> str | None:
    """The name a shape drawn from *source* takes: its label, else its id; None for neither.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._xfrm import name_of
    >>> name_of(svg.Rect(0, 0, 1, 1, id="wall")), name_of(None)
    ('wall', None)
    """
    if source is None:
        return None
    label = source.label
    if label:
        return str(label)
    identifier = source.attributes.get("id")
    return str(identifier) if identifier else None


def alt_texts(source: Element | None) -> tuple[str, str]:
    """The title and alt text a shape drawn from *source* carries: its ``<title>``, and its ``<desc>``, else
    its title, else its ``aria-label``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._xfrm import alt_texts
    >>> rect = svg.Rect(0, 0, 1, 1)
    >>> _ = rect.add(svg.Title("Logo"))
    >>> alt_texts(rect), alt_texts(svg.Rect(0, 0, 1, 1, aria_label="Map"))
    (('Logo', 'Logo'), ('', 'Map'))
    """
    if source is None:
        return "", ""
    title, description = child_text(source, "title"), child_text(source, "desc")
    return title, description or title or str(source.attributes.get("aria-label") or "")


def name_shape(element: Any, source: Element | None) -> None:
    """Give a shape written for *source* its name (:func:`name_of`), title and alt text (:func:`alt_texts`).

    Shapes without a name of their own keep the numbered name they were made with.

    Parameters
    ----------
    element : lxml element
        The shape.
    source : Element or None
        The element it was drawn from.

    Examples
    --------
    >>> from lxml import etree
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._xfrm import name_shape
    >>> sp = etree.fromstring('<p:sp xmlns:p="urn:p"><p:nvSpPr><p:cNvPr id="2" name="Freeform 1" descr="x.png"/>'
    ...                       '</p:nvSpPr></p:sp>')
    >>> name_shape(sp, svg.Rect(0, 0, 1, 1, id="wall"))
    >>> dict(sp[0][0].attrib)
    {'id': '2', 'name': 'wall'}
    """
    properties = _properties(element)
    if properties is None:
        return
    name = name_of(source)
    if name:
        properties.set("name", name)
    title, description = alt_texts(source)
    for key, value in (("title", title), ("descr", description)):
        if value:
            properties.set(key, value)
        elif key in properties.attrib:
            del properties.attrib[key]


def describe_package(properties: Any, document: Document) -> None:
    """Set an Office file's title and description (python-pptx, python-docx or openpyxl core properties) from
    the ``<title>`` and ``<desc>`` of *document*'s root, clearing what the library's template says.

    Examples
    --------
    >>> import io, pptx
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.accessible_title("Reef survey")
    >>> properties = pptx.Presentation(io.BytesIO(doc.export("pptx"))).core_properties
    >>> properties.title, properties.comments, properties.last_modified_by
    ('Reef survey', '', '')
    """
    properties.title = child_text(document.root, "title")
    description = child_text(document.root, "desc")
    if hasattr(properties, "comments"):
        properties.comments = description
        properties.author = ""
        properties.last_modified_by = ""
    else:
        properties.description = description or None
        properties.creator = None


def read_package(document: Document, properties: Any) -> None:
    """Give *document* the title and description of an Office file's core properties, as its root ``<title>`` and ``<desc>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.accessible_title("Reef survey")
    >>> svg.formats.reader("pptx").read(doc.export("pptx")).root.children[0].text_content
    'Reef survey'
    """
    title = str(getattr(properties, "title", "") or "").strip()
    description = str(getattr(properties, "comments", None) or getattr(properties, "description", "") or "").strip()
    if description:
        document.accessible_description(description)
    if title:
        document.accessible_title(title)


def child_text(source: Element, tag: str) -> str:
    """The text of the first *tag* child of *source*, white space collapsed; empty without one.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._xfrm import child_text
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.accessible_title("  Reef   survey ")
    >>> child_text(doc.root, "title")
    'Reef survey'
    """
    child = next((node for node in source.children if not isinstance(node, str) and node.tag == tag), None)
    return " ".join(child.text_content.split()) if child is not None else ""


def _automatic(name: str, identifier: object) -> bool:
    """Whether *name* is a numbered default name such as ``Rectangle 3`` for the shape with that id or the one before."""
    found = _AUTO_NAME.match(name)
    if found is None:
        return False
    try:
        number = int(str(identifier))
    except ValueError:
        return False
    return int(found.group(1)) in (number, number - 1)


def _properties(element: Any) -> Any:
    """The ``cNvPr`` of a shape (the ``docPr`` of a Word drawing), or None."""
    for child in element:
        if str(child.tag).endswith("}docPr"):
            return child
        if str(child.tag).startswith("{") and str(child.tag).endswith("Pr") and len(child):
            found = child[0]
            if str(found.tag).endswith("}cNvPr"):
                return found
    return None


def _xfrm(element: Any) -> Any:
    """The ``<a:xfrm>`` of a shape's or group's own properties, or None."""
    for child in element:
        tag = str(child.tag)
        if tag.endswith("}spPr") or tag.endswith("}grpSpPr"):
            return child.find(f"{{{A_NS}}}xfrm")
    return None


def _flag(node: Any, name: str) -> bool:
    return str(node.get(name, "0")).lower() in ("1", "true")
