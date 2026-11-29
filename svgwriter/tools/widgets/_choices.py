"""
Controls that pick: on/off switches, one option, several options, colours and text.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ...errors import ProjectError
from ...model.color import Color, parse_color
from ._constants import DEFAULT_COLOR, SEGMENTED_WRAP
from ._control import Control

if TYPE_CHECKING:
    from ...model.theme import Theme

__all__ = ["Checkbox", "ColorPicker", "Dropdown", "MultiSelect", "Segmented", "Swatches", "Text", "ThemeChoice",
           "Toggle", "hex_color"]


def hex_color(value: Any) -> str:
    """*value* (a colour name, CSS syntax or :class:`~svgwriter.Color`) as ``#rrggbb`` or ``#rrggbbaa``."""
    if isinstance(value, Color):
        return value.hex
    try:
        return parse_color(value).hex
    except (ValueError, TypeError) as error:
        raise ValueError(f"not a colour: {value!r}") from error


@dataclass(frozen=True)
class Toggle(Control):
    """On or off, shown as a switch button.

    Parameters
    ----------
    value : bool, optional
        The starting state. Defaults to None: the function's default for the parameter, else False.
    label : str, optional
        Shown on the button.

    See Also
    --------
    Checkbox : The same as a box to tick.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.widgets.Toggle(True).initial
    True
    """

    value: bool | None = None

    def check(self, value: Any) -> bool:
        if not isinstance(value, bool):
            raise TypeError(f"expected True or False, got {value!r}")
        return value

    def _default(self) -> bool:
        return False

    def text(self, value: Any) -> str:
        return "on" if value else "off"


@dataclass(frozen=True)
class Checkbox(Toggle):
    """On or off, shown as a box to tick.

    Parameters
    ----------
    value : bool, optional
        The starting state. Defaults to None: the function's default for the parameter, else False.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.widgets.Checkbox().check(True)
    True
    """


def _pairs(options: Sequence[Any] | Mapping[str, Any]) -> tuple[tuple[str, Any], ...]:
    pairs = tuple(options.items()) if isinstance(options, Mapping) else tuple((str(o), o) for o in options)
    if not pairs:
        raise ValueError("options must not be empty")
    return pairs


@dataclass(frozen=True)
class Dropdown(Control):
    """One of several options, from a menu that shows only the chosen label until opened.

    Suits long lists (layouts, fonts, data sets) where a row of buttons would wrap. The function receives
    the option's value; a ``{label: value}`` mapping shows the labels and passes the values.

    Parameters
    ----------
    options : sequence or mapping
        The choices, or ``{label: value}``.
    value : object, optional
        The starting choice. Defaults to None: the function's default for the parameter, else the first option.
    label : str, optional
        Shown beside the menu.

    Raises
    ------
    ValueError
        If there are no options, an option is given twice or `value` is not one of them.

    See Also
    --------
    Segmented : The same as a row of buttons, every option visible at once.
    Swatches : The same for colours, as colour chips.

    Examples
    --------
    >>> import svgwriter as svg
    >>> weight = svg.widgets.Dropdown({"light": 300, "bold": 700})
    >>> weight.initial, weight.labels
    (300, ('light', 'bold'))
    """

    options: Sequence[Any] | Mapping[str, Any]
    value: Any = None

    choices: tuple[tuple[str, Any], ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "choices", _pairs(self.options))
        for position, option in enumerate(self.values):
            if self.index(option) != position:
                raise ValueError(f"option {option!r} is given twice; each option must be different")
        if self.value is not None:
            self.check(self.value)

    @property
    def labels(self) -> tuple[str, ...]:
        """The options' labels, in order."""
        return tuple(label for label, _ in self.choices)

    @property
    def values(self) -> tuple[Any, ...]:
        """The options' values, in order."""
        return tuple(value for _, value in self.choices)

    def index(self, value: Any) -> int:
        """The position of *value* among the options.

        Parameters
        ----------
        value : object
            One of the options' values.

        Returns
        -------
        int
            Its index.

        Raises
        ------
        ValueError
            If it is not an option.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.widgets.Segmented(["S", "M", "L"]).index("L")
        2
        """
        for position, option in enumerate(self.values):
            if option is value or option == value and isinstance(option, bool) == isinstance(value, bool):
                return position
        raise ValueError(f"{value!r} is not one of {list(self.values)!r}")

    def check(self, value: Any) -> Any:
        return self.values[self.index(value)]

    def from_form(self, raw: Any) -> Any:
        if isinstance(raw, bool) or not isinstance(raw, int) or not 0 <= raw < len(self.choices):
            raise ValueError(f"no option {raw!r}")
        return self.values[raw]

    def _default(self) -> Any:
        return self.values[0]

    def text(self, value: Any) -> str:
        return self.labels[self.index(value)]


