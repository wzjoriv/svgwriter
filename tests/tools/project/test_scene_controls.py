"""A scene's control cannot be named like a scene attribute, which its value would replace."""

import pytest

import vecscript as vs
from vecscript.errors import ProjectError
from vecscript.tools.project._build import control_arguments


def test_control_named_like_a_scene_attribute_is_refused() -> None:
    @vs.widgets.controls(name=vs.widgets.TextInput())
    class Card(vs.video.Scene):
        def __init__(self, name: str = "Ada") -> None:
            super().__init__()
            self.title = name

    with pytest.raises(ProjectError, match="control named 'name'"):
        control_arguments(Card, {})


def test_other_scene_controls_pass() -> None:
    @vs.widgets.controls(title=vs.widgets.TextInput())
    class Card(vs.video.Scene):
        def __init__(self, title: str = "Ada") -> None:
            super().__init__()
            self.title = title

    assert control_arguments(Card, {}) == {"title": "Ada"}
