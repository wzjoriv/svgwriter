"""The numbers of the beta, read from ``assets/data/beta.toml``."""

from typing import NamedTuple

import tomllib

import vecscript as vs


class Beta(NamedTuple):
    """Eight weeks of the beta: testers each week, the share still using the app, and streaks by habit."""

    weeks: list[str]
    testers: list[int]
    kept: list[int]
    habits: dict[str, int]
    rating: float
    quote: str


def beta() -> Beta:
    """The beta numbers, as the data file holds them."""
    with vs.Project.current().asset("data/beta.toml").open("rb") as file:
        data = tomllib.load(file)
    return Beta(data["weeks"], data["testers"], data["kept"], data["habits"], data["rating"], data["quote"])
