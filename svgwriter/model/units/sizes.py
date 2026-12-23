"""
Named canvas sizes: paper, slides, video, social images and icons (``Document(size="a4")``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from ..._internal._pictured import Pictured
from ..._internal._presets import SIZES
from ..._internal._registry import Catalog
from ._constants import BUILTIN_SIZES, IDENTIFIER_SEPARATORS, LANDSCAPE_SUFFIX, PORTRAIT_SUFFIX
from .lengths import Length, Unit

if TYPE_CHECKING:
    from ...types import LengthLike

__all__ = ["PageSize", "resolve_size", "sizes"]


@dataclass(frozen=True, slots=True)
class PageSize(Pictured):
    """A canvas size: a width and a height counted in one unit.

    Look the built-in ones up in :data:`svgwriter.sizes` (``svg.sizes.a4``), add your own
    with :data:`svgwriter.library.registry.size`, and pass either to ``Document(size=...)``, ``Scene.size`` or a
    project's ``size``.

    Parameters
    ----------
    width, height : float
        The two sides, in `unit`.
    unit : Unit, optional
        The unit both sides are counted in. Defaults to ``Unit.NONE``, user units (pixels).

    See Also
    --------
    svgwriter.sizes : The registered sizes by name.
    svgwriter.library.registry.size : Register a size under a name.

    Examples
    --------
    >>> import svgwriter as svg
    >>> a4 = svg.sizes.a4
    >>> a4
    PageSize(width=210.0, height=297.0, unit=<Unit.MM: 'mm'>)
    >>> str(a4.landscape), a4.landscape.portrait == a4
    ('297mm x 210mm', True)
    >>> svg.Document(size=a4.landscape).root.get("viewBox").width
    297.0
    """

    width: float
    height: float
    unit: Unit = Unit.NONE

    def __svgwriter__(self) -> Any:
        """The page to scale with its size (``doc.add(size)``, notebook display)."""
        from ..._internal._previews import page_picture

        return page_picture(self)

    @staticmethod
    def _length(value: LengthLike) -> Length:
        return value if isinstance(value, Length) else Length.from_string(value) if isinstance(value, str) else Length(float(value))

    @classmethod
    def of(cls, width: LengthLike, height: LengthLike) -> PageSize:
        """A size from two lengths of one unit.

        Parameters
        ----------
        width, height : Length, float or str
            A :class:`~svgwriter.Length`, length text such as ``"50cm"``, or pixels.

        Returns
        -------
        PageSize
            The size.

        Raises
        ------
        ValueError
            If the two lengths have different units.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.PageSize.of("50cm", "70cm")
        PageSize(width=50.0, height=70.0, unit=<Unit.CM: 'cm'>)
        """
        first, second = PageSize._length(width), PageSize._length(height)
        if first.unit is not second.unit:
            raise ValueError(f"width and height need one unit, not {first} and {second}")
        return cls(first.value, second.value, first.unit)

    @property
    def lengths(self) -> tuple[Length, Length]:
        """``(width, height)`` as :class:`~svgwriter.Length` values."""
        return Length(self.width, self.unit), Length(self.height, self.unit)

    @property
    def landscape(self) -> PageSize:
        """The same size with the long side across."""
        return self if self.width >= self.height else PageSize(self.height, self.width, self.unit)

    @property
    def portrait(self) -> PageSize:
        """The same size with the long side down."""
        return self if self.height >= self.width else PageSize(self.height, self.width, self.unit)

    def __str__(self) -> str:
        width, height = self.lengths
        return f"{width} x {height}"


class SizeCatalog(Catalog[PageSize]):
    """The registered sizes: ``svg.sizes.a4``, ``svg.sizes.get("a4-landscape")``, ``svg.sizes.<your own>``.

    A catalog of :class:`PageSize` values; add sizes with :data:`svgwriter.library.registry.size`. Every
    name is also an attribute, turned into an identifier (``"slide-16:9"`` is ``sizes.slide_16_9``), and
    :meth:`get` and :meth:`find` take a ``-landscape`` or ``-portrait`` suffix.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.sizes.a4
    PageSize(width=210.0, height=297.0, unit=<Unit.MM: 'mm'>)
    >>> str(svg.sizes.get("a4-landscape"))
    '297mm x 210mm'
    >>> "slide-16:9" in svg.sizes, svg.sizes.slide_16_9.width
    (True, 1280.0)
    """

    a0: PageSize
    a1: PageSize
    a2: PageSize
    a3: PageSize
    a4: PageSize
    a5: PageSize
    a6: PageSize
    a7: PageSize
    b4: PageSize
    b5: PageSize
    letter: PageSize
    legal: PageSize
    tabloid: PageSize
    executive: PageSize
    half_letter: PageSize
    business_card: PageSize
    business_card_eu: PageSize
    postcard: PageSize
    photo_4x6: PageSize
    photo_5x7: PageSize
    photo_8x10: PageSize
    poster_18x24: PageSize
    poster_24x36: PageSize
    envelope_dl: PageSize
    envelope_c5: PageSize
    envelope_10: PageSize
    slide_16_9: PageSize
    slide_4_3: PageSize
    video_480p: PageSize
    video_720p: PageSize
    video_1080p: PageSize
    video_1440p: PageSize
    video_4k: PageSize
    instagram_post: PageSize
    instagram_portrait: PageSize
    instagram_story: PageSize
    og_image: PageSize
    youtube_thumbnail: PageSize
    youtube_banner: PageSize
    facebook_cover: PageSize
    x_post: PageSize
    x_header: PageSize
    linkedin_post: PageSize
    linkedin_banner: PageSize
    pinterest_pin: PageSize
    ad_leaderboard: PageSize
    ad_rectangle: PageSize
    ad_skyscraper: PageSize
    ad_mobile_banner: PageSize
    favicon: PageSize
    apple_touch_icon: PageSize
    android_icon: PageSize
    app_store_icon: PageSize
    icon: PageSize
    phone: PageSize
    desktop: PageSize
    tablet: PageSize
    laptop: PageSize

    def __init__(self) -> None:
        super().__init__(SIZES)
        for name, (width, height) in BUILTIN_SIZES.items():
            SIZES._add_builtin(name, PageSize.of(width, height))

    @staticmethod
    def _identifier(name: str) -> str:
        return IDENTIFIER_SEPARATORS.sub("_", name).strip("_")

    def find(self, name: str) -> PageSize | None:
        """The size named *name*, turned for a ``-landscape`` or ``-portrait`` suffix, or None."""
        base, turn = name, None
        for suffix in (LANDSCAPE_SUFFIX, PORTRAIT_SUFFIX):
            if name.endswith(suffix) and SIZES.find(name, plugins=False) is None:
                base, turn = name.removesuffix(suffix), suffix
        page = SIZES.find(base)
        if page is None or turn is None:
            return page
        return page.landscape if turn == LANDSCAPE_SUFFIX else page.portrait

    def get(self, name: str) -> PageSize:
        """The size named *name*, turned for a ``-landscape`` or ``-portrait`` suffix.

        Parameters
        ----------
        name : str
            A name from ``svg.sizes.list()`` (``"a4"``, ``"letter"``, ``"slide-16:9"``,
            ``"instagram-story"``, ...), optionally followed by ``-landscape`` (long side across) or
            ``-portrait`` (long side down).

        Returns
        -------
        PageSize
            The size; :attr:`PageSize.lengths` gives ``(width, height)`` as lengths.

        Raises
        ------
        UnknownNameError
            If the name is unknown; the message suggests the closest names.

        See Also
        --------
        svgwriter.library.registry.size : Add a size.

        Examples
        --------
        >>> import svgwriter as svg
        >>> [str(side) for side in svg.sizes.get("a4-landscape").lengths]
        ['297mm', '210mm']
        >>> svg.sizes.get("a44")
        Traceback (most recent call last):
        ...
        svgwriter.errors.UnknownNameError: unknown size 'a44'; did you mean 'a4'? (svg.registry.size adds one)
        """
        page = self.find(name)
        if page is None:
            base = name
            for suffix in (LANDSCAPE_SUFFIX, PORTRAIT_SUFFIX):
                if name.endswith(suffix) and SIZES.find(name, plugins=False) is None:
                    base = name.removesuffix(suffix)
            raise SIZES._missing(base)
        return page

    def __getattr__(self, name: str) -> PageSize:
        if name.startswith("_"):
            raise AttributeError(name)
        for registered in SIZES:
            if self._identifier(registered) == name:
                return SIZES.get(registered)
        raise AttributeError(f"no size {name!r}; svg.sizes.list() lists every size")

    def __dir__(self) -> list[str]:
        return sorted({*object.__dir__(self), *(self._identifier(registered) for registered in SIZES)})


sizes: Final[SizeCatalog] = SizeCatalog()
"""The registered sizes, by name or as attributes (``svg.sizes.a4``, ``svg.sizes.get("letter-landscape")``)."""


def resolve_size(size: str | PageSize | tuple[LengthLike, LengthLike]) -> PageSize:
    """*size* itself when it is a :class:`PageSize`, a ``(width, height)`` pair, or the registered size of that name."""
    if isinstance(size, PageSize):
        return size
    if isinstance(size, str):
        return sizes.get(size)
    if isinstance(size, (tuple, list)) and len(size) == 2:  # noqa: PLR2004
        return PageSize.of(*size)
    raise TypeError(f"size must be a size name, a PageSize or a (width, height) pair, not {size!r}")

