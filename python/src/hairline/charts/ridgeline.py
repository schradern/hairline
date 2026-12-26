"""Ridgeline plot: one density ridge per group on a shared x-axis, overlapping the row above, medians marked."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from hairline import deprecations
from hairline.charts.common import (
    check_columns,
    check_digits,
    check_numeric,
    check_present,
    clip_caption,
    clip_limits,
    drop_small,
    groups_with_values,
    humanise,
    joined,
    labels_with_n,
    series_colors,
    titled,
    warn_percent,
    with_caption,
    within,
)
from hairline.charts.comparisons import section_comparisons
from hairline.charts.distribution_alt import distribution_description, facet_named
from hairline.charts.options import Reference, apply_options, legend_references, references, sorted_groups
from hairline.charts.ridgeline_drawing import draw_ridges, mean_floor, mean_plot_height
from hairline.charts.summaries import (
    CENTRES,
    STAT_NAMES,
    as_names,
    check_summary,
    measure_numbers,
    stat_pairs,
    summary_legend,
)
from hairline.charts.timeseries import groups_of
from hairline.charts.tips import pairs_tip, tip_measures
from hairline.figure import HairlineFigure, figure
from hairline.layout.geometry import load_font_metrics
from hairline.numbers import format_number
from hairline.settings import current_settings
from hairline.stats.density import density
from hairline.tokens import load_tokens

WHY = "A ridge shows its own spread; raincloud() and spread() draw intervals"


def panel_groups(rows_of: dict, names: list[str], value: str, facet: str | None, panel: str | None) -> list:
    """Each group's values in one panel (all of them without a facet); a group absent here has none."""
    def values_in(rows: pd.DataFrame) -> np.ndarray:
        rows = rows if panel is None else rows[rows[facet].astype(str) == panel]
        return rows[value].dropna().astype(float).to_numpy()
    return [(name, values_in(rows_of[name])) for name in names]


def label_room(reference: Reference) -> float:
    """The share of the plot height a reference label hangs into from the top (its gap, cap height and gap at the
    caption size), on the least plot height, so the top ridge stays clear of it; 0 without labels."""
    if not any(label for _, label in references(reference, "ridgeline")):
        return 0.0
    tokens = load_tokens()
    label = tokens["type"]["roles"]["caption"]["factor"] * (2 * tokens["reference"]["label_gap"]
                                                            + load_font_metrics().cap_height)
    return label / tokens["spacing"]["min_plot_height"]


def frame_panel(result: HairlineFigure, index: int, panel: str | None, labels: list[str], statistics: list,
                show_n: bool, percent: bool, room: float) -> None:
    """A panel's group rows, its header with the n of the values counted (a facet's panel) and its value axis, with
    `room` (a share of it) above the top ridge for reference labels."""
    rules = load_tokens()["ridgeline"]
    result.categories(index, list(reversed(labels)), "y")
    result.axes[index].set_ylim(0, (len(labels) + rules["overlap"] + rules["headroom"]) / (1 - room))
    if panel is not None:
        total = sum(len(values) for _, values in statistics)
        stats = [("n", format_number(total, 0, current_settings().locale))] if show_n else ()
        result.panel_header(index, panel, stats=stats)
    if percent:
        result.percent_axis(index, "x")


def ridge_rows(panels: list[list], measures: Sequence[str], every: np.ndarray, percent: bool, compare: str | None,
               marks: Sequence[str], locale: str, digits: int | None) -> tuple[list[dict], dict, str | None]:
    """Every ridge's measures as key-number pairs and, with `compare`, its Δ and p against the reference or the
    ridge above, within its panel; the values by row key; and the caption note naming the test."""
    numbers = measure_numbers(every, percent, digits)
    rows = [{"name": f"{index}\x1f{name}", "section": index, "count": len(groups), "position": position,
             "pairs": stat_pairs(values, measures, numbers, locale=locale) if len(values) else []}
            for index, groups in enumerate(panels) for position, (name, values) in enumerate(groups)]
    values = {f"{index}\x1f{name}": data for index, groups in enumerate(panels) for name, data in groups}
    note = section_comparisons(rows, values, compare, marks, numbers, "ridgeline",
                               {key: key.split("\x1f", 1)[1] for key in values})
    return rows, values, note