@dataclass(frozen=True)
class Segmented(Dropdown):
    """One of a few options, as a row of buttons showing every label at once.

    Suits two to six short labels (``light / dark``, ``S M L``) where seeing every choice matters; past six
    the backends fall back to a menu (see :attr:`compact`). The function receives the option's value.

    Parameters
    ----------
    options : sequence or mapping
        The choices, or ``{label: value}``.
    value : object, optional
        The starting choice. Defaults to None: the function's default for the parameter, else the first option.

    See Also
    --------
    Dropdown : The same as a menu, for long lists.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.widgets.Segmented(["♠", "♥"]).from_form(1)
    '♥'

    Notes
    -----
    Backends show up to six options as buttons and more than that as a dropdown, see ``compact``.
    """

    @property
    def compact(self) -> bool:
        """Whether the options are few enough to show as a row of buttons."""
        return len(self.labels) <= SEGMENTED_WRAP


@dataclass(frozen=True)
class Swatches(Dropdown):
    """One of several colours, as a row of colour chips: the colours themselves, no text.

    Suits a fixed palette (brand accents). The function receives the option exactly as given (a ``"#rrggbb"``
    string stays a string, a :class:`~svgwriter.Color` stays a ``Color``); a ``{label: colour}`` mapping names
    each chip in its tooltip. Values match swatches by colour, so ``"#f00"`` picks a ``"red"`` swatch. For any
    colour at all use :class:`ColorPicker`.

    Parameters
    ----------
    options : sequence or mapping of colour
        The colours, or ``{label: colour}``, as given to the drawing function.
    value : colour, optional
        The starting colour. Defaults to None: the function's default for the parameter, else the first.

    Raises
    ------
    ValueError
        If an option is not a colour, or two options are the same colour in any spelling.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.widgets.Swatches(["tomato", "#0ea5e9"]).chips
    ('#ff6347', '#0ea5e9')
    """

    def __post_init__(self) -> None:
        seen: dict[str, Any] = {}
        for _, color in _pairs(self.options):
            chip = hex_color(color)
            if chip in seen:
                raise ValueError(f"{color!r} is the same colour as {seen[chip]!r}; each swatch must differ")
            seen[chip] = color
        super().__post_init__()

    @property
    def chips(self) -> tuple[str, ...]:
        """The colours as ``#rrggbb``, for drawing the chips."""
        return tuple(hex_color(color) for color in self.values)

    def index(self, value: Any) -> int:
        """The position of the swatch of colour *value*, in any spelling (``"red"``, ``"#f00"``, a ``Color``).

        Parameters
        ----------
        value : str or Color
            A colour.

        Returns
        -------
        int
            Its index.

        Raises
        ------
        ValueError
            If no swatch has that colour.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.widgets.Swatches({"red": "#ff0000", "blue": "#0000ff"}).index("blue")
        1
        """
        try:
            return self.chips.index(hex_color(value))
        except ValueError:
            raise ValueError(f"{value!r} is not one of {list(self.chips)!r}") from None


@dataclass(frozen=True)
class MultiSelect(Dropdown):
    """Any number of options; the value is a tuple in option order.

    Parameters
    ----------
    options : sequence or mapping
        The choices, or ``{label: value}``.
    value : sequence, optional
        The starting choices. Defaults to none.

    Examples
    --------
    >>> import svgwriter as svg
    >>> layers = svg.widgets.MultiSelect(["grid", "guides", "labels"], value=["labels", "grid"])
    >>> layers.initial, layers.from_form([1])
    (('grid', 'labels'), ('guides',))
    """

    value: Sequence[Any] = ()

    def check(self, value: Any) -> tuple[Any, ...]:
        if isinstance(value, (str, bytes)) or not isinstance(value, (Sequence, set, frozenset)):
            raise TypeError(f"expected a sequence of options, got {value!r}")
        chosen = {self.index(item) for item in value}
        return tuple(self.values[position] for position in sorted(chosen))

    def from_form(self, raw: Any) -> tuple[Any, ...]:
        if not isinstance(raw, list):
            raise ValueError(f"expected a list of option indices, got {raw!r}")
        return self.check([Dropdown.from_form(self, item) for item in raw])

    def _default(self) -> tuple[Any, ...]:
        return ()

    def text(self, value: Any) -> str:
        return ", ".join(self.labels[self.index(item)] for item in value) or "none"


