"""
``Fonts``: the font families, sizes and weights of a theme.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Union

from ..._internal._drawable import Drawable
from ...errors import ThemeError
from ._constants import FONT_FAMILY, FONT_SIZES, FONT_WEIGHTS, MONOSPACE_FAMILY, SCALE_KEYS, TYPE_SCALE

if TYPE_CHECKING:
    from ...ops.typeface import Typeface

__all__ = ["Family", "Fonts"]

Family = Union[str, "Typeface"]
"""A CSS ``font-family`` list or a :class:`~svgwriter.Typeface`."""


def family_data(value: Family) -> str | list[str]:
    """A family as theme files write it: the name, or the font files of a typeface loaded from files."""
    from ...ops.typeface import Typeface

    if not isinstance(value, Typeface):
        return value
    sources = [face.source for face in value.faces]
    if value.installed or None in sources:
        return value.name
    return [str(source) for source in sources]


@dataclass(frozen=True)
class Fonts(Drawable):
    """Font families, named sizes (user units) and named weights.

    Parameters
    ----------
    family : str or Typeface, optional
        CSS ``font-family`` of ordinary text, or a :class:`~svgwriter.Typeface`
        (registered for rendering, embeddable with ``Document.embed_fonts``).
        Defaults to a sans-serif stack.
    monospace : str or Typeface, optional
        CSS ``font-family`` of code, or a typeface. Defaults to a monospace stack.
    sizes : mapping of str to float, optional
        Named font sizes such as ``"text"`` and ``"title"``. Defaults to text 14, title 24,
        subtitle 18 and caption 11.
    weights : mapping of str to int, optional
        Named weights such as ``"regular"`` and ``"bold"``. Defaults to 400 and 700.
    scale : mapping of str to float, optional
        The type scale: ``base`` (body text size) and ``ratio`` (the factor between heading
        levels). Defaults to base 14 and ratio 1.25. The ``body``, ``heading.1`` to ``heading.6``
        and ``footnote`` roles take their sizes from it.

    See Also
    --------
    Theme : Uses these values in its text roles.

    Examples
    --------
    >>> from svgwriter.model.theme import Fonts
    >>> fonts = Fonts().replace(sizes={"title": 30})
    >>> fonts.sizes["title"], fonts.sizes["text"]
    (30, 14.0)
    >>> fonts.lookup("weights.bold")
    700
    >>> Fonts().replace(scale={"ratio": 1.5}).scale["ratio"]
    1.5

    Notes
    -----
    Heading sizes follow the scale: ``heading.5`` is ``base``, each level up multiplies by
    ``ratio`` and ``heading.6`` is one step below ``base``.
    """

    family: Family = FONT_FAMILY
    monospace: Family = MONOSPACE_FAMILY
    sizes: Mapping[str, float] = field(default_factory=lambda: dict(FONT_SIZES))
    weights: Mapping[str, int] = field(default_factory=lambda: dict(FONT_WEIGHTS))
    scale: Mapping[str, float] = field(default_factory=lambda: dict(TYPE_SCALE))

    def __svgwriter__(self) -> Any:
        """Each named size and weight set in the family (``doc.add(fonts)``, notebook display)."""
        from ..._internal._previews import fonts_picture

        return fonts_picture(self)

    def __post_init__(self) -> None:
        object.__setattr__(self, "sizes", MappingProxyType(dict(self.sizes)))
        object.__setattr__(self, "weights", MappingProxyType(dict(self.weights)))
        scale = {**TYPE_SCALE, **self.scale}
        unknown = sorted(set(scale) - SCALE_KEYS)
        if unknown:
            raise ThemeError(f"unknown type scale keys {unknown}; expected {sorted(SCALE_KEYS)}")
        for key, value in scale.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise ThemeError(f"fonts.scale.{key}: expected a positive number, got {value!r}")
        object.__setattr__(self, "scale", MappingProxyType(scale))

    def replace(self, *, family: Family | None = None, monospace: Family | None = None,
                sizes: Mapping[str, float] | None = None, weights: Mapping[str, int] | None = None,
                scale: Mapping[str, float] | None = None) -> Fonts:
        """A copy with some values replaced; ``sizes``, ``weights`` and ``scale`` merge by name.

        Parameters
        ----------
        family, monospace : str or Typeface, optional
            New families. Defaults to None, which keeps the current ones.
        sizes, weights, scale : mapping, optional
            Entries to replace or add. Defaults to None.

        Returns
        -------
        Fonts
            The merged fonts.

        Examples
        --------
        >>> from svgwriter.model.theme import Fonts
        >>> Fonts().replace(family="Georgia, serif").family
        'Georgia, serif'
        """
        return Fonts(family if family is not None else self.family,
                     monospace if monospace is not None else self.monospace,
                     {**self.sizes, **(sizes or {})}, {**self.weights, **(weights or {})},
                     {**self.scale, **(scale or {})})

    def lookup(self, path: str) -> str | float | int:
        """The value at a dotted path: ``family``, ``monospace``, ``sizes.<name>``, ``weights.<name>`` or ``scale.<name>``.

        Parameters
        ----------
        path : str
            The path below ``fonts``.

        Returns
        -------
        str or float or int
            The value.

        Raises
        ------
        ThemeError
            If the path names nothing.

        Examples
        --------
        >>> from svgwriter.model.theme import Fonts
        >>> Fonts().lookup("sizes.caption")
        11.0
        """
        head, _, key = path.partition(".")
        if head in ("family", "monospace") and not key:
            return str(getattr(self, head))
        table = {"sizes": self.sizes, "weights": self.weights, "scale": self.scale}.get(head)
        if table is None or key not in table:
            raise ThemeError(f"unknown font value fonts.{path}")
        return table[key]

    def to_dict(self) -> dict[str, object]:
        """The fonts as plain data, as written to theme files.

        Returns
        -------
        dict
            ``family``, ``monospace``, ``sizes``, ``weights`` and ``scale``; a typeface loaded
            from files is written as the list of its files.

        Examples
        --------
        >>> from svgwriter.model.theme import Fonts
        >>> sorted(Fonts().to_dict())
        ['family', 'monospace', 'scale', 'sizes', 'weights']
        """
        return {"family": family_data(self.family), "monospace": family_data(self.monospace),
                "sizes": dict(self.sizes), "weights": dict(self.weights),
                "scale": dict(self.scale)}
