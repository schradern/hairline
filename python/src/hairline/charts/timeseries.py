"""Small-multiple time series with two levels of detail."""

from __future__ import annotations

import math
import numbers
import warnings
from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from hairline.charts.common import (
    check_columns,
    check_digits,
    check_labels,
    check_numeric,
    check_present,
    clip_caption,
    clip_limits,
    humanise,
    joined,
    ordered_names,
    partial_caption,
    titled,
    warn_percent,
    with_caption,
)
from hairline.charts.options import Reference, apply_options
from hairline.charts.summaries import STAT_NAMES, are_shares, as_names, shares_note, stat_label
from hairline.charts.timeseries_alt import rolling_line, series_line, timeseries_description
from hairline.charts.timeseries_summary import (
    TIMESERIES_STATS,
    checked_summary,
    draw_summary_series,
    panel_stats,
    summary_legend_items,
)
from hairline.figure import HairlineFigure, figure
from hairline.focus import REFERENCE_ID
from hairline.fonts import families
from hairline.marks import SECONDARY_ID, single_color
from hairline.numbers import format_number, format_percent, given_places, takes_halves, word
from hairline.settings import current_settings, role_size
from hairline.tokens import load_tokens


def groups_of(data: pd.DataFrame, by: str | None, order: Sequence[str] | None,
              chart: str = "chart") -> list[tuple[str, pd.DataFrame]]:
    """Rows per group in `order` (or category, else data order); groups match by their text, so order=["1"] finds
    the group 1. A missing group label and an order naming no group are refused."""
    if by is None:
        return [("", data)]
    check_labels(data, [by], chart)
    names = ordered_names(data[by], order, chart, by)
    labels = data[by].astype(str)
    return [(name, data[labels == name]) for name in names]


def threshold_text(threshold: float, percent: bool) -> str:
    """The threshold as given: 12.5, not 13, which other values would reach."""
    if percent:
        return format_percent(threshold, given_places(threshold * 100))
    return format_number(threshold, given_places(threshold))


# Four digits alone are a year within `ticks.year_range`, eight a day (20250131); other digits are a number.
DIGITS_ALONE = r"\d{4}|\d{8}"


def with_axis_values(data: pd.DataFrame, x: str) -> pd.DataFrame:
    """Rows with a place on the x axis: numbers and dates as they are, text as the dates (2025, 2025-01, 2025-01-31,
    2025-01-31T10:00) or numbers it writes. Other text has no order the chart could know, so it is refused; rows
    without an x are left out with a warning."""
    placed = data[data[x].notna()]
    if len(placed) < len(data):
        warnings.warn(f"hairline: timeseries: {len(data) - len(placed)} of {len(data)} rows have no '{x}' and are left "
                      "out", stacklevel=4)
    if not len(placed):
        raise ValueError(f"hairline: timeseries: '{x}' is missing in every row")
    if pd.api.types.is_numeric_dtype(placed[x]) or pd.api.types.is_datetime64_any_dtype(placed[x]):
        return placed
    text = placed[x].astype(str).str.strip()
    numbers_read = pd.to_numeric(text, errors="coerce")
    first, last = load_tokens()["ticks"]["year_range"]
    parsed = iso_datetimes(text)
    dated = parsed.notna() & (text.str.fullmatch(DIGITS_ALONE).eq(False) | parsed.dt.year.between(first, last))
    if dated.all():
        return placed.assign(**{x: parsed})
    if numbers_read.notna().all():
        return placed.assign(**{x: numbers_read})
    raise ValueError(f"hairline: timeseries: '{x}' has {text[~dated & numbers_read.isna()].iloc[0]!r}, which is "
                     "neither a number nor an ISO date (2025-01-31); convert it first, e.g. "
                     f"pd.to_datetime(data['{x}'], format='%d.%m.%Y')")


def warn_repeated(groups: Sequence[tuple[str, pd.DataFrame]], x: str) -> None:
    """Several rows at one x are averaged for the rolling mean, which is what the reader sees first."""
    repeated = max((int(rows[x].value_counts().max()) for _, rows in groups if len(rows)), default=1)
    if repeated > 1:
        warnings.warn(f"hairline: timeseries: up to {repeated} rows share one '{x}'; the rolling mean averages them "
                      "first. Use by= for a panel per group, or summary= to show their centre and spread", stacklevel=4)


