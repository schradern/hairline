"""Tick positions, tick labels and their visibility for hairline panels."""

from __future__ import annotations

import datetime as dt
import math

import matplotlib.dates as mdates
import numpy as np
from matplotlib.axes import Axes
from matplotlib.axis import Axis
from matplotlib.collections import PathCollection
from matplotlib.ticker import FuncFormatter, ScalarFormatter
from matplotlib.transforms import ScaledTranslation

from hairline.layout.given_ticks import given_breaks, is_given, place_ticks
from hairline.layout.measure import text_width
from hairline.numbers import format_compact, format_number, format_percent, number_unit
from hairline.ticks import are_years, axis_limits, date_breaks, date_labels, nice_breaks
from hairline.tokens import load_tokens


def decimals_for(step: float) -> int:
    digits = max(0, -math.floor(math.log10(step) + 1e-9))
    while abs(step * 10 ** digits - round(step * 10 ** digits)) > 1e-9 and digits < 10:
        digits += 1
    return digits


def is_date_axis(axis: Axis) -> bool:
    converter = axis.get_converter() if hasattr(axis, "get_converter") else axis.converter
    return converter is not None and "Date" in type(converter).__name__


# Decimals of matplotlib's day numbers that still tell seconds apart.
MOMENT_DIGITS = 6
# Room (days) either side of a single date, which has no span of its own.
HALF_A_DAY = 0.5


def x_values(ax: Axes) -> np.ndarray:
    """The x values of the lines and points drawn from data (a line across the panel has none)."""
    lines = [ax.convert_xunits(line.get_xdata(orig=False)) for line in ax.lines
             if line.get_transform().contains_branch(ax.transData)]
    points = [np.ma.getdata(item.get_offsets())[:, 0] for item in ax.collections if isinstance(item, PathCollection)]
    return np.concatenate([np.asarray(found, dtype=float) for found in lines + points]) if lines or points else \
        np.empty(0)


def whole_second(moment: dt.datetime) -> dt.datetime:
    """The clock time to the second, without its zone: matplotlib's day numbers leave microsecond noise."""
    return (moment.replace(tzinfo=None) + dt.timedelta(milliseconds=500)).replace(microsecond=0)


def configure_date_ticks(ax: Axes, locale: str) -> list[str]:
    """Ticks by month, year, day or clock time, whichever suits the span, the same rule as the R package."""
    zone = ax.xaxis.get_units()
    zone = zone if isinstance(zone, dt.tzinfo) else dt.UTC
    low, high = (whole_second(mdates.num2date(value, tz=zone)) for value in sorted(ax.get_xlim()))
    values = [whole_second(mdates.num2date(value, tz=zone)) for value in x_values(ax) if math.isfinite(value)]
    daily = bool(values) and all(value.time() == dt.time(0) for value in values)
    moments = date_breaks(low, high, daily)
    positions = [mdates.date2num(moment.replace(tzinfo=zone)) for moment in moments]
    labels = dict(zip((round(position, MOMENT_DIGITS) for position in positions), date_labels(moments, locale),
                      strict=True))
    given = given_breaks(ax.xaxis, *sorted(ax.get_xlim()))
    if given is not None and not is_given(ax.xaxis, "formatter"):
        moments = [whole_second(mdates.num2date(value, tz=zone)) for value in given]
        labels = dict(zip((round(position, MOMENT_DIGITS) for position in given), date_labels(moments, locale),
                          strict=True))
    formatter = FuncFormatter(lambda value, _position=None: labels.get(round(value, MOMENT_DIGITS), ""))
    return place_ticks(ax.xaxis, positions if given is None else given, formatter)


def is_numeric_axis(axis: Axis) -> bool:
    converter = axis.get_converter() if hasattr(axis, "get_converter") else axis.converter
    if is_given(axis, "formatter"):
        return converter is None and axis.get_scale() == "linear"
    return converter is None and isinstance(axis.get_major_formatter(), (ScalarFormatter, FuncFormatter))


def data_interval(axes: list[Axes], which: str) -> tuple[float, float]:
    """Union of the data ranges of `axes` along one direction; (0, 1) when there is no data."""
    values = [value for ax in axes for value in (ax.dataLim.intervaly if which == "y" else ax.dataLim.intervalx)
              if math.isfinite(value)]
    return (min(values), max(values)) if values else (0.0, 1.0)