def ridge_numbers(panels: list[list], stats: Sequence[str], every: np.ndarray, percent: bool, compare: str | None,
                  marks: Sequence[str], locale: str,
                  digits: int | None = None) -> tuple[list[list[tuple[float, str, str]]], str | None]:
    """Each panel's numbers column: every ridge's measures and, with `compare`, its Δ and p, at its baseline (a
    group without values in a panel has none); and the caption note naming the test."""
    rows, values, note = ridge_rows(panels, stats, every, percent, compare, marks, locale, digits)
    columns = [[(float(row["count"] - 1 - row["position"]), label, text) for row in rows
                if row["section"] == index and len(values[row["name"]]) for label, text in row["pairs"]]
               for index in range(len(panels))]
    return columns, note


def ridge_tips(panels: list[list], stats: Sequence[str], every: np.ndarray, percent: bool, compare: str | None,
               marks: Sequence[str], locale: str, digits: int | None = None) -> list[dict[str, str]]:
    """Each panel's ridge tooltips by group: the marks it draws and the numbers beside it, its n, and its Δ and p
    with `compare`, in the numbers column's digits; a group without values in a panel has none."""
    rows, values, _ = ridge_rows(panels, tip_measures(marks, stats), every, percent, compare, marks, locale, digits)
    return [{row["name"].split("\x1f", 1)[1]: pairs_tip(row["name"].split("\x1f", 1)[1], row["pairs"])
             for row in rows if row["section"] == index and len(values[row["name"]])} for index in range(len(panels))]