def iso_datetimes(values: pd.Series) -> pd.Series:
    """ISO date and time text as datetimes, NaT where a value is not ISO. Text with zone offsets (+01:00 and +02:00
    across a clock change) is read in UTC, which mixed offsets need."""
    zoned = values.astype(str).str.contains(r"(?:Z|[+-]\d{2}:?\d{2})$", regex=True).any()
    return pd.to_datetime(values, format="ISO8601", errors="coerce", utc=bool(zoned))


def check_window(window: object) -> None:
    if isinstance(window, bool) or not isinstance(window, numbers.Real) or not window >= 1 or window != int(window):
        raise ValueError(f"hairline: timeseries: window must be a whole number of 1 or more; got {window!r}")


def draw_series(ax, rows: pd.DataFrame, x: str, y: str, color: str, window: int, raw: bool) -> None:
    lines, base = load_tokens()["lines"], current_settings().base_size
    rows = rows.sort_values([x, y])
    if raw:
        ax.plot(rows[x], rows[y], color=color, linewidth=lines["secondary"] * base, alpha=lines["secondary_opacity"],
                gid=SECONDARY_ID)
    smooth = rolling_line(rows, x, y, window)
    ax.plot(smooth["x"], smooth["value"], color=color, linewidth=lines["data"] * base)


def reference_style() -> dict:
    rules, base = load_tokens()["reference"], current_settings().base_size
    return {"color": rules["color"], "linewidth": rules["width"] * base, "gid": REFERENCE_ID, "label": "_nolegend_"}


def caption_note(ax, text: str, x: object, settings) -> None:
    """Event label at the bottom of the panel, right of its line (the top holds thresholds and their labels)."""
    gap = load_tokens()["reference"]["label_gap"] * role_size(settings, "caption")
    ax.annotate(text, xy=(x, 0), xycoords=("data", "axes fraction"), xytext=(gap, gap), textcoords="offset points",
                ha="left", va="bottom", fontsize=role_size(settings, "caption"), color=settings.neutral["faint"],
                fontfamily=families(settings.font), annotation_clip=False)


def as_x(value: object, is_date: bool, key: str) -> object:
    """A band's or event's position on the x axis: a date (or ISO text) on a date axis, a number otherwise."""
    if not is_date:
        if isinstance(value, bool) or not isinstance(value, numbers.Real) or not math.isfinite(value):
            raise ValueError(f"hairline: timeseries: {key} {value!r} is not a number; the x axis holds numbers")
        return value
    try:
        if isinstance(value, numbers.Real):
            raise TypeError("a number is no date")
        return pd.Timestamp(value)
    except (ValueError, TypeError) as error:
        raise ValueError(f"hairline: timeseries: {key} {value!r} is not a date; the x axis holds dates, such as "
                         "'2024-03-10'") from error


def check_marks(bands: Sequence[Mapping], events: Sequence[Mapping]) -> None:
    """Bands need start and end, events need x."""
    for kind, items, keys in (("band", bands, ("start", "end")), ("event", events, ("x",))):
        for index, item in enumerate(items):
            missing = [key for key in keys if key not in item]
            if missing:
                raise ValueError(f"hairline: timeseries: {kind} {index + 1} needs {' and '.join(keys)}; missing "
                                 f"{', '.join(missing)}")


def draw_marks(ax, bands: Sequence[Mapping], events: Sequence[Mapping], name: str, is_date: bool) -> None:
    settings = ax.figure.hairline_figure.settings
    for band in bands:
        if band.get("panels") is None or name in band["panels"]:
            ax.axvspan(as_x(band["start"], is_date, "band start"), as_x(band["end"], is_date, "band end"),
                       color=settings.neutral["band"],
                       zorder=0, linewidth=0)
    for event in events:
        if event.get("panels") is None or name in event["panels"]:
            ax.axvline(as_x(event["x"], is_date, "event x"), **{**reference_style(), "color": settings.neutral["muted"],
                                                     "linestyle": (0, (1, 2))})
            if event.get("label"):
                caption_note(ax, event["label"], as_x(event["x"], is_date, "event x"), settings)


