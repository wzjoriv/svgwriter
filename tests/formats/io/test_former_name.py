"""Files written under the library's former name open as if written today."""

from __future__ import annotations

import warnings

import vecscript as vs
from vecscript._internal._constants import COMPONENT_NS_BASE, FORMER_NAME, FORMER_NAMES


def _as_former(text: str) -> str:
    """*text* as the library wrote it under its former name."""
    for old, new in FORMER_NAMES:
        text = text.replace(new, old)
    return text.replace('xmlns:vecscript="', f'xmlns:{FORMER_NAME}="').replace("vecscript:", f"{FORMER_NAME}:")


def _saved() -> str:
    doc = vs.Document(120, 80, theme="sketch")
    doc.add(vs.VStack(vs.rect(0, 0, 20, 10), vs.text("hi"), padding=4, fill="surface"))
    return doc.to_string()


def test_a_former_file_reopens_its_components() -> None:
    text = _saved()
    former = _as_former(text)
    assert COMPONENT_NS_BASE not in former and f"{FORMER_NAME}-theme" in former
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        back = vs.Document.from_string(former)
    assert isinstance(back[0], vs.VStack)
    assert back.theme.name == "sketch"
    assert back.to_string() == text


def test_former_bytes_open_too() -> None:
    back = vs.Document.from_string(_as_former(_saved()).encode())
    assert isinstance(back[0], vs.VStack)
