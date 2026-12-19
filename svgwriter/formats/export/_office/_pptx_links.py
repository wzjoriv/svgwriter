"""
PowerPoint links out: shapes and text runs inside an ``<a>`` open its URL or jump to the slide holding its target.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._losses import lost
from ._constants import A_NS, R_NS

if TYPE_CHECKING:
    from ....model.elements.core import Element

__all__ = ["SlideLinks", "link_of"]


def link_of(source: Element | None) -> str | None:
    """The ``href`` of the nearest ``<a>`` around *source* (or *source* itself), or None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._pptx_links import link_of
    >>> link = svg.A(svg.rect(0, 0, 5, 5), href="https://example.com")
    >>> link_of(link[0])
    'https://example.com'
    """
    node = source
    while node is not None:
        if node.tag == "a":
            return str(node.get("href") or node.get("xlink:href") or "") or None
        node = node.parent
    return None


class SlideLinks:
    """Gives shapes and text runs their links; jumps to a slide are written once every slide exists.

    Parameters
    ----------
    slide_of : dict of str to int
        The index of the slide holding each element id.
    """

    def __init__(self, slide_of: dict[str, int]) -> None:
        self.slide_of = slide_of
        self.pending: list[tuple[Any, Any, str]] = []

    def shape(self, shape: Any, target: str | None, slide: Any) -> None:
        """Make a click on *shape* follow *target* (a URL or ``#id``)."""
        if not target or shape is None:
            return
        if target.startswith("#"):
            self.pending.append((shape, slide, target[1:]))
        else:
            shape.click_action.hyperlink.address = target

    def run(self, run: Any, target: str | None, slide: Any) -> None:
        """Make the text run *run* (a python-pptx run) follow *target*."""
        if not target:
            return
        if target.startswith("#"):
            self.pending.append((run, slide, target[1:]))
        else:
            run.hyperlink.address = target

    def finish(self, slides: Any) -> None:
        """Write the jumps to slides, and report the links to elements that sit on no slide."""
        missing = 0
        for holder, slide, name in self.pending:
            index = self.slide_of.get(name)
            if index is None:
                missing += 1
            elif hasattr(holder, "click_action"):
                holder.click_action.target_slide = slides[index]
            else:
                _jump(holder, slide, slides[index])
        lost("link dropped (its target is on no slide)", "links dropped (their targets are on no slide)", missing)


def _jump(run: Any, slide: Any, target: Any) -> None:
    """Point the text run *run* at the slide *target*."""
    from pptx.opc.constants import RELATIONSHIP_TYPE

    properties = run._r.get_or_add_rPr()  # noqa: SLF001 - python-pptx has no slide jump for text
    link = properties.makeelement(f"{{{A_NS}}}hlinkClick",
                                  {f"{{{R_NS}}}id": slide.part.relate_to(target.part, RELATIONSHIP_TYPE.SLIDE),
                                   "action": "ppaction://hlinksldjump"})
    properties.append(link)
