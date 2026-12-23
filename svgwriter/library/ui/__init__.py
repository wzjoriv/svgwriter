"""Interface components: badges, buttons, controls, meters, tables, steps and the other pieces of a screen.

For app mockups, dashboards, slides, docs figures and infographics: ``svg.ui.Button("Save")``,
``svg.ui.Badge("New", tone="success")``, ``svg.ui.ProgressBar(0.6)``, ``svg.ui.Table(rows, header=[...])``,
``svg.ui.Card(svg.ui.Stat("$48k", title="Revenue", change=0.12))``... Each is real SVG text and shapes with its
top left corner at the origin, ready to move, place or put in a layout.

- labels: :class:`Badge`, :class:`Button`, :class:`Kbd`, :class:`Avatar`;
- controls: :class:`Toggle`, :class:`Checkbox`, :class:`Radio`, :class:`Slider`;
- meters: :class:`ProgressBar`, :class:`ProgressRing`, :class:`Rating`;
- data: :class:`Table`, :class:`KeyValueList`, :class:`Stat`, :class:`Timeline`;
- navigation: :class:`Tabs`, :class:`Breadcrumbs`, :class:`Steps`;
- messages and containers: :class:`Alert`, :class:`ChatBubble`, :class:`Divider`, :class:`Card`.

Every color is a theme role (``ui.text``, ``ui.track``, ``ui.success.soft``, ...), so a theme restyles them and
``color_scheme="dark"`` draws one in the dark side. A `tone` picks the palette color (``"neutral"``,
``"primary"``, ``"info"``, ``"success"``, ``"warning"``, ``"error"``) and ``font_size=`` the size, every measure
following it. Each is a component (``ui.button``, ...) in the ``"ui"`` category: setting a parameter
(``bar.value = 0.8``) draws it again, ``component.parts`` names its pieces, ``bar.animate.value(1, 2)`` animates
it, and a saved file reopens it.

Examples
--------
>>> import svgwriter as svg
>>> doc = svg.Document(320, 120)
>>> row = doc.add(svg.HStack(svg.ui.Button("Save", icon="ui.download"), svg.ui.Button("Cancel", variant="ghost"),
...                          gap=8, align="center")).translate(16, 16)
>>> bar = doc.add(svg.ui.ProgressBar(0.4, width=200, text="{:.0%}")).below(row, gap=16)
>>> "ui.button" in svg.ui.list()
True
"""

from __future__ import annotations

import builtins

from ..._internal._component import COMPONENTS as _COMPONENTS
from ..._internal._namespace import public_dir as _public_dir
from ._card import Card
from ._controls import Checkbox, Radio, Slider, Toggle
from ._data import KeyValueList, Stat, Table, Timeline
from ._labels import Avatar, Badge, Button, Kbd
from ._messages import Alert, ChatBubble, Divider
from ._meters import ProgressBar, ProgressRing, Rating
from ._navigation import Breadcrumbs, Steps, Tabs

__all__ = ["Alert", "Avatar", "Badge", "Breadcrumbs", "Button", "Card", "ChatBubble", "Checkbox", "Divider", "Kbd", "KeyValueList",
           "ProgressBar", "ProgressRing", "Radio", "Rating", "Slider", "Stat", "Steps", "Table", "Tabs", "Timeline",
           "Toggle", "list"]

_COMPONENTS.seal()


def list(tag: str | None = None) -> builtins.list[str]:  # noqa: A001
    """The names of the interface components, built-in and registered (category ``"ui"``), alphabetically.

    Parameters
    ----------
    tag : str, optional
        Only those with this tag: ``"label"``, ``"control"``, ``"meter"``, ``"data"``, ``"navigation"``,
        ``"message"`` or ``"container"``. Defaults to None, all of them.

    Returns
    -------
    list of str
        The component names (``"ui.badge"``); ``svg.components.get(name)`` gives the class.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.ui.list("meter")
    ['ui.progress_bar', 'ui.progress_ring', 'ui.rating']
    """
    from ..components import list as listed

    return listed("ui", tag=tag)


__dir__ = _public_dir(globals())
