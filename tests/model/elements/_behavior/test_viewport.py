"""
Viewport keywords keep their value whichever spelling is used.
"""

import pytest

import vecscript as vs


@pytest.mark.parametrize("factory", [vs.Svg, vs.Symbol])
def test_view_box_keyword_spellings(factory):
    element = factory(view_box="0 0 5 4")
    assert element.view_box == vs.ViewBox(0, 0, 5, 4)
    assert 'viewBox="0 0 5 4"' in element.to_string()
    with pytest.raises(TypeError, match=r"got viewBox='0 0 5 4'; use view_box='0 0 5 4'"):
        factory(viewBox="0 0 5 4")
