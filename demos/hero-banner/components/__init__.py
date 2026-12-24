"""The parts of the home page: the nav bar, the hero with its goo, the features, the numbers, the words of
others and the footer."""

from .features import features
from .footer import footer
from .goo import glint, goo, orbits
from .hero import cta_button, hero_copy
from .nav import logo, nav
from .stats import stats
from .testimonials import testimonials

__all__ = ["cta_button", "features", "footer", "glint", "goo", "hero_copy", "logo", "nav", "orbits", "stats",
           "testimonials"]