def partial_span(key: object, is_date: bool) -> tuple[object, object]:
    """An incomplete period on the x axis: a year ("2021") or a date on a date axis, a number otherwise; it reaches
    to the next year, day or number."""
    if not is_date:
        try:
            start = as_x(float(key) if isinstance(key, str) else key, False, "partial")
        except ValueError:
            raise ValueError(f"hairline: timeseries: partial names {key!r}, which is not an x value") from None
        return start - 0.5, start + 0.5
    text = str(key)
    if text.isdigit() and len(text) == 4:
        return pd.Timestamp(f"{text}-01-01"), pd.Timestamp(f"{int(text) + 1}-01-01")
    start = as_x(key, True, "partial")
    return start, start + np.timedelta64(1, "D")


def draw_partial(ax, partial: Mapping[str, str], is_date: bool) -> None:
    """Incomplete periods drawn lighter: a veil of the surface colour over the data there, as bars of an
    incomplete year are drawn lighter."""
    settings = current_settings()
    for key in partial:
        start, end = partial_span(key, is_date)
        ax.axvspan(start, end, color=settings.neutral["surface"], alpha=1 - load_tokens()["partial"]["opacity"],
                   zorder=2.5, linewidth=0, label="_nolegend_")


def legend_items(raw: bool, period_mean: bool, bands: Sequence[Mapping], labels: Mapping[str, str | None],
                 marks: tuple[str, str | None] | None = None) -> list:
    neutral = current_settings().neutral
    items = [("thin", neutral["ink"], labels["raw"])] if raw else []
    items += summary_legend_items(marks) if marks else [("line", neutral["ink"], labels["mean"])]
    if period_mean:
        items.append(("dash", neutral["muted"], word("period_mean")))
    if labels["threshold"]:
        items.append(("dash", load_tokens()["reference"]["color"], labels["threshold"]))
    items += [("band", neutral["band"], band["label"]) for band in bands[:1] if band.get("label")]
    return items


