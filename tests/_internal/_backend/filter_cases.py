"""
Filtered drawings checked through CanvasKit against skia, by the tests here and the Node parity check: each filter
preset, and each filter primitive in a small scene.
"""

from __future__ import annotations

import base64

import numpy as np

import svgwriter as svg

__all__ = ["ATTRIBUTES", "PRIMITIVES", "SVG_HEAD", "filtered_demo", "preset_document", "primitive_document"]

SVG_HEAD = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="120" height="90">'


def _picture_uri() -> str:
    ys, xs = np.mgrid[0:16, 0:16]
    pixels = np.zeros((16, 16, 4))
    pixels[..., 0], pixels[..., 1], pixels[..., 2], pixels[..., 3] = xs / 15, ys / 15, 0.5, 1
    return "data:image/png;base64," + base64.b64encode(svg.Image(pixels).encode("png")).decode()


PRIMITIVES = {
    "blur": '<feGaussianBlur stdDeviation="3"/>',
    "wide blur": '<feGaussianBlur stdDeviation="6 2"/>',
    "offset": '<feOffset dx="5" dy="-3"/>',
    "color matrix": '<feColorMatrix type="saturate" values="0.3"/>',
    "luminance to alpha": '<feColorMatrix type="luminanceToAlpha"/>',
    "component transfer": '<feComponentTransfer><feFuncR type="gamma" amplitude="1" exponent="2.2"/>'
                          '<feFuncG type="table" tableValues="0 1 0.3"/><feFuncA type="discrete" tableValues="0 0.5 1"/>'
                          '<feFuncB type="linear" slope="0.5" intercept="0.2"/></feComponentTransfer>',
    "flood": '<feFlood flood-color="teal" flood-opacity="0.5"/><feComposite in2="SourceGraphic" operator="in"/>',
    "dilate": '<feMorphology operator="dilate" radius="3 1"/>',
    "erode": '<feMorphology operator="erode" radius="2"/>',
    "multiply": '<feOffset dx="8" dy="6" result="o"/><feBlend in="SourceGraphic" in2="o" mode="multiply"/>',
    "hue": '<feFlood flood-color="purple" result="f"/><feBlend in="SourceGraphic" in2="f" mode="hue"/>',
    "color dodge": '<feFlood flood-color="#808080" result="f"/><feBlend in="SourceGraphic" in2="f" mode="color-dodge"/>',
    "xor": '<feOffset dx="10" dy="6" result="o"/><feComposite in="SourceGraphic" in2="o" operator="xor"/>',
    "arithmetic": '<feOffset dx="10" dy="6" result="o"/><feComposite in="SourceGraphic" in2="o" operator="arithmetic" '
                  'k1="0.5" k2="0.5" k3="0.5" k4="0.1"/>',
    "merge": '<feOffset dx="6" dy="6" result="o"/><feMerge><feMergeNode in="o"/><feMergeNode in="SourceGraphic"/>'
             '</feMerge>',
    "convolve": '<feConvolveMatrix order="3" kernelMatrix="1 0 0 0 1 0 0 0 -1" bias="0.2"/>',
    "displacement": '<feTurbulence baseFrequency="0.05" numOctaves="2" result="t"/><feDisplacementMap '
                    'in="SourceGraphic" in2="t" scale="12" xChannelSelector="R" yChannelSelector="G"/>',
    "turbulence": '<feTurbulence baseFrequency="0.03 0.06" numOctaves="3" seed="4"/>',
    "fractal noise": '<feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2"/>',
    "image pixels": '<feImage x="10" y="10" width="40" height="30" xlink:href="{picture}"/>',
    "image element": '<feImage xlink:href="#target"/>',
    "tile": '<feOffset x="20" y="15" width="12" height="10"/><feTile/>',
    "diffuse distant light": '<feGaussianBlur in="SourceAlpha" stdDeviation="2"/><feDiffuseLighting surfaceScale="4" '
                             'lighting-color="#ffcc88"><feDistantLight azimuth="45" elevation="40"/></feDiffuseLighting>',
    "specular point light": '<feGaussianBlur in="SourceAlpha" stdDeviation="2"/><feSpecularLighting surfaceScale="3" '
                            'specularExponent="12"><fePointLight x="30" y="20" z="40"/></feSpecularLighting>',
    "specular spot light": '<feSpecularLighting in="SourceAlpha" surfaceScale="2"><feSpotLight x="10" y="10" z="60" '
                           'pointsAtX="60" pointsAtY="50" limitingConeAngle="30"/></feSpecularLighting>',
    "fill paint": '<feComposite in="FillPaint" in2="SourceAlpha" operator="in"/>',
    "background image": '<feBlend in="SourceGraphic" in2="BackgroundImage" mode="multiply"/>',
    "bounding box units": '<feOffset dx="0.1" dy="0.05"/><feGaussianBlur stdDeviation="0.03"/>',
    "srgb": '<feGaussianBlur stdDeviation="4"/><feColorMatrix type="hueRotate" values="90"/>',
}
ATTRIBUTES = {"bounding box units": 'primitiveUnits="objectBoundingBox"', "srgb": 'color-interpolation-filters="sRGB"',
              "flood": 'color-interpolation-filters="sRGB"', "displacement": 'color-interpolation-filters="sRGB"'}
