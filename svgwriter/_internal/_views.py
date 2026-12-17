"""
SVG 1.1 view fragments: what a viewer shows for ``file.svg#name`` or ``file.svg#svgView(viewBox(...))``.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from ._constants import SVG_VIEW_PART_RE, SVG_VIEW_RE

if TYPE_CHECKING:
    from ..document import Document
    from ..types import PathLike

__all__ = ["apply_view", "split_fragment"]


def split_fragment(path: PathLike) -> tuple[PathLike, str | None]:
    """*path* without a ``#fragment`` and the fragment, when the file is only found without it."""
    text = os.fspath(path)
    if "#" not in text or Path(text).exists():
        return path, None
    file, _, fragment = text.rpartition("#")
    return (file, fragment) if Path(file).exists() else (path, None)


def apply_view(document: Document, fragment: str) -> None:
    """Show *document* as the view *fragment* names, in place: a ``<view>`` id or an ``svgView(...)`` spec.

    The view's ``viewBox`` and ``preserveAspectRatio`` replace the root's; an ``svgView`` ``transform`` is
    applied to the content. An id of another element shows the whole document, as SVG 1.1 asks.
    """
    from ..model.elements.structure import Group

    root = document.root
    match = SVG_VIEW_RE.fullmatch(fragment.strip())
    if match is None:
        view = root.get_element_by_id(fragment)
        if view is None or view.tag != "view":
            return
        for name in ("viewBox", "preserveAspectRatio"):
            value = view.get(name)
            if value is not None:
                root.set(name, value)
        return
    for name, value in SVG_VIEW_PART_RE.findall(match.group(1)):
        if name == "viewBox":
            root.set("viewBox", value.replace(",", " "))
        elif name == "preserveAspectRatio":
            root.set("preserveAspectRatio", value)
        elif name == "transform":
            content = Group(transform=value)
            for child in list(root):
                root.remove(child)
                content.append(child)
            root.append(content)
