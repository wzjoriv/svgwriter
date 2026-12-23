"""
3D models in exports: the elements a file holds as models the reader can turn, and the page's viewer.

An element is written as a 3D model when its class has ``__svgwriter_model3d__(view3d)`` and that returns
the model's data (see :func:`svgwriter.library.scene3d.view.View3D.__svgwriter_model3d__`) rather than None.
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, get_args

from ..._internal._tree import ancestors
from ...types import View3DExport
from ._constants import MODEL_ATTRIBUTE, MODEL_HOOK, MODEL_SCRIPT, MODEL_SLOT

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ...document import Document
    from ...model.elements.core import Element

__all__ = ["check_view3d", "marked_models", "model_views"]


def check_view3d(view3d: str) -> None:
    """Raise when *view3d* is not a way to write 3D views.

    Raises
    ------
    ValueError
        If it is not ``"picture"`` or ``"model"``.

    Examples
    --------
    >>> check_view3d("model")
    >>> check_view3d("movie")
    Traceback (most recent call last):
    ...
    ValueError: view3d is 'picture' or 'model', not 'movie'
    """
    if view3d not in get_args(View3DExport):
        raise ValueError(f"view3d is 'picture' or 'model', not {view3d!r}")


def model_views(document: Document, view3d: View3DExport) -> list[tuple[Element, dict[str, Any]]]:
    """The elements *document* writes as 3D models, in document order, each with its model's data; a model
    inside another one is left to the outer one.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> doc = svg.Document(200, 100)
    >>> _ = doc.add(svg.Model3D(scene3d.box(), width=100, height=100))
    >>> _ = doc.add(scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera(), width=100, height=100))
    >>> len(model_views(doc, "picture")), len(model_views(doc, "model"))
    (1, 2)
    """
    check_view3d(view3d)
    found: list[tuple[Element, dict[str, Any]]] = []
    for element in document.root.iter():
        hook = getattr(type(element), MODEL_HOOK, None)
        if hook is None or any(getattr(type(holder), MODEL_HOOK, None) is not None for holder in ancestors(element)):
            continue
        data = hook(element, view3d)
        if data is not None:
            found.append((element, data))
    return found


@contextmanager
def marked_models(document: Document, view3d: View3DExport) -> Iterator[str]:
    """Mark the models of *document* for the page's viewer while its markup is written; yield the viewer script
    ("" when there is no model to turn).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> doc = svg.Document(100, 100)
    >>> model = doc.add(svg.Model3D(scene3d.box(), width=100, height=100))
    >>> with marked_models(doc, "picture") as script:
    ...     MODEL_ATTRIBUTE in doc.to_string(), script.startswith("<script>")
    (True, True)
    >>> MODEL_ATTRIBUTE in doc.to_string()
    False
    """
    models = model_views(document, view3d)
    for number, (element, _) in enumerate(models):
        element.attributes[MODEL_ATTRIBUTE] = str(number)
    try:
        data = json.dumps([model["viewer"] for _, model in models], separators=(",", ":")).replace("</", "<\\/")
        yield MODEL_SCRIPT.replace(MODEL_SLOT, data) if models else ""
    finally:
        for element, _ in models:
            element.attributes.pop(MODEL_ATTRIBUTE, None)
