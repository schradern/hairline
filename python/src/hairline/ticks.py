"""Tick positions shared with the R package: 3 to 6 'nice' breaks covering the data range."""

from __future__ import annotations

import datetime as dt
import math

import numpy as np

from hairline.tokens import load_tokens

EPSILON = 1e-9


# A range this small beside its values is float noise: a flat series, not one that rises.
RANGE_NOISE = 1e-12


def padded_range(low: float, high: float) -> tuple[float, float]:
    """The range, or, where every value is the same, a quarter of the value on either side."""
    if high - low > RANGE_NOISE * max(abs(low), abs(high)):
        return low, high
    pad = abs(low) * 0.25 if low != 0 else 1.0
    return low - pad, high + pad


def variants(low: float, high: float, step: float, rules: dict, wants_zero: bool) -> list[tuple[float, float]]:
    """Break ranges the data passes by at most 10 % below / 20 % above their extent, never on the side facing zero
    when zero belongs on the axis."""
    start = math.floor(low / step + EPSILON) * step
    end = math.ceil(high / step - EPSILON) * step
    options = []
    for first in (start, start + step):
        for last in (end, end - step):
            extent = last - first
            faces_zero = wants_zero and ((low >= 0 and first > low + 1e-12) or (high <= 0 and last < high - 1e-12))
            if extent > 0 and not faces_zero and first - low <= rules["overshoot_low"] * extent + 1e-12 and \
                    high - last <= rules["overshoot_high"] * extent + 1e-12:
                options.append((first, last))
    return options


def near_zero(low: float, high: float) -> bool:
    """Zero belongs on the axis when the data spans it or starts within the lower half of its magnitude."""
    return low <= 0 <= high or 0 < low <= 0.5 * high or 0.5 * low <= high < 0


def misfit(low: float, high: float, start: float, end: float, wants_zero: bool) -> float:
    """The larger of the empty share of the axis and the share by which data passes the outer breaks."""
    extent = end - start
    floor = min(low, 0.0) if wants_zero and low > 0 else low
    ceiling = max(high, 0.0) if wants_zero and high < 0 else high
    empty = max(0.0, floor - start) + max(0.0, end - ceiling)
    overshoot = max(0.0, start - low) + max(0.0, high - end)
    return round(max(empty, overshoot) / extent, 9)


# Ticks an axis aims for on a panel of its own (fewer on a narrow plot or in a grid of panels).
TARGET = 5


def nice_breaks(low: float, high: float, target: int = TARGET, whole: bool = False) -> list[float]:
    """Return 3 to 6 round values; data may pass the first break by 10 % and the last by 20 % of the axis.
    `whole` (counts) keeps the steps to whole numbers; a range too short for three whole breaks gets each whole
    number in it (same rule in R)."""
    if low > high:
        raise ValueError(f"hairline: nice_breaks got low {low:g} is above high {high:g}; pass the range in order")
    rules = load_tokens()["ticks"]
    low, high = padded_range(low, high)
    magnitude = math.floor(math.log10(high - low))
    wants_zero = near_zero(low, high)
    best = None
    for exponent in range(magnitude - 1, magnitude + 2):
        for multiplier in rules["multipliers"]:
            step = multiplier * 10.0 ** exponent
            if whole and (step < 1 or step != round(step)):
                continue
            for start, end in variants(low, high, step, rules, wants_zero):
                count = round((end - start) / step) + 1
                if not rules["min"] <= count <= rules["max"]:
                    continue
                misses_zero = wants_zero and not start <= 0 <= end
                key = (abs(count - target), misses_zero, misfit(low, high, start, end, wants_zero), end - start,
                       -step)
                if best is None or key < best[0]:
                    best = (key, start, step, count)
    if best is None and whole:
        return [float(value) for value in range(math.floor(low), math.ceil(high) + 1)]
    if best is None:
        raise ValueError(f"hairline: no tick spacing found for range {low:g} to {high:g}")
    _, start, step, count = best
    return [float(f"{start + index * step:.10g}") for index in range(count)]


