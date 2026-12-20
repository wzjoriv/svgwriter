"""Choice attributes take Python spellings and write the exact SVG keyword."""

from __future__ import annotations

import re

import pytest

import svgwriter as svg
from svgwriter._internal._enums import Keyword
from svgwriter.model.attributes.choices import FILTER_PRIMITIVE, choices

CASES = [(choice, tag, token) for entries in choices().values() for choice in entries
         for tag in sorted(choice.tags or {"rect"}) for token in choice.tokens]


def _snake(token: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", "_", token).lower().replace("-", "_")


def _concrete(tag: str) -> str:
    return "feOffset" if tag == FILTER_PRIMITIVE else tag


@pytest.mark.parametrize(("choice", "tag", "token"), CASES,
                         ids=[f"{t}-{c.key}-{k}" for c, t, k in CASES])
def test_every_spelling_writes_the_svg_keyword(choice, tag, token):
    element = svg.io.parse(f"<{_concrete(tag)}/>")
    spellings = {token, _snake(token), _snake(token).replace("_", "-"), token.upper()}
    if choice.source is not None:
        member = next(m for m in choice.source if m.value == token)
        spellings |= {member, member.name, member.name.lower()}
    for spelling in spellings:
        element.set(choice.key, spelling)
        assert element.get(choice.key) == token, spelling
        assert f'{choice.key}="{token}"' in element.to_string()


@pytest.mark.parametrize("key", sorted({c.key for entries in choices().values() for c in entries if not c.open}))
def test_unknown_keyword_lists_the_choices(key):
    choice = next(c for c in choices()[key] if not c.open)
    element = svg.io.parse(f"<{_concrete(sorted(choice.tags or {'rect'})[0])}/>")
    with pytest.raises(ValueError, match=re.escape(repr(choice.tokens[0]))):
        element.set(key, "no_such_keyword")


def test_every_attribute_enum_is_covered():
    covered = {c.source for entries in choices().values() for c in entries}

    def subclasses(cls):
        for sub in cls.__subclasses__():
            yield sub
            yield from subclasses(sub)

    not_attributes = {"Unit", "PaintKeyword", "Align", "MeetOrSlice"}
    enums = {cls for cls in subclasses(Keyword) if cls.__module__.startswith("svgwriter")}
    assert {cls.__name__ for cls in enums - covered} == not_attributes


def test_constructor_keywords():
    assert 'type="fractalNoise"' in str(svg.elements.FeTurbulence(type="fractal_noise"))
    assert 'in="SourceAlpha"' in str(svg.elements.FeOffset(in_="source_alpha"))
    assert 'mode="color-dodge"' in str(svg.elements.FeBlend(mode="color_dodge"))
    assert 'type="hueRotate"' in str(svg.elements.FeColorMatrix(type="hue_rotate", values=90))
    assert 'xChannelSelector="R"' in str(svg.elements.FeDisplacementMap(x_channel_selector="r"))
    assert 'fill-rule="evenodd"' in str(svg.rect(0, 0, 1, 1, fill_rule="even_odd"))
    assert 'gradientUnits="userSpaceOnUse"' in str(svg.LinearGradient(gradient_units="user_space_on_use"))


def test_open_inputs_keep_result_names_and_css_wide_keywords_pass():
    assert svg.elements.FeOffset(in_="shadow").get("in") == "shadow"
    assert svg.rect(0, 0, 1, 1, fill_rule="inherit").get("fill-rule") == "inherit"
    with pytest.raises(ValueError, match="not a valid mode for <feBlend>"):
        svg.elements.FeBlend(mode="sparkle")
