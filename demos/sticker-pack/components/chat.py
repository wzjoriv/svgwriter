"""The chat: a short conversation in a phone, its emoji drawn by the pack's font and its stickers sent as
they are, with no bubble."""

import math
from collections.abc import Iterable, Mapping

import svgwriter as svg

from .sticker import Sticker

SCREEN = (360, 760)
"""Width and height of the phone's screen."""
STATUS = 52
"""Room the phone's status bar takes at the top of the screen."""
SIDE = 14
"""Margin at the sides of the thread."""
STICKER = 104
"""How large a sticker shows in the thread: it covers the area of a square this wide, so tall and wide
stickers look alike, and neither side grows past :data:`STICKER_MOST`."""
STICKER_MOST = 136
"""The longest side a sticker may have in the thread."""
EMOJI = 34
"""Font size of a message of emoji alone, shown large and with no bubble, as chat apps show them."""


def chat(messages: Iterable[Mapping[str, str]], stickers: Mapping[str, Sticker], *,
         contact: str) -> svg.mockups.Phone:
    """A phone showing a thread with *contact*: an app bar, *messages* (rows with ``side``, ``kind`` (``text``,
    ``emoji`` or ``sticker``), ``content`` and ``time``) and a message field at the bottom. The emoji in the words are drawn
    by the font named in the theme after the text fonts, the pack's own."""
    width, height = SCREEN
    thread = svg.VStack(*(_message(row, stickers, width - 2 * SIDE) for row in messages), gap=8,
                        padding=(14, SIDE), width=width)
    screen = svg.VStack(_app_bar(contact, width), thread, svg.Spacer(), _composer(width), width=width,
                        height=height, fill="screen")
    return svg.mockups.Phone(screen, SCREEN, status="9:41")


def _message(row: Mapping[str, str], stickers: Mapping[str, Sticker], width: float) -> svg.ui.ChatBubble:
    time = row["time"] or None
    if row["kind"] == "sticker":
        drawing = stickers[row["content"]].drawing(named=False)
        box = drawing.bbox
        drawing.scale(min(STICKER / math.sqrt(box.width * box.height), STICKER_MOST / max(box.width, box.height)))
        return svg.ui.ChatBubble(drawing, side=row["side"], variant="ghost", time=time, width=width)
    if row["kind"] == "emoji":
        return svg.ui.ChatBubble(row["content"], side=row["side"], variant="ghost", time=time, width=width,
                                 font_size=EMOJI)
    return svg.ui.ChatBubble(row["content"], side=row["side"], time=time, width=width)


def _app_bar(contact: str, width: float) -> svg.HStack:
    name = svg.VStack(svg.text(contact, font_size=16, font_weight="bold").as_role("chat.name"),
                      svg.text("online", font_size=12).as_role("chat.muted"), gap=2)
    return svg.HStack(svg.icon("arrows.chevron_left", 22).as_role("chat.back"),
                      svg.ui.Avatar(contact, size=36, status="online"), name, svg.Spacer(),
                      svg.icon("communication.phone", 20).as_role("chat.icon"),
                      svg.icon("media.video", 20).as_role("chat.icon"), gap=12, align="center", width=width,
                      padding=(STATUS + 6, 16, 10, 16), fill="app_bar")


def _composer(width: float) -> svg.HStack:
    field = svg.Overlay(svg.text("Message", font_size=14).as_role("chat.muted"), width=width - 112, height=38,
                        corner_radius=19, fill="screen", align="left", padding=(0, 14))
    send = svg.Overlay(svg.icon("communication.send", 18).as_role("chat.send"), width=38, height=38,
                       corner_radius=19, fill="ui.primary")
    return svg.HStack(svg.icon("ui.plus", 22).as_role("chat.icon"), field, send, gap=10, align="center",
                      width=width, padding=(10, 14, 30, 14), fill="app_bar")
