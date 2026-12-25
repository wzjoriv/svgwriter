import vecscript as vs


def test_a_moment_keeps_the_layout_and_page_at_rest() -> None:
    card = vs.rect(width=40, height=20)
    card.animate.pulse(1.0, scale=1.5)
    label = vs.text("pulse", font_size=10)
    doc = vs.Document()
    doc += vs.VStack(card, label, gap=4, align="center")
    rest = doc.snapshot(0.0)
    moving = doc.snapshot(0.5)
    assert (moving.root.get("width"), moving.root.get("height")) == (rest.root.get("width"), rest.root.get("height"))
    assert moving.root.find(vs.Text).matrix == rest.root.find(vs.Text).matrix
