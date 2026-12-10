"""
Behaviour shared by many element classes: attribute groups, transforms, geometry and conversions.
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
from ._transformable import children_bbox, offset
from ._viewport import FitToViewBox, Positioned, positioned_bbox, unsized_error, user_units

__all__ = [
    "ConditionalAttributes",
    "Convertible",
    "CoreAttributes",
    "ExternalResourcesAttribute",
    "FitToViewBox",
    "GraphicsElement",
    "PathOperand",
    "Positioned",
    "PresentationAttributes",
    "StyleAttributes",
    "Transformable",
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
