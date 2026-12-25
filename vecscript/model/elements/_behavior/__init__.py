"""
Behavior shared by many element classes: attribute groups, transforms, geometry and conversions.
"""

from __future__ import annotations

from ._convert import Convertible
from ._geometry import PathOperand, union_outline
from ._mixins import (
    ConditionalAttributes,
    CoreAttributes,
    ExternalResourcesAttribute,
    GraphicsElement,
    PresentationAttributes,
    StyleAttributes,
    Transformable,
    XLinkAttributes,
    XmlSpace,
)
from ._moves import fitted_box
from ._points import BaselinePoints, Points
from ._presentation import StyleKeywords
from ._transformable import children_bbox, offset
from ._viewport import FitToViewBox, Positioned, positioned_bbox, unsized_error, user_units
from ._viewport_place import ViewportPlacement

__all__ = [
    "BaselinePoints",
    "ConditionalAttributes",
    "Convertible",
    "CoreAttributes",
    "ExternalResourcesAttribute",
    "FitToViewBox",
    "GraphicsElement",
    "PathOperand",
    "Points",
    "Positioned",
    "PresentationAttributes",
    "StyleAttributes",
    "StyleKeywords",
    "Transformable",
    "ViewportPlacement",
    "XLinkAttributes",
    "XmlSpace",
    "children_bbox",
    "fitted_box",
    "offset",
    "positioned_bbox",
    "union_outline",
    "unsized_error",
    "user_units",
]