def axis_limits(low: float, high: float, breaks: list[float], margin: float = 0.0) -> tuple[float, float]:
    """Axis range: the breaks, widened to any data that passes them. `margin` (a share of the break range) keeps
    marks with a size, such as points, whole: data within it of an outer break widens the axis by it (same rule
    in R)."""
    pad = margin * (breaks[-1] - breaks[0])
    return min(low - pad, breaks[0]), max(high + pad, breaks[-1])


# Ticks by day and by clock are counted from this Monday, so weeks start on Mondays and hours at midnight.
FIRST_MONDAY = dt.datetime(1970, 1, 5)
FEWEST_DATE_TICKS, MOST_DATE_TICKS = 3, 7


def month_starts(low: dt.datetime, high: dt.datetime, step: int) -> list[dt.datetime]:
    """First days of months in [low, high] whose month is aligned to January in steps of `step`."""
    found, year, month = [], low.year, low.month
    while (year, month) <= (high.year, high.month):
        moment = dt.datetime(year, month, 1)
        if low <= moment <= high and (month - 1) % step == 0:
            found.append(moment)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return found


def even_moments(low: dt.datetime, high: dt.datetime, seconds: int) -> list[dt.datetime]:
    """Moments in [low, high] every `seconds`, counted from a Monday's midnight."""
    step = dt.timedelta(seconds=seconds)
    first = -((FIRST_MONDAY - low) // step)
    count = (high - FIRST_MONDAY) // step - first + 1
    return [FIRST_MONDAY + (first + index) * step for index in range(count)] if 0 < count <= MOST_DATE_TICKS else []


def closest_ticks(options: list[list[dt.datetime]], target: int) -> list[dt.datetime] | None:
    """The option with 3 to 7 ticks closest to `target` (ties: the later one, with the larger step)."""
    usable = [option for option in options if FEWEST_DATE_TICKS <= len(option) <= MOST_DATE_TICKS]
    return min(reversed(usable), key=lambda option: abs(len(option) - target)) if usable else None


def date_breaks(low: dt.datetime, high: dt.datetime, daily: bool, target: int = 5) -> list[dt.datetime]:
    """Ticks of a date axis: months aligned to January, years when those are too many, days when they are too few,
    and clock times for less than three days. `daily`: the data are whole days, which clock times would not serve."""
    rules, day = load_tokens()["ticks"], 24 * 3600
    months = [month_starts(low, high, step) for step in rules["month_steps"]]
    years = [[moment for moment in months[-1] if moment.year % step == 0] for step in rules["year_steps"]]
    days = [even_moments(low, high, step * day) for step in rules["day_steps"]]
    clock = [] if daily else [even_moments(low, high, step) for step in rules["second_steps"]]
    for options in (months, years, days, clock):
        found = closest_ticks(options, target)
        if found is not None:
            return found
    return days[0] or [low]


def month_label(moment: dt.date, locale: str) -> str:
    """'2025' at January, otherwise the month's short name in the locale."""
    return str(moment.year) if moment.month == 1 else load_tokens()["locales"][locale]["months"][moment.month - 1]


def day_label(moment: dt.date, locale: str) -> str:
    """'3 Mar', '3. Mär'."""
    words = load_tokens()["locales"][locale]
    return words["day_month"].format(day=moment.day, month=words["months"][moment.month - 1])


def date_labels(moments: list[dt.datetime], locale: str) -> list[str]:
    """Month ticks as months (the year at January), day ticks as days, clock times with the day at midnight."""
    midnight = [moment.time() == dt.time(0) for moment in moments]
    if len(moments) > 1 and all(midnight) and all(moment.day == 1 for moment in moments):
        return [month_label(moment, locale) for moment in moments]
    shape = "%H:%M:%S" if any(moment.second for moment in moments) else "%H:%M"
    return [day_label(moment, locale) if whole else moment.strftime(shape)
            for moment, whole in zip(moments, midnight, strict=True)]


def are_years(values: object) -> bool:
    """Whether an x axis' numbers are calendar years: whole, within 1900 to 2100, and more than one. A year is written
    without a thousands separator."""
    array = np.asarray(values, dtype=float)
    array = array[np.isfinite(array)]
    if not len(array):
        return False
    first, last = load_tokens()["ticks"]["year_range"]
    return bool((array == np.round(array)).all() and first <= array.min() < array.max() <= last)