"""Flood and displacement run in sRGB: skia's SVG renderer, which draws them on desktop, mixes them in sRGB."""


def primitive_document(name: str) -> svg.Document:
    body = PRIMITIVES[name].format(picture=_picture_uri())
    return svg.Document.from_string(
        f'{SVG_HEAD}<defs><linearGradient id="g"><stop offset="0" stop-color="#3b82f6"/>'
        '<stop offset="1" stop-color="#facc15"/></linearGradient><circle id="target" cx="40" cy="40" r="15" '
        f'fill="orange"/></defs><filter id="f" {ATTRIBUTES.get(name, "")}>{body}</filter>'
        '<g enable-background="new"><rect width="120" height="90" fill="#e2e8f0"/>'
        '<rect x="60" y="0" width="60" height="45" fill="#14b8a6"/><g filter="url(#f)">'
        '<rect x="20" y="15" width="50" height="40" fill="#ef4444" rx="6"/>'
        '<circle cx="75" cy="55" r="22" fill="url(#g)" stroke="navy" stroke-width="2"/></g></g></svg>')


def preset_document(name: str, transform: str | None = None) -> svg.Document:
    doc = svg.Document(120, 90)
    doc.rect(0, 0, 120, 90, fill="#f1f5f9")
    group = doc.add(svg.Group(filter=svg.filters.get(name)(), transform=transform))
    group.add(svg.rect(20, 15, 50, 40, fill="#ef4444", rx=6))
    group.add(svg.circle(75, 55, 22, fill=svg.LinearGradient.horizontal("#3b82f6", "#facc15")))
    return doc




def filtered_demo() -> svg.Document:
    """A drawing using filters the way the demos do: shadows, a glow, a bevel, noise and a blurred image."""
    ys, xs = np.mgrid[0:24, 0:24]
    pixels = np.zeros((24, 24, 4), np.uint8)
    pixels[..., 0], pixels[..., 1], pixels[..., 2], pixels[..., 3] = xs * 10, ys * 10, 160, 255
    doc = svg.Document(320, 200)
    doc.rect(0, 0, 320, 200, fill=svg.LinearGradient.vertical("#e0f2fe", "#f8fafc"))
    doc.rect(20, 20, 120, 70, fill="white", rx=10, filter=svg.filters.drop_shadow(3, 4, blur=4))
    doc.circle(220, 60, 32, fill="#f59e0b", filter=svg.filters.glow(5, color="#fde68a"))
    doc.rect(170, 110, 120, 60, fill="#6366f1", rx=8, filter=svg.filters.bevel())
    doc.rect(20, 110, 120, 60, fill="#10b981", filter=svg.filters.grain())
    picture = doc.add(svg.Image(pixels, 40, 30, 60, 50))
    picture.filter = svg.filters.blur(1.5)
    group = doc.add(svg.Group(filter=svg.filters.sepia(), transform="rotate(-8 80 140)"))
    group.add(svg.circle(80, 140, 18, fill="#ef4444"))
    return doc
