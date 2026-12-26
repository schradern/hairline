"""Ticks a user set with matplotlib's own calls (`ax.set_xticks([0, 1], ["pre", "post"])`, a locator, a formatter):
the layout keeps them, and places its own ticks only where nobody else did."""

from __future__ import annotations

from collections.abc import Sequence

from matplotlib.axis import Axis
from matplotlib.dates import DateLocator
from matplotlib.ticker import FixedLocator, Formatter, Locator, TickHelper


def is_given(axis: Axis, part: str) -> bool:
    """Whether the axis's major `part` ("locator" or "formatter") is the user's: neither matplotlib's default nor one
    hairline placed in an earlier layout. Axes that share their ticks share the answer."""
    ticker = axis.get_major_locator() if part == "locator" else axis.get_major_formatter()
    if getattr(ticker, "placed_by_hairline", False):
        return False
    flag = "isDefault_majloc" if part == "locator" else "isDefault_majfmt"
    shared = axis.axes.get_shared_x_axes() if axis.axis_name == "x" else axis.axes.get_shared_y_axes()
    peers = [ax.xaxis if axis.axis_name == "x" else ax.yaxis for ax in shared.get_siblings(axis.axes)]
    return not all(getattr(peer, flag) for peer in peers)


def given_breaks(axis: Axis, low: float, high: float) -> list[float] | None:
    """The user's tick positions: every one they listed, or those their locator finds in [low, high]; None where
    the layout chooses."""
    if not is_given(axis, "locator"):
        return None
    locator = axis.get_major_locator()
    # A date locator counts in calendar dates and reads them from the axis's own limits.
    found = axis.get_majorticklocs() if isinstance(locator, DateLocator) else locator.tick_values(low, high)
    breaks = sorted(float(value) for value in found)
    if isinstance(locator, FixedLocator):
        return breaks
    return [value for value in breaks if low - 1e-12 <= value <= high + 1e-12]


def placed(ticker: TickHelper) -> TickHelper:
    ticker.placed_by_hairline = True
    return ticker


def place_ticks(axis: Axis, breaks: Sequence[float], formatter: Formatter) -> list[str]:
    """The layout's ticks at `breaks`, written by `formatter`, where the user gave none; returns the labels drawn."""
    locator: Locator = FixedLocator(list(breaks))
    if not is_given(axis, "locator"):
        axis.set_major_locator(placed(locator))
    if not is_given(axis, "formatter"):
        axis.set_major_formatter(placed(formatter))
    return axis.get_major_formatter().format_ticks(list(breaks))
