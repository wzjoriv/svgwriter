"""A scene's control cannot be named like a scene attribute, which its value would replace."""

import pytest

import svgwriter as svg
from svgwriter.errors import ProjectError
from svgwriter.tools.project._build import control_arguments


def test_control_named_like_a_scene_attribute_is_refused() -> None:
    @svg.widgets.controls(name=svg.widgets.TextInput())
    class Card(svg.video.Scene):
        def __init__(self, name: str = "Ada") -> None:
            super().__init__()
            self.title = name

    with pytest.raises(ProjectError, match="control named 'name'"):
        control_arguments(Card, {})


def test_other_scene_controls_pass() -> None:
    @svg.widgets.controls(title=svg.widgets.TextInput())
    class Card(svg.video.Scene):
        def __init__(self, title: str = "Ada") -> None:
            super().__init__()
            self.title = title

    assert control_arguments(Card, {}) == {"title": "Ada"}
