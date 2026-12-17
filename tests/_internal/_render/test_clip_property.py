import numpy as np

import svgwriter as svg


def _red_png() -> str:
    pixels = np.zeros((10, 10, 4))
    pixels[..., 0] = pixels[..., 3] = 1.0
    import base64

    return "data:image/png;base64," + base64.b64encode(svg.ops.encode(pixels)).decode()


def test_the_clip_property_insets_an_image_and_a_nested_viewport():
    href = _red_png()
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="60" height="20">'
        f'<image width="20" height="20" preserveAspectRatio="none" clip="rect(5, 5, 5, 5)" xlink:href="{href}"/>'
        '<svg x="40" width="20" height="20" clip="rect(5px auto 5px auto)"><rect width="20" height="20" fill="red"/>'
        "</svg></svg>")
    pixels = doc.rasterize()
    image, nested = pixels[:, :20, 3], pixels[:, 40:, 3]
    assert image[10, 10] > 0.9 and image[2, 10] < 0.1 and image[10, 2] < 0.1
    assert nested[10, 2] > 0.9 and nested[2, 10] < 0.1  # auto keeps the left and right edges