@dataclass(frozen=True)
class ColorPicker(Control):
    """Any colour, from a colour picker; the drawing function receives a :class:`~svgwriter.Color`.

    Values in forms, readouts and :meth:`Interactive.code <svgwriter.tools.widgets.Interactive.code>` are
    ``#rrggbb`` text (``#rrggbbaa`` when translucent); only the argument is a ``Color``, so methods such as
    ``shade`` and ``readable`` work on it directly.

    Parameters
    ----------
    value : str or Color, optional
        The starting colour. Defaults to None: the function's default for the parameter, else black.

    Examples
    --------
    >>> import svgwriter as svg
    >>> glow = svg.widgets.ColorPicker("tomato")
    >>> glow.initial, glow.argument(glow.initial).hex
    ('#ff6347', '#ff6347')
    """

    value: Any = None

    def __post_init__(self) -> None:
        if self.value is not None:
            object.__setattr__(self, "value", hex_color(self.value))

    def check(self, value: Any) -> str:
        return hex_color(value)

    def argument(self, value: Any) -> Color:
        return parse_color(hex_color(value))

    def _default(self) -> str:
        return DEFAULT_COLOR


@dataclass(frozen=True)
class Text(Control):
    """A line of text.

    Parameters
    ----------
    value : str, optional
        The starting text. Defaults to None: the function's default for the parameter, else ``""``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.widgets.Text("Hello").initial
    'Hello'
    """

    value: str | None = None

    def check(self, value: Any) -> str:
        if not isinstance(value, str):
            raise TypeError(f"expected text, got {type(value).__name__}")
        return value

    def _default(self) -> str:
        return ""


@dataclass(frozen=True)
class ThemeChoice(Segmented):
    """One of the project's themes (its manifest's ``[themes]`` table), as a row of buttons.

    The drawing function receives the chosen :class:`~svgwriter.Theme`, loaded by
    :attr:`Project.themes <svgwriter.Project.themes>`, so it only has to set ``doc.theme = theme``. Forms and
    readouts show the theme names.

    Parameters
    ----------
    options : sequence of str, optional
        The names to offer, in order. Defaults to every name in ``[themes]``.
    value : str, optional
        The starting name. Defaults to None: the project theme's name (``project.theme``) when offered, else the
        first option.

    Raises
    ------
    ProjectError
        If no project is active or found (see :meth:`Project.current <svgwriter.Project.current>`), or a name
        is not in ``[themes]``.

    Examples
    --------
    >>> import svgwriter as svg, tempfile, pathlib
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     project = svg.Project.new(f"{folder}/card")
    ...     _ = (project.root / "svgwriter.toml").write_text(
    ...         '[project]\\ntheme = "theme.toml"\\n[themes]\\nlight = "theme.toml"\\ndark = "dark"\\n')
    ...     _ = (project.root / "theme.toml").write_text('extends = "light"\\n')
    ...     with svg.Project.load(project.root):
    ...         choice = svg.widgets.ThemeChoice()
    ...         print(choice.labels, choice.initial, choice.argument("dark").name)
    ('light', 'dark') light dark
    """

    options: Sequence[Any] | Mapping[str, Any] = ()
    value: str | None = None

    def __post_init__(self) -> None:
        from ..project import Project

        if self.options and self.value is not None:   # a copy (``titled``): already resolved against the project
            super().__post_init__()
            try:
                object.__setattr__(self, "_project", Project.current())
            except ProjectError:
                pass
            return
        project = Project.current()
        object.__setattr__(self, "_project", project)
        names = tuple(project.config.themes) or ("project",)
        chosen = tuple(self.options) or names
        unknown = [name for name in chosen if name not in names]
        if unknown:
            raise ProjectError(f"{project.config.source}: no theme {unknown[0]!r} in [themes]; "
                               f"expected one of {', '.join(names)}")
        object.__setattr__(self, "options", chosen)
        if self.value is None:
            object.__setattr__(self, "value", project.theme_name if project.theme_name in chosen else chosen[0])
        super().__post_init__()

    def argument(self, value: str) -> Theme:
        from ..project import Project

        project = getattr(self, "_project", None) or Project.current()   # the project this control was made in
        return project.themes[self.check(value)]