def timeseries(data: pd.DataFrame, x: str, y: str, by: str | None = None, *, title: str | None = None,
               subtitle: str | None = None, caption: str | None = None, window: int = 7, raw: bool = True,
               period_mean: bool = False, percent: bool = False, threshold: float | None = None,
               threshold_label: str | None = None, threshold_legend: str | None = None,
               stats: Sequence[str] = ("mean", "median"), share_label: str | None = None, key: str | None = None,
               key_panels: Sequence[str] | None = None, highlight: Sequence[str] | None = None,
               qualifiers: Mapping[str, str] | None = None, bands: Sequence[Mapping] = (),
               events: Sequence[Mapping] = (), order: Sequence[str] | None = None, raw_label: str | None = None,
               mean_label: str | None = None, colors: Mapping[str, str] | None = None,
               size: str = "double", partial: Mapping[str, str] | None = None, color_by: str | None = None,
               dimension: str | None = None, clip: float | tuple[float | None, float | None] | None = None,
               clip_stats: bool = False, x_title: str | None = None, y_title: str | None = None,
               reference: Reference = None, reference_legend: bool = False, key_title: str | None = None,
               summary: str | Sequence[str] | None = None, digits: int | None = None) -> HairlineFigure:
    """One panel per group: raw values thin under a trailing rolling mean, with key numbers in the panel headers.
    `x` holds numbers, dates or ISO text. `window` counts values, not days: a gap in the dates does not end it, and
    rows that share an x are averaged into one value first.
    `partial` names incomplete periods ({"2021": "2 months"}: a year, a date, or an x value) and what they hold:
    they are drawn lighter and the caption says so. `color_by` colours the panels by a coarser column;
    `dimension` keeps their colours off another dimension's slots. Shared with the other charts: `clip` and
    `clip_stats` (as in `spread()`), `x_title`, `y_title`, `reference` (lines at y values, beside `threshold`;
    `reference_legend` names the label in the legend row) and `key_title`.

    `stats` names the key numbers in the panel headers: any of "mean", "median", "iqr", "range", "sd", "ci", "n"
    and "share_above" (with `threshold`). `summary` summarises the values at each x instead of drawing them under
    a rolling mean: the centre as the line, its interval as a band in the series' colour (("median", "iqr"),
    ("mean", "ci"), ("mean", "sd"); "range" with either), both named in the legend. `digits` sets the decimals
    of the key numbers, the tooltips and the alt text (a mean of whole numbers takes one more); by default the values'
    size and spread decide.

    Example::

        cases = pd.DataFrame({"month": pd.date_range("2025-01-01", periods=12, freq="MS"),
                              "infections": [9, 7, 8, 6, 5, 6, 4, 5, 3, 4, 3, 2]})
        hl.timeseries(cases, "month", "infections", window=3)
    """
    from hairline.charts.common import series_colors
    check_columns(data, [x, y, by, color_by])
    check_window(window)
    check_digits(digits, "timeseries")
    check_present(data, y, "timeseries")
    check_numeric(data, [y], "timeseries")
    if percent:
        warn_percent(data, [y], "timeseries")
    check_marks(bands, events)
    marks = checked_summary(summary)
    data = with_axis_values(data, x)
    title = title or (titled("by", value=humanise(y), group=joined([by])) if by else
                      titled("over_time", value=humanise(y)))
    groups = groups_of(data, by, order, "timeseries")
    if not marks:
        warn_repeated(groups, x)
    every = pd.concat([rows[y] for _, rows in groups]).dropna().to_numpy(dtype=float)
    limits = clip_limits(every, clip, "timeseries")
    clipped = clip_caption(every, limits, clip, clip_stats, current_settings().locale, percent)
    shares = are_shares(every)
    caption = with_caption(caption, partial_caption(partial, current_settings().locale), clipped,
                           shares_note((*(marks or ()), *as_names(stats, "timeseries", "stats", TIMESERIES_STATS)),
                                       shares))
    result = figure(title, subtitle=subtitle, caption=caption, size=size, panels=len(groups), layout="rows")
    is_date = pd.api.types.is_datetime64_any_dtype(data[x])
    share_label = share_label or f"≥ {threshold_text(threshold, percent) if threshold is not None else ''}"
    # Set decimals reach the tooltips and the alt text too; what they write is a mean.
    mean_digits = None if digits is None else digits + takes_halves(every * (100.0 if percent else 1.0), percent)
    labels = {"share_above": share_label, **{name: stat_label(name) for name in STAT_NAMES}}
    palette = series_colors([name for name, _ in groups], data, by, color_by, colors, dimension,
                            "timeseries")[0] if by else {groups[0][0]: single_color(colors, "timeseries")}
    lines = []
    for index, (name, rows) in enumerate(groups):
        ax = result.axes[index]
        drawn = rows.assign(**{y: rows[y].where(rows[y].between(*limits))})
        lines.append((name, series_line(drawn, x, y, window, marks)))
        if marks:
            draw_summary_series(ax, drawn, x, y, palette[name], marks, shares)
        else:
            draw_series(ax, drawn, x, y, palette[name], window, raw)
        if period_mean:
            ax.axhline(rows[y].mean(), **{**reference_style(), "color": current_settings().neutral["muted"],
                                          "linestyle": (0, (3, 2.5))})
        draw_marks(ax, bands, events, name, is_date)
        draw_partial(ax, partial or {}, is_date)
        if percent:
            result.percent_axis(index)
        if mean_digits is not None:
            result.chart_digits[(index, "y", percent)] = mean_digits
        emphasise = key is not None and (key_panels is None or name in key_panels)
        result.panel_header(index, name or title, (qualifiers or {}).get(name),
                            panel_stats((drawn if clip_stats else rows)[y], stats, percent, threshold, share_label,
                                        shares, digits, every),
                            key=labels.get(key, key) if emphasise else None)
    if threshold is not None:
        result.reference(y=threshold, label=threshold_label)
    if highlight:
        result.highlight(panels=list(highlight))
    result.description = timeseries_description(lines, percent, current_settings().locale, mean_digits)
    labels = {"raw": raw_label or word("raw_values"), "threshold": threshold_legend,
              "mean": mean_label or word("rolling_mean", window=format_number(window, 0))}
    result.legend(legend_items(raw and not marks, period_mean, list(bands), labels, marks))
    return apply_options(result, "timeseries", x_title=x_title, y_title=y_title, reference=reference,
                         reference_legend=reference_legend, key_title=key_title)