def axis_breaks(ax: Axes, which: str, interval: tuple[float, float] | None, target: int,
                whole: bool = False) -> list[float]:
    if interval is not None:
        return nice_breaks(*interval, target=target, whole=whole)
    low, high = sorted(ax.get_ylim() if which == "y" else ax.get_xlim())
    return [value for value in nice_breaks(low, high, target=target, whole=whole)
            if low - 1e-12 <= value <= high + 1e-12]


def tick_formatter(breaks: list[float], percent: bool, locale: str, years: bool = False) -> FuncFormatter:
    """Locale labels with the decimals the step needs; numbers from 10^9 on in one short-scale unit for the whole
    axis (0, 0.5 tn, 1 tn), so that thirteen digits never crowd an axis. Years are written as years: 2024."""
    if years:
        return FuncFormatter(lambda value, _position=None: str(round(value)))
    step = breaks[1] - breaks[0] if len(breaks) > 1 else 1.0
    unit = None if percent else number_unit(breaks, locale)
    digits = decimals_for(step * (100 if percent else 1) / (unit[0] if unit else 1))
    top = breaks[-1]

    def label(value: float, _position: object = None) -> str:
        if percent:
            return format_percent(value, digits, locale) if math.isclose(value, top) else format_number(
                value * 100, digits, locale)
        return format_compact(value, digits, unit, locale)
    return FuncFormatter(label)


def configure_ticks(ax: Axes, which: str, interval: tuple[float, float] | None, percent: bool, locale: str,
                    target: int = 5, margin: float = 0.0, whole: bool = False) -> list[str]:
    """Set nice breaks and locale labels on a numeric axis; `interval` None keeps the user's limits, and ticks the
    user set stay theirs."""
    axis = ax.yaxis if which == "y" else ax.xaxis
    if which == "x" and is_date_axis(axis):
        if interval is not None:
            alone = HALF_A_DAY if interval[0] == interval[1] else 0.0
            ax.set_xlim(interval[0] - alone, interval[1] + alone, auto=False)
        return configure_date_ticks(ax, locale)
    if not is_numeric_axis(axis):
        return [label.get_text() for label in axis.get_ticklabels()]
    years = which == "x" and not percent and are_years(x_values(ax))
    view = interval or sorted(ax.get_ylim() if which == "y" else ax.get_xlim())
    breaks = given_breaks(axis, *view)
    if breaks is None:
        breaks = axis_breaks(ax, which, interval, target, whole or years)
    if interval is not None:
        limits = axis_limits(*interval, breaks or list(interval), margin)
        (ax.set_ylim if which == "y" else ax.set_xlim)(*limits, auto=False)
    return place_ticks(axis, breaks, tick_formatter(breaks or list(view), percent, locale, years))


def label_width(labels: list[str], family: str, size: float) -> float:
    return max((text_width(label, family, size) for label in labels), default=0.0)


def edge_alignment(offset: float) -> str:
    """Labels at the plot's left or right edge align inward, so they stay clear of the y labels and the margin."""
    tolerance = load_tokens()["ticks"]["edge_tolerance"]
    return "left" if offset <= tolerance else "right" if offset >= 1 - tolerance else "center"


def align_edge_labels(ax: Axes) -> None:
    low, high = ax.get_xlim()
    locations = ax.xaxis.get_majorticklocs()
    for tick, location in zip(ax.xaxis.get_major_ticks(len(locations)), locations, strict=True):
        tick.label1.set_horizontalalignment(edge_alignment((location - low) / (high - low)))


def set_tick_visibility(ax: Axes, show_x: bool, show_y: bool, y_pad: float, x_pad: float) -> None:
    ax.tick_params(axis="x", labelbottom=show_x, pad=x_pad)
    ax.tick_params(axis="y", labelleft=show_y, pad=y_pad)


def centre_y_labels(ax: Axes, lift: float) -> None:
    """Each y tick label's cap height centred on its tick, as R's axes and the charts drawn in pt place theirs:
    matplotlib's centre_baseline centres the font's ascender, so each label is lifted by `lift` pt, half of what
    the ascender stands above the cap height. A label of several lines stays centred as a block."""
    shift = ScaledTranslation(0, lift / 72, ax.figure.dpi_scale_trans)
    for tick in ax.yaxis.get_major_ticks(len(ax.yaxis.get_majorticklocs())):
        tick.label1.set_transform(ax.get_yaxis_text1_transform(tick.get_pad())[0] + shift)
