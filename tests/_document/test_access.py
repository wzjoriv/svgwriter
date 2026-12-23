import svgwriter as svg


def test_find_searches_the_whole_drawing_like_the_root() -> None:
    doc = svg.Document(100, 100)
    group = doc.group()
    first = group.circle(10, 10, 5)
    second = doc.circle(50, 50, 5)
    assert doc.find("circle") is first
    assert doc.find(svg.Circle) is doc.root.find(svg.Circle)
    assert doc.find_all("circle") == [first, second]
    assert doc.find("rect") is None and doc.find_all(svg.Rect) == []
