"""
PDF layers: ``svg.Layer`` groups written as optional content groups (OCGs) and read back.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ...._internal._constants import NOT_RENDERED
from ._constants import OC_PREFIX, PDF_HEADER_RE, PDF_LAYER_VERSION
from ._pdf_objects import Name, Ref, _objects, _resolve
from ._pdf_rewrite import object_spans, rebuilt, serialize, stream_object

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.core import Element

__all__ = ["Segment", "layer_segments", "merged_layers", "shown_alone"]


@dataclass(frozen=True)
class Segment:
    """A run of top-level elements drawn as one part of a page.

    Attributes
    ----------
    elements : tuple of Element
        The top-level elements of the run.
    name : str or None
        The layer name when the run is one ``svg.Layer``; None for elements outside layers.
    visible : bool
        Whether the layer is shown when the file opens.
    """

    elements: tuple[Any, ...]
    name: str | None = None
    visible: bool = True


def layer_segments(page: Document) -> list[Segment]:
    """The page split into layers and the runs of other elements between them, in paint order.

    Parameters
    ----------
    page : Document
        The page to split.

    Returns
    -------
    list of Segment
        One segment per top-level layer and per run of other drawn elements; empty when the page has
        no top-level layer.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._pdf_layers import layer_segments
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 2, 2)
    >>> _ = doc.layer("Ink").rect(0, 0, 5, 5)
    >>> [(s.name, len(s.elements)) for s in layer_segments(doc)]
    [(None, 1), ('Ink', 1)]
    """
    from ....model.elements.structure import Layer

    drawn = [e for e in page.root if getattr(e, "tag", None) not in NOT_RENDERED and hasattr(e, "attributes")]
    if not any(isinstance(e, Layer) for e in drawn):
        return []
    segments: list[Segment] = []
    run: list[Any] = []
    for element in drawn:
        if isinstance(element, Layer):
            if run:
                segments.append(Segment(tuple(run)))
                run = []
            segments.append(Segment((element,), element.label or element.id or f"{OC_PREFIX}{len(segments) + 1}",
                                    element.visible))
        else:
            run.append(element)
    if run:
        segments.append(Segment(tuple(run)))
    return segments


@contextmanager
def shown_alone(page: Document, segment: Segment) -> Iterator[None]:
    """Hide every other top-level drawn element of *page*, and show *segment* even when its layer is hidden."""
    saved: dict[int, tuple[Element, dict[str, Any]]] = {}
    keep = {id(e) for e in segment.elements}
    for element in page.root:
        if getattr(element, "tag", None) in NOT_RENDERED or not hasattr(element, "attributes"):
            continue
        saved[id(element)] = (element, dict(element.attributes))
        if id(element) in keep:
            if hasattr(element, "visible"):
                element.visible = True
        else:
            element.attributes["display"] = "none"
    try:
        yield
    finally:
        for element, attributes in saved.values():
            element.attributes.clear()
            element.attributes.update(attributes)


def merged_layers(data: bytes, plans: Sequence[list[Segment]]) -> bytes:
    """Join the pages drawn for each segment back into one page per document, each layer an optional content group.

    Parameters
    ----------
    data : bytes
        A PDF file as skia wrote it: for each plan, one page per segment (one page for an empty plan).
    plans : sequence of list of Segment
        The segments of each final page, in order.

    Returns
    -------
    bytes
        The PDF with one page per plan; a layer's content is marked ``/OC ... BDC ... EMC`` with an
        ``/OCG`` named after the layer, hidden layers listed as ``/OFF``.

    See Also
    --------
    layer_segments : How a page is split.
    """
    if not any(plans):
        return data
    objects = _objects(data)
    spans = object_spans(data)
    catalog_number = next(n for n, v in objects.items() if isinstance(v, dict) and v.get("Type") == "Catalog")
    catalog = objects[catalog_number]
    root = catalog["Pages"]
    leaves = _leaves(objects, root)
    size = max(spans) + 1
    extra: list[bytes] = []
    replaced: dict[int, bytes] = {}
    kept: list[Ref] = []
    groups: list[tuple[Ref, bool]] = []

    def add(body: bytes) -> Ref:
        extra.append(body)
        return Ref(size + len(extra) - 1)

    index = 0
    for plan in plans:
        raw = leaves[index:index + max(1, len(plan))]
        index += max(1, len(plan))
        first = raw[0]
        kept.append(first)
        page = dict(objects[first.number])
        page["Parent"] = root
        if not plan:
            replaced[first.number] = serialize(page)
            continue
        contents: list[Any] = []
        resources: dict[str, Any] = {}
        properties: dict[str, Any] = {}
        annotations: list[Any] = []
        for segment, leaf in zip(plan, raw, strict=True):
            sheet = objects[leaf.number]
            _merge_resources(objects, resources, _resolve(objects, sheet.get("Resources")) or {})
            annotations += _resolve(objects, sheet.get("Annots")) or []
            body = _resolve(objects, sheet.get("Contents"))
            parts = body if isinstance(body, list) else [sheet.get("Contents")]
            if segment.name is None:
                opening, closing = b"q\n", b"\nQ\n"
            else:
                group = add(serialize({"Type": Name("OCG"), "Name": _text(segment.name)}))
                groups.append((group, segment.visible))
                tag = f"{OC_PREFIX}{len(groups)}"
                properties[tag] = group
                opening, closing = b"/OC /%s BDC\nq\n" % tag.encode("ascii"), b"\nQ\nEMC\n"
            contents += [add(stream_object({}, opening, compress=False)), *parts,
                         add(stream_object({}, closing, compress=False))]
            if leaf is not first:
                spans.pop(leaf.number, None)
        if properties:
            resources["Properties"] = {**resources.get("Properties", {}), **properties}
        page.update(Contents=contents, Resources=resources)
        if annotations:
            page["Annots"] = annotations
        replaced[first.number] = serialize(page)
    pages = dict(_resolve(objects, root))
    pages.update(Kids=kept, Count=len(kept))
    replaced[root.number] = serialize(pages)
    for number in {r.number for r in leaves} - {r.number for r in kept}:
        spans.pop(number, None)
    if groups:
        every = [group for group, _ in groups]
        default: dict[str, Any] = {"Order": every, "ON": [g for g, shown in groups if shown]}
        hidden = [group for group, shown in groups if not shown]
        if hidden:
            default["OFF"] = hidden
        replaced[catalog_number] = serialize({**catalog, "OCProperties": {"OCGs": every, "D": default}})
    out = rebuilt(data, spans, replaced, extra)
    return PDF_HEADER_RE.sub(PDF_LAYER_VERSION, out, count=1)


def _leaves(objects: dict[int, Any], node: Any) -> list[Ref]:
    """References to the pages under the page-tree node *node*, in order."""
    value = _resolve(objects, node)
    if not isinstance(value, dict):
        return []
    if value.get("Type") == "Page":
        return [node] if isinstance(node, Ref) else []
    found: list[Ref] = []
    for kid in _resolve(objects, value.get("Kids")) or []:
        found += _leaves(objects, kid)
    return found


def _merge_resources(objects: dict[int, Any], into: dict[str, Any], resources: dict[str, Any]) -> None:
    """Add the entries of each resource category of *resources* to *into*; skia names them by object, so none clash."""
    for category, table in resources.items():
        table = _resolve(objects, table)
        if isinstance(table, dict):
            into[category] = {**into.get(category, {}), **table}
        elif category not in into:
            into[category] = table


def _text(value: str) -> bytes:
    """A PDF text string: Latin-1 when it fits, else UTF-16 with a byte-order mark."""
    try:
        return value.encode("latin-1")
    except UnicodeEncodeError:
        return b"\xfe\xff" + value.encode("utf-16-be")
