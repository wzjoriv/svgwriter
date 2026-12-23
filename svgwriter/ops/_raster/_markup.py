"""
Paint layers of a render copy as SVG text, cut from one serialization of the whole tree.
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from ...formats.io.writer import Writer
from ...model.attributes.rules import frozen_rules
from ...model.transform import Matrix, as_transform
from .._constants import LAYER_TEXT, MATRIX_ATTRIBUTES
from ._layers import concealed

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["LayerText", "exact_matrix", "layer_markup", "layer_pass", "lifted"]


def exact_matrix(value: Any) -> str:
    """A transform as ``matrix(a b c d e f)`` with every digit of its numbers, for skia's SVG renderer.

    Written ``rotate(a cx cy)``, a transform is composed by the renderer itself in single precision, which
    rounds differently from the exact matrix that the shape painter and text drawing use and differs between
    platforms; the exact numbers give every renderer the same matrix.

    Parameters
    ----------
    value : Matrix or Transform or str
        The transform.

    Returns
    -------
    str
        The ``matrix(...)`` text.

    Examples
    --------
    >>> from svgwriter import Matrix
    >>> from svgwriter.ops._raster._markup import exact_matrix
    >>> exact_matrix(Matrix.translate(0.5, 2))
    'matrix(1.0 0.0 0.0 1.0 0.5 2.0)'
    """
    matrix = value if isinstance(value, Matrix) else as_transform(value).to_matrix()
    return "matrix({})".format(" ".join(repr(float(number)) for number in
                                        (matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f)))


class _SpanWriter(Writer):
    """A plain, compact writer that records where each element's text starts, ends and closes its open tag.

    Transforms are written as :func:`exact_matrix` values, so skia's SVG renderer draws with the same matrix
    as every other renderer; files people read keep their readable ``rotate(...)``.
    """

    def __init__(self) -> None:
        super().__init__(xml_declaration=False, pretty=False, plain=True)
        self.chunks: list[str] = []
        self.spans: dict[int, tuple[int, int, int]] = {}
        self.calls: dict[int, tuple[int, dict[str, str], bool, dict[str, str]]] = {}
        self.names: dict[str, str] = {}

    def _element(self, element: Element, depth: int, extra: dict[str, str], inline: bool,
                 names: dict[str, str]) -> Iterator[str]:
        self.calls[id(element)] = (depth, extra, inline, names)
        start = len(self.chunks)
        yield from super()._element(element, depth, extra, inline, names)
        self.spans[id(element)] = (start, len(self.chunks), start + 1)

    def _value(self, name: str, value: Any) -> str:
        return exact_matrix(value) if name in MATRIX_ATTRIBUTES else super()._value(name, value)

    def _transform(self, element: Element, value: Any) -> str:
        return exact_matrix(value)

    def write(self, element: Element, like: Element | None = None) -> str:
        """*element* as it is now, written where *like* was (a child of the top element by default)."""
        depth, extra, inline, names = self.calls[id(like)] if like is not None else (1, {}, False, self.names)
        return "".join(super()._element(element, depth, extra, inline, names))

    def open_tag(self, element: Element) -> str:
        """The open tag of *element* as it is now, without the ``>`` or ``/>`` that ends it."""
        return next(iter(super()._element(element, *self.calls[id(element)])))


class LayerText:
    """The render copy under *root* serialized once, each element's span kept to cut paint layers out of it.

    Parameters
    ----------
    root : Element
        The render copy; it must not change shape while the text is in use. Attribute edits made
        inside :func:`lifted` are written afresh.

    See Also
    --------
    layer_markup : One paint layer as a document.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._raster._markup import LayerText
    >>> doc = svg.Document(10, 10)
    >>> rect, circle = doc.rect(0, 0, 5, 5), doc.circle(5, 5, 2)
    >>> "circle" in LayerText(doc.root).markup([circle])
    False
    """

    def __init__(self, root: Element) -> None:
        self._writer = _SpanWriter()
        with frozen_rules():
            self._writer.chunks.extend(self._writer.iter_chunks(root))
        self._writer.names = self._writer.calls[id(root)][3]
        offsets = [0]
        for chunk in self._writer.chunks:
            offsets.append(offsets[-1] + len(chunk))
        self._text = "".join(self._writer.chunks)
        self._spans = {key: (offsets[start], offsets[end], offsets[tag])
                       for key, (start, end, tag) in self._writer.spans.items()}
        self._close = offsets[self._writer.spans[id(root)][1] - 1]
        self.lifted: list[Element] = []

    def markup(self, others: list[Element], extra: Element | None = None) -> str:
        """The text with *others* not painted (and *extra* appended at the top level).

        Elements without an ``id`` are cut out; one with an ``id`` may be referenced and is written hidden.

        Parameters
        ----------
        others : list of Element
            Elements of the tree to leave unpainted.
        extra : Element, optional
            A detached element painted last. Defaults to None.

        Returns
        -------
        str
            The SVG text of *root*.
        """
        writer, spans = self._writer, self._spans
        edits: list[tuple[int, int, str]] = []
        for leaf in others:
            start, end, _ = spans[id(leaf)]
            if leaf.get("id") is None:
                edits.append((start, end, ""))
            else:
                with concealed([leaf]):
                    edits.append((start, end, writer.write(leaf, leaf)))
        for node in self.lifted:
            start, _, tag = spans[id(node)]
            edits.append((start, tag, writer.open_tag(node)))
        if extra is not None:
            edits.append((self._close, self._close, writer.write(extra)))
        edits.sort(key=lambda edit: (edit[0], -edit[1]))
        pieces: list[str] = []
        cursor = 0
        for start, end, text in edits:
            if start < cursor:
                continue
            pieces += [self._text[cursor:start], text]
            cursor = end
        pieces.append(self._text[cursor:])
        return "".join(pieces)


def layer_markup(root: Element, wrap: Callable[[str], str], others: list[Element], extra: Element | None = None) -> str:
    """*root* as a complete SVG document with *others* not painted.

    Inside :func:`~svgwriter.ops._render.paint_tree` the text is cut from the pass's one
    serialization of the tree, so each layer costs about its own size; elsewhere the tree is
    written afresh.

    Parameters
    ----------
    root : Element
        The render copy being painted.
    wrap : callable
        Turns the serialized *root* into a complete SVG document.
    others : list of Element
        The elements outside the layer.
    extra : Element, optional
        A detached element painted last, at the top level. Defaults to None.

    Returns
    -------
    str
        The document.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._raster._markup import layer_markup
    >>> doc = svg.Document(10, 10)
    >>> rect, circle = doc.rect(0, 0, 5, 5), doc.circle(5, 5, 2)
    >>> "circle" in layer_markup(doc.root, str, [circle])
    False
    """
    text = root.__dict__.get(LAYER_TEXT)
    return wrap((text if text is not None else LayerText(root)).markup(others, extra))


@contextmanager
def layer_pass(root: Element) -> Generator[None, None, None]:
    """Keep one :class:`LayerText` of *root* for the layers painted while the block runs.

    Parameters
    ----------
    root : Element
        The render copy.

    Yields
    ------
    None
        Control while the text is kept.
    """
    root.__dict__[LAYER_TEXT] = LayerText(root)
    try:
        yield
    finally:
        root.__dict__.pop(LAYER_TEXT, None)


@contextmanager
def lifted(root: Element, nodes: list[Element]) -> Generator[None, None, None]:
    """Mark *nodes*, whose own attributes the block edits, to be written afresh by the layers it paints.

    Parameters
    ----------
    root : Element
        The render copy.
    nodes : list of Element
        Elements whose attributes change (not their children).

    Yields
    ------
    None
        Control while the nodes are marked.
    """
    text = root.__dict__.get(LAYER_TEXT)
    if text is None:
        yield
        return
    count = len(text.lifted)
    text.lifted.extend(nodes)
    try:
        yield
    finally:
        del text.lifted[count:]