def ridgeline(data: pd.DataFrame, group: str, value: str, *, title: str | None = None, subtitle: str | None = None,
              caption: str | None = None, order: Sequence[str] | None = None, medians: bool = True,
              colors: Mapping[str, str] | None = None, size: str = "onehalf", show_n: bool | None = None,
              min_n: int | None = None, clip: float | tuple[float | None, float | None] | None = None,
              clip_stats: bool = False, color_by: str | None = None,
              dimension: str | None = None, sort: str | None = None, percent: bool = False,
              x_title: str | None = None, reference: Reference = None, reference_legend: bool = False,
              highlight: Sequence[str] | str | None = None, key_title: str | None = None, facet: str | None = None,
              columns: int | None = None, panel_columns: int | None = None, summary: str | Sequence[str] | None = None,
              stats: str | Sequence[str] = (), compare: str | None = None,
              digits: int | None = None) -> HairlineFigure:
    """Distributions per group as overlapping ridges, the first group on top; all ridges share one height scale.
    `show_n` writes each group's n after its name; `min_n`, `clip`, `color_by` and `dimension` work as in `spread()`:
    groups too small are named in the caption, and so are the values clipped off. Shared with the other charts: `sort`
    ("median", "mean", "n"), `percent`, `x_title`, `reference` (lines on the value axis; `reference_legend` names the
    label in the legend row), `highlight` (groups kept in colour), `key_title` and `facet` (one panel per value, in
    `columns` columns, on shared axes and one height scale; with `show_n` each panel's n in its header).

    `summary` chooses the marks on each ridge: "median" (a line up to the ridge) and "mean" (an open diamond on
    its outline); by default the median, or nothing with `medians=False`. A summary you give is named in the
    legend. A ridge shows its own spread, so intervals belong to raincloud() or spread(). `stats` writes measures
    beside each ridge, in a column right of the plot: any of "median", "mean", "iqr", "range", "sd", "ci", "n".
    `compare` adds each ridge's difference against one group or the ridge above ("adjacent"), with its 95 % CI and
    p, to that column (within each panel); the caption names the test, which follows the centre as in spread().

    `digits` sets the decimals of every number written, tooltips included; by default the values' size and spread
    decide.

    `columns` is the old name of `panel_columns`; it still works until hairline 0.7, with a warning. Without
    `show_n`, it warns that from 0.7 the n is written by default.

    Example::

        stays = pd.DataFrame({"unit": ["A"] * 8 + ["B"] * 8,
                              "days": [2, 3, 3, 4, 5, 6, 8, 12, 4, 5, 6, 7, 8, 9, 13, 15]})
        hl.ridgeline(stays, "unit", "days", show_n=True)
    """
    check_digits(digits, "ridgeline")
    columns = deprecations.renamed("ridgeline", "columns", "panel_columns", columns, panel_columns)
    show_n = deprecations.default_show_n("ridgeline", show_n)
    check_columns(data, [group, value, color_by, facet])
    check_present(data, value, "ridgeline")
    check_numeric(data, [value], "ridgeline")
    if percent:
        warn_percent(data, [value], "ridgeline")
    marks = (("median",) if medians else ()) if summary is None else check_summary(summary, "ridgeline", CENTRES, WHY)
    stats = as_names(stats, "ridgeline", "stats", STAT_NAMES)
    locale = current_settings().locale
    rules = load_tokens()["ridgeline"]
    framed = groups_of(data, group, order, "ridgeline")
    groups = [(name, rows[value].dropna().astype(float).to_numpy()) for name, rows in framed]
    groups, empty_groups = groups_with_values(groups, "ridgeline", value)
    groups, small = drop_small(groups, min_n, "ridgeline", locale)
    groups = sorted_groups(groups, sort, "ridgeline")
    names = [name for name, _ in groups]
    every = np.concatenate([values for _, values in groups])
    limits = clip_limits(every, clip, "ridgeline")
    panels = [panel for panel, _ in groups_of(data, facet, None, "ridgeline")] if facet else [None]
    rows_of = dict(framed)
    counted = [panel_groups(rows_of, names, value, facet, panel) for panel in panels]
    drawn = [[(name, within(values, limits)) for name, values in here] for here in counted]
    curves = [[density(values) for _, values in here] for here in drawn]
    peak = max((max(curve[1]) for here in curves for curve in here if curve), default=1.0)
    scale = (1 + rules["overlap"]) / peak
    statistics = drawn if clip_stats else counted
    numbers, compared = ridge_numbers(statistics, stats, every, percent, compare, marks, locale, digits)
    tips = ridge_tips(statistics, stats, every, percent, compare, marks, locale, digits)
    # Labels named in the legend row take no room above the ridges.
    drawn_references = legend_references(reference, reference_legend, "ridgeline")[0]
    clipped = clip_caption(every, limits, clip, clip_stats, locale, percent)
    notes = [empty_groups, small, clipped, compared]
    result = figure(title or titled("by", value=humanise(value), group=joined([group])), subtitle=subtitle,
                    caption=with_caption(caption, *notes), size=size, panels=len(panels),
                    layout="grid" if facet else "rows", columns=columns or (min(len(panels), 2) if facet else 1))
    # Colours follow the groups' own order, not the sort: a diagnosis keeps its colour however the ridges run.
    unsorted = [name for name, _ in framed if name in set(names)]
    palette, coarse = series_colors(unsorted, data, group, color_by, colors, dimension, "ridgeline", highlight,
                                    named=True)
    labels = labels_with_n(names, {name: len(values) for name, values in groups}, locale) \
        if show_n and not facet else names
    top = (len(labels) + rules["overlap"] + rules["headroom"]) / (1 - label_room(drawn_references))
    lifts = []
    for index, panel in enumerate(panels):
        ridges = draw_ridges(result.axes[index], drawn[index], curves[index], scale, marks, palette,
                             statistics[index], mean_floor(top))
        bottom = ridges.get(drawn[index][-1][0], {"marks": []})["marks"]
        lifts += [mark["diamond"][1] for mark in bottom if "diamond" in mark]
        for name, ridge in ridges.items():
            tip = [{"at": ridge["at"], "text": tips[index][name]}] if name in tips[index] else []
            result.target(index, name, palette[name], ridge["marks"], tip)
        frame_panel(result, index, panel, labels, statistics[index], show_n, percent, label_room(drawn_references))
        if numbers[index]:
            result.numbers_column(index, numbers[index])
    result.description = distribution_description("kind_ridgeline", facet_named(list(zip(panels, statistics,
                                                                                         strict=True))),
                                                  marks, every, percent, locale, digits)
    # A mean diamond on a flat bottom ridge would reach below the panel on a short plot: the plot grows instead.
    result.min_plot = mean_plot_height(lifts, top, math.ceil(len(panels) / result.columns))
    legend = [("square", color, label) for label, color in
              dict.fromkeys((coarse[name], palette[name]) for name in names)] if color_by else []
    legend += summary_legend(marks, "tick", current_settings().neutral["ink"], locale) if summary is not None else []
    if legend:
        result.legend(legend)
    return apply_options(result, "ridgeline", names=names, x_title=x_title or humanise(value), reference=reference,
                         reference_legend=reference_legend, reference_axis="x", key_title=key_title)
