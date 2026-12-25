"""
``Card``: a raised panel stacking a title, a subtitle and any content, for tiles, dashboards and slides.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ...model.elements import Element, Text
from ...model.layout import TextBlock, VStack
from ...model.theme.theme import Theme
from ._constants import CARD, SIZES
from ._style import ui_role

if TYPE_CHECKING:
    from ...types import Child, LayoutLength, PaddingLike, PaintLike

__all__ = ["Card"]


def _heading(words: str, kind: str, role: str, bold: bool) -> Text:
    size = float(Theme.current().fonts.sizes[SIZES[kind]])
    heading = Text(words, font_size=size)
    if bold:
        heading.set("font-weight", "bold")
    return heading.as_role(ui_role(role))


@component("ui.card", category="ui", tags=("container",),
           preview=lambda: Card("Three new messages", title="Inbox", subtitle="Today"))
class Card(VStack):
    """A card: a raised, rounded panel stacking a bold title, a muted subtitle and its content.

    A card is a :class:`~svgwriter.VStack` on the theme's ``card`` role (the surface color, a thin border, rounded
    corners and a soft shadow), so it sizes to its content plus `padding` and takes every stack option: `width`,
    `align`, `gap`, `fill`, `shadow`... Strings become text blocks, which wrap when the card has a `width`.

    Parameters
    ----------
    *children : str or Element
        The content, top to bottom, under the title and subtitle.
    title : str, optional
        A bold title at the top, in the theme's subtitle size. Defaults to None.
    subtitle : str, optional
        A muted line under the title. Defaults to None.
    gap : length, optional
        Space between the pieces. Defaults to 10.
    padding : length or sequence of lengths, optional
        Space between the panel's edge and its content. Defaults to 16.
    fill : str, Color or paint, optional
        The panel: a theme role (``"card"``, ``"raised"``, ``"surface"``) or a paint. Defaults to ``"card"``.
    **kwargs
        `width`, `height`, `align`, `justify`, `stroke`, `corner_radius`, `shadow` and the other
        :class:`~svgwriter.VStack` and ``<g>`` arguments.

    See Also
    --------
    svgwriter.VStack : The stack a card is.
    Stat : A figure to put on a card.

    Notes
    -----
    The card is a component (``ui.card``): a saved file reopens it with its title, subtitle and content. The
    title takes the ``ui.text`` role and the subtitle ``ui.muted``; the panel is the card's ``box`` part.

    Examples
    --------
    >>> import svgwriter as svg
    >>> card = svg.ui.Card(svg.ui.Stat("1,284", title="Signups", change=0.08), title="This week")
    >>> [type(piece).__name__ for piece in card.slots]
    ['Text', 'Stat']
    >>> card.title, card.parts.box.classes
    ('This week', ['role-card'])
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "title": ("title", None), "subtitle": ("subtitle", None), "gap": ("gap", CARD["gap"]),
        "padding": ("padding", CARD["padding"]), "fill": ("_box_fill", "card")}

    def __init__(self, *children: str | Child, title: str | None = None, subtitle: str | None = None,
                 gap: LayoutLength = CARD["gap"], padding: PaddingLike = CARD["padding"], fill: PaintLike = "card",
                 **kwargs: Any) -> None:
        self._title, self._subtitle = title, subtitle
        heads: list[Element] = []
        if title:
            heads.append(_heading(title, "title", "text", True))
        if subtitle:
            heads.append(_heading(subtitle, "text", "muted", False))
        self._heads = heads
        content = [TextBlock(item) if isinstance(item, str) else item for item in children]
        super().__init__(*heads, *content, gap=gap, padding=padding, fill=fill, **kwargs)

    @property
    def title(self) -> str | None:
        """The title at the top, or None; set when the card is made.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.ui.Card("Body", title="Heading")
        >>> card.title
        'Heading'
        """
        return self._title

    @property
    def subtitle(self) -> str | None:
        """The muted line under the title, or None; set when the card is made.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.ui.Card(subtitle="Updated today")
        >>> card.subtitle
        'Updated today'
        """
        return self._subtitle

    def to_params(self) -> dict[str, Any] | None:
        """The card's arguments as its constructor takes them, the content without the title and subtitle.

        Returns
        -------
        dict or None
            Argument names and values, defaults left out.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.ui.Card("Body", title="Heading")
        >>> params = card.to_params()
        >>> params["title"], len(params["children"])
        ('Heading', 1)
        """
        params = super().to_params()
        if params is not None and "children" in params:
            heads = {id(head) for head in self.__dict__.get("_heads", ())}
            params["children"] = [child for child in params["children"] if id(child) not in heads]
        return params
