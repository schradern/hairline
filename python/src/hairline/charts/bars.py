"""Bar chart: counts or sums per category, side by side or stacked, vertical or horizontal, values at the ends."""

from __future__ import annotations

import math
import warnings
from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle

from hairline import deprecations, entities
from hairline.charts.bars_alt import bars_description
from hairline.charts.common import (
    check_columns,
    check_labels,
    check_numeric,
    check_present,
    coarse_groups,
    group_names,
    humanise,
    joined,
    labels_with_n,
    missing_cells,
    missing_notes,
    ordered_names,
    partial_caption,
    titled,
    with_caption,
    with_counts,
    without_small_categories,
)
from hairline.charts.correlation_geometry import text_color
from hairline.charts.options import Reference, apply_options
from hairline.charts.timeseries import groups_of
from hairline.drawing import measure_for
from hairline.figure import MM_PER_INCH, HairlineFigure, figure, size_settings
from hairline.fonts import families
from hairline.layout.geometry import load_font_metrics
from hairline.layout.ticking import estimated_plot_width
from hairline.marks import STATIC_ID, context_color, single_color
from hairline.numbers import (
    auto_digits,
    format_compact,
    format_number,
    is_whole,
    number_unit,
    part_text,
    places_showing,
    settled,
    snap_noise,
    word,
)
from hairline.palettes import interpolate, ramp
from hairline.settings import current_settings, role_size
from hairline.tokens import load_tokens

SCALES = ("free", "shared")
HEADERS = ("total", "n")
SHOW_N = (False, True, "column")
INSIDE = (None, "name")
# Float noise allowed above a share of 1.
SHARE_TOLERANCE = 1e-9


def bar_table(data: pd.DataFrame, category: str, value: str, by: str | None, order: Sequence[str] | None,
              sort: str, groups: list[str] | None = None,
              known: Sequence[str] | None = None) -> tuple[pd.DataFrame, list[str], list[str]]:
    """Sums per category (and group), the category order and the group order (`groups` given: the order of every
    facet; `known`: the categories of every facet, so `order` may name one this facet lacks). A cell whose values
    are all missing stays missing (no bar, label or tooltip); for sorting and percent totals it counts as zero."""
    columns = list(dict.fromkeys([category] + ([by] if by else [])))
    check_labels(data, columns, "bars")
    check_present(data, value, "bars")
    check_numeric(data, [value], "bars")
    # Nullable columns (Float64, Int64) carry pd.NA, which no sum or float() takes: missing is NaN from here on.
    data = data.assign(**{value: data[value].to_numpy(dtype=float, na_value=np.nan)})
    names = ordered_names(data[category], order or None, "bars", category, known=known)
    groups = groups if groups is not None else group_names(data[by]) if by else [""]
    table = data.groupby(columns, sort=False, observed=True)[value].sum(min_count=1).reset_index()
    table[category] = table[category].astype(str)
    # Categories left out of `order` are not drawn, and are no part of a share of the whole.
    table = table[table[category].isin(names)].reset_index(drop=True)
    if by:
        table[by] = table[by].astype(str)
    if sort == "value" and not order:
        totals = table.groupby(category, sort=False)[value].sum()
        names = sorted(names, key=lambda name: -totals[name])
    return table, names, groups


def numbered(values: pd.Series) -> bool:
    """Categories that are all numbers (years, 1, 2, …), so their order is their own (same rule in R)."""
    shown = values.dropna().astype(str)
    return len(shown) > 0 and bool(pd.to_numeric(shown, errors="coerce").notna().all())


def fold_top(table: pd.DataFrame, names: list[str], top: int | None, other: str, category: str, value: str,
             by: str | None) -> tuple[pd.DataFrame, list[str]]:
    """The `top` largest categories (by their totals) keep their order; the rest sum into one bar named `other`,
    drawn last. A category already named `other` joins the rest."""
    if top is None or len(names) <= top:
        return table, names
    totals = table.groupby(category, sort=False)[value].sum()
    ranked = sorted(names, key=lambda name: (-float(totals.get(name, 0.0)), names.index(name)))[:top]
    kept = [name for name in names if name in ranked and name != other]
    folded = table.assign(**{category: table[category].where(table[category].isin(kept), other)})
    columns = list(dict.fromkeys([category] + ([by] if by else [])))
    folded = folded.groupby(columns, sort=False)[value].sum(min_count=1).reset_index()
    return folded, kept + [other]


def check_top(top: object, scales: str, partial: Mapping | None, names: Sequence[str]) -> None:
    if top is not None and (isinstance(top, bool) or not isinstance(top, int) or top < 1):
        raise ValueError(f"hairline: bars: top must be a whole number of 1 or more; got {top!r}")
    if scales not in SCALES:
        raise ValueError(f"hairline: bars: scales {scales!r} must be one of {', '.join(SCALES)}")
    unknown = [str(name) for name in (partial or {}) if str(name) not in names]
    if unknown:
        raise ValueError(f"hairline: bars: partial names {unknown[0]!r}, which is not a category; categories: "
                         f"{', '.join(names)}")


def is_long(names: Sequence[str]) -> bool:
    rules = load_tokens()["bars"]
    return len(names) > rules["horizontal_count"] or max(len(name) for name in names) > rules["horizontal_length"]


def fits_upright(names: Sequence[str], values: Sequence[str], bars_per_slot: int, width_pt: float,
                 settings) -> bool:
    """Upright bars need every category name, and every value over its bar, to fit the room a category gets across
    the plot (the figure's width less its margins and the y labels, about as wide as the widest value), with
    `bars.label_space` x the base size between neighbours; otherwise the bars lie down."""
    rules, spacing, base, measure = load_tokens()["bars"], load_tokens()["spacing"], settings.base_size, \
        measure_for(settings)
    widest = max((measure(text, "label") for text in values), default=0.0)
    plot = width_pt - 2 * spacing["margin"] * base - widest - spacing["y_labels_plot"] * base
    slot = plot / (len(names) - 1 + 2 * rules["category_pad"])
    space = rules["label_space"] * base
    return max(measure(name, "label") for name in names) <= slot - space and widest <= slot / bars_per_slot - space


def share_base(percent: bool, normalize: bool, stacked: bool, split: bool, counted: bool) -> str | None:
    """What the bars are shares of: their category's total ("category") for stacked bars, rows counted in groups and
    `normalize`; the panel's total ("panel") where a category is one bar; or nothing (None), as shares given in a
    value column are already what `percent` writes."""
    if normalize or (percent and (stacked or counted)):
        return "category" if split else "panel"
    return None


def check_shares(rows: pd.DataFrame, options: dict, facet: str | None) -> None:
    """Shares given in a value column are drawn as they are: one per bar, and none above 1."""
    category, value = options["category"], options["value"]
    known = rows[rows[value].notna()]
    keys = list(dict.fromkeys(column for column in (facet, category, options["by"]) if column))
    counts = known.groupby(keys, sort=False, observed=True).size()
    if len(counts) and counts.max() > 1:
        name = counts.idxmax()
        name = " · ".join(map(str, name)) if isinstance(name, tuple) else name
        raise ValueError(f"hairline: bars: percent=True draws one share per bar, and '{name}' has {counts.max()} rows "
                         f"in '{value}', which would be added up; give each bar's share, e.g. "
                         f"data.groupby({keys if len(keys) > 1 else keys[0]!r}, as_index=False)[{value!r}].mean()")
    above = known[known[value] > 1 + SHARE_TOLERANCE]
    if len(above):
        row = above.iloc[0]
        raise ValueError(f"hairline: bars: percent=True draws shares from 0 to 1, and '{row[category]}' has "
                         f"{row[value]:g} in '{value}'; use normalize=True to draw amounts as shares of their total, "
                         f"or divide percentages by 100")


def warn_incomplete_shares(data: pd.DataFrame, options: dict) -> None:
    """Stacked percent bars fill up to 100 %, so given shares that add up to less (or more) are drawn larger (or
    smaller) than given, which the reader of the data should know. Counts and amounts are meant to be divided."""
    keys, value = [name for name in (options["facet"], options["category"]) if name], options["value"]
    amounts = data[value]
    if data.empty or amounts.isna().any() or amounts.max() > 1 + SHARE_TOLERANCE or (amounts % 1 == 0).all():
        return
    totals = data.groupby(keys, sort=False, observed=True)[value].sum()
    off = totals[(totals - 1).abs() > load_tokens()["bars"]["share_gap"]]
    if len(off):
        name = off.index[0]
        name = " · ".join(map(str, name)) if isinstance(name, tuple) else name
        warnings.warn(f"hairline: bars: the shares of '{name}' add up to {off.iloc[0]:.2f}, not 1; a stacked percent "
                      f"bar shows them as parts of that sum. Add the missing part as a group of its own, or use "
                      f"stacked=False to draw the shares as given", stacklevel=4)


def upright_values(table: pd.DataFrame, category: str, value: str, by: str | None, names: list[str],
                   groups: list[str], options: dict) -> list[str]:
    """The value texts upright bars would carry over their ends: every bar's, or each stack's total."""
    if not options["labels"] or (options["stacked"] and options["percent"]):
        return []
    heights = [bar_values(table, names, group, options) for group in groups]
    numbers = bar_numbers(table, category, value, by, names, groups, options)
    if options["stacked"]:
        stacks = [without_missing(list(column)) for column in zip(*heights, strict=True)]
        heights = [[settled(sum(stack), sum(map(abs, stack))) for stack in stacks]]
    return [value_text(height, options["percent"], numbers) for row in heights for height in row
            if not math.isnan(height)]


def deciding_values(table: pd.DataFrame, options: dict) -> pd.Series:
    """The values that set a panel's decimals: its own, or those of every panel where they share the value axis."""
    shared = options.get("shared_values")
    return table[options["value"]] if shared is None else shared


def bar_numbers(table: pd.DataFrame, category: str, value: str, by: str | None, names: list[str], groups: list[str],
                options: dict) -> tuple[int, tuple[float, str] | None]:
    """Decimals and unit of the values on the bars: the data's own decimals, or, from 10^9 on, one short-scale
    unit for the chart (1.2 tn, 0.8 tn) with `numbers.compact_digits` decimals. Parts of a whole are written in
    whole percent; shares given as values keep their own decimals (8.3%)."""
    if options["percent"]:
        given = deciding_values(table, options) if options["given_shares"] else []
        shares = [snap_noise(share * 100) for share in given]
        return auto_digits(shares, coarse=True), None
    heights = [height for group in groups for height in bar_values(table, names, group, {**options, "divide": None})]
    if options["stacked"]:
        heights += list(table.groupby(category)[value].sum())
    unit = number_unit(heights, current_settings().locale)
    return (load_tokens()["numbers"]["compact_digits"], unit) if unit else \
        (auto_digits(deciding_values(table, options).to_numpy(dtype=float)), None)


def is_horizontal(panels: list[dict], groups: list[str], options: dict, width: float, columns: int,
                  settings) -> bool:
    """Many or long labels (as drawn, with their n) lie down, and so do labels too wide for upright bars at this
    figure's width (shared by the panel columns); one decision for every panel of the figure."""
    if any(is_long(panel["labels"]) for panel in panels):
        return True
    per_slot = 1 if options["stacked"] else len(groups)
    return not all(fits_upright(panel["labels"], upright_values(panel["table"], options["category"], options["value"],
                                                                options["by"], panel["names"], groups, options),
                                per_slot, width / columns, settings) for panel in panels)


def bar_values(table: pd.DataFrame, names: list[str], group: str, options: dict) -> list[float]:
    """One group's bar in each category, as a share where `divide` says of what. A combination the data lacks is a
    count of zero, or, with a value column, no bar."""
    category, value, by, divide = options["category"], options["value"], options["by"], options["divide"]
    rows = table if not by else table[table[by].astype(str) == group]
    if divide:
        check_parts(table, options)
    totals = share_totals(table, names, options)
    sums = rows.groupby(category)[value].sum(min_count=1)
    absent = math.nan if options["value_given"] or by == category else 0.0
    return [float(sums.get(name, absent)) / totals[name] for name in names]


def share_totals(table: pd.DataFrame, names: list[str], options: dict) -> dict[str, float]:
    """What each category's bars are divided by."""
    if options["divide"] is None:
        return dict.fromkeys(names, 1.0)
    totals = table.groupby(options["category"])[options["value"]].sum()
    if options["divide"] == "panel":
        totals = pd.Series(float(table[options["value"]].sum()), index=names)
    check_percent_totals(totals, names)
    return {name: float(totals[name]) for name in names}


def without_missing(heights: list[float]) -> list[float]:
    """Heights for stacking and reach: a missing bar takes no room."""
    return [0.0 if math.isnan(height) else height for height in heights]


def check_parts(table: pd.DataFrame, options: dict) -> None:
    """Shares are parts of a whole: a negative part would draw below zero and push the others past 100 %, and with a
    part missing the others would fill its place."""
    category, value, by = options["category"], options["value"], options["by"]
    negative = table[table[value] < 0]
    if len(negative):
        raise ValueError(f"hairline: bars: percent needs values of zero or more; {negative.iloc[0][category]!r} has "
                         f"{negative.iloc[0][value]:g}")
    missing = table[table[value].isna()]
    if len(missing):
        row = missing.iloc[0]
        part = f", {row[by]!r}" if by and by != category else ""
        raise ValueError(f"hairline: bars: '{value}' is missing for {row[category]!r}{part}, so the shares of the "
                         f"others would be too large; fill the value in, or leave those rows out")


def check_percent_totals(totals: pd.Series, names: list[str]) -> None:
    empty = [name for name in names if not totals.get(name, 0.0) > 0]
    if empty:
        raise ValueError(f"hairline: bars: percent needs a total above zero in every category; {empty[0]!r} totals "
                         f"{totals.get(empty[0], 0.0):g}, so its shares are undefined")


def value_text(value: float, percent: bool, numbers: tuple[int, tuple[float, str] | None] = (0, None)) -> str:
    """A bar's value: a percentage, or the data's own decimals (0.12 stays 0.12, counts stay whole), in the
    chart's unit when its numbers are that large (see bar_numbers). One that would read as zero keeps the decimals
    that show it."""
    locale, (digits, unit) = current_settings().locale, numbers
    if percent:
        return part_text(value, digits, locale)
    value = snap_noise(value)
    digits = places_showing(abs(value) / (unit[0] if unit else 1.0), digits)
    return format_compact(value, digits, unit, locale)


def value_label(ax, value: float, position: tuple[float, float], horizontal: bool, percent: bool,
                gid: str = "hairline-value", numbers: tuple = (0, None)) -> None:
    """A value past its bar's end at `position`: right of it or above it, or, below zero, left of it or below it."""
    settings, side = ax.figure.hairline_figure.settings, -1 if position[0 if horizontal else 1] < 0 else 1
    gap = side * load_tokens()["bars"]["label_gap"] * role_size(settings, "label")
    ax.annotate(value_text(value, percent, numbers), xy=position, xytext=(gap, 0) if horizontal else (0, gap),
                textcoords="offset points", ha=("left" if side > 0 else "right") if horizontal else "center",
                va="center" if horizontal else "bottom" if side > 0 else "top",
                fontsize=role_size(settings, "label"), color=settings.neutral["muted"],
                fontfamily=families(settings.font), annotation_clip=False, gid=gid)


def value_reach(ax, names: list[str], low: float, high: float, texts: list[str], options: dict) -> tuple[float, float]:
    """How far the value axis goes for the labels past the bars' ends: `bars.label_headroom` beyond them, or as far
    as the widest label needs beside a lying bar before it would leave the figure."""
    rules, figure = load_tokens()["bars"], ax.figure.hairline_figure
    settings, measure = figure.settings, measure_for(figure.settings)
    reach = [low * (1 + rules["label_headroom"]), high * (1 + rules["label_headroom"])]
    if options["horizontal"] and texts:
        margin = load_tokens()["spacing"]["margin"] * settings.base_size / 2
        need = max(measure(text, "label") for text in texts) + rules["label_gap"] * role_size(settings, "label")
        # Past the largest value a label may run into half the figure's margin.
        rooms = need if low < 0 else 0.0, max(need - margin, 0.0) if high > 0 else 0.0
        plot = estimated_plot_width(figure, options["axis_names"] or names)
        if plot > sum(rooms):
            pitch = (high - low) / (plot - sum(rooms))
            reach = [min(reach[0], low - rooms[0] * pitch), max(reach[1], high + rooms[1] * pitch)]
    return reach[0], reach[1]


def segment_label(ax, value: float, centre: tuple[float, float], color: str, percent: bool,
                  numbers: tuple = (0, None)):
    """The segment's value in its middle, in ink or surface, whichever contrasts more with the fill."""
    settings = ax.figure.hairline_figure.settings
    return ax.text(*centre, value_text(value, percent, numbers), ha="center", va="center",
                   fontsize=role_size(settings, "label"), color=text_color(color, {"neutral": settings.neutral}),
                   fontfamily=families(settings.font), gid="hairline-segment")


def stacked_labels(ax, spots: list[float], base: list[float], heights: list[float], color: str, options: dict,
                   thickness: float) -> None:
    """Each segment's value inside it; the layout shows it only where the segment holds it both ways (same in R)."""
    smallest = load_tokens()["bars"]["segment_min"] * options["largest"]
    figure = ax.figure.hairline_figure
    for spot, low, height in zip(spots, base, heights, strict=True):
        if abs(height) >= smallest and height:
            middle = low + height / 2
            artist = segment_label(ax, height, (middle, spot) if options["horizontal"] else (spot, middle), color,
                                   options["percent"], options["numbers"])
            figure.inside_labels.append((figure.axes.index(ax), artist, min(low, low + height), max(low, low + height),
                                         not options["horizontal"], thickness))


def draw_bars(ax, table: pd.DataFrame, names: list[str], groups: list[str], options: dict) -> None:
    category, value, by = options["category"], options["value"], options["by"]
    rules, horizontal, stacked = load_tokens()["bars"], options["horizontal"], options["stacked"]
    positions = [len(names) - 1 - index if horizontal else index for index in range(len(names))]
    # Groups that repeat the categories only colour them: one bar per category, at its full width.
    slots = 1 if stacked or by == category else len(groups)
    single = rules["width"] / slots
    ups, downs = [0.0] * len(names), [0.0] * len(names)
    edge = {"edgecolor": current_settings().neutral["surface"], "linewidth": rules["gap_pt"] / 2} if stacked else \
        {"linewidth": 0}
    options = {**options, "largest": max_total(table, category, value, by, names, groups, options),
               "numbers": bar_numbers(table, category, value, by, names, groups, options)}
    ends, texts, present = [0.0], [], [False] * len(names)
    for index, group in enumerate(groups):
        heights = bar_values(table, names, group, options)
        step = (slots - 1) / 2 - index if horizontal else index - (slots - 1) / 2
        offset = 0.0 if slots == 1 else step * single
        color = options["palette"][group] if by else options["color"]
        where = [position + offset for position in positions]
        draw = ax.barh if horizontal else ax.bar
        base = [up if height >= 0 else down for up, down, height in zip(ups, downs, heights, strict=True)] \
            if stacked else [0.0] * len(names)
        container = draw(where, heights, single * 0.92, base, color=color,
                         label=options["series"][group] if by else "_nolegend_", **edge)
        lighten_partial(container, names, options["partial"])
        recede(container, names, options["context"])
        ends += without_missing(heights)
        present = [shown or not math.isnan(height) for shown, height in zip(present, heights, strict=True)]
        if stacked and options["labels"]:
            stacked_labels(ax, where, base, heights, color, options, single * 0.92)
        elif options["labels"]:
            for spot, height in zip(where, heights, strict=True):
                if not math.isnan(height):
                    texts.append(value_text(height, options["percent"], options["numbers"]))
                    value_label(ax, height, (height, spot) if horizontal else (spot, height), horizontal,
                                options["percent"], numbers=options["numbers"])
        ups = [up + max(height, 0.0) for up, height in zip(ups, without_missing(heights), strict=True)]
        downs = [down + min(height, 0.0) for down, height in zip(downs, without_missing(heights), strict=True)]
    if stacked and options["labels"] and not options["percent"]:
        shown = [index for index, value in enumerate(present) if value]
        stacked_totals(ax, [positions[index] for index in shown], [ups[index] for index in shown],
                       [downs[index] for index in shown], horizontal, options["numbers"])
        texts = [value_text(settled(ups[index] + downs[index], ups[index] - downs[index]), False, options["numbers"])
                 for index in shown]
    if options["labels"] and not (stacked and options["percent"]):
        low, high = value_reach(ax, names, min(downs if stacked else ends), max(ups if stacked else ends), texts,
                                options)
        if options["percent"] and not options["value_given"]:
            # Shares of a whole end at 100 %; a label past it may run into the margin.
            high = min(high, max(1.0, *ends))
        ax.update_datalim([(value, positions[0]) if horizontal else (positions[0], value) for value in (low, high)])


def lighten_partial(container, names: list[str], partial: Sequence[str]) -> None:
    """Bars of incomplete periods (two months of a year) are drawn lighter, so they are not read as a drop."""
    opacity = load_tokens()["partial"]["opacity"]
    for patch, name in zip(container.patches, names, strict=True):
        if name in partial:
            patch.set_alpha(opacity)


def recede(container, names: list[str], context: Sequence[str]) -> None:
    """Categories named as context (an exclusive "none" answer) are drawn in the context grey, outside the ranking's
    colour."""
    for patch, name in zip(container.patches, names, strict=True):
        if name in context:
            patch.set_facecolor(context_color())


def stacked_totals(ax, positions: list[float], ups: list[float], downs: list[float], horizontal: bool,
                   numbers: tuple) -> None:
    """The signed total at the end of the stack: past the positive segments, or the negative ones if none is
    positive. Negative segments stack below zero, positive ones above."""
    for spot, up, down in zip(positions, ups, downs, strict=True):
        end = up if up > 0 else down
        value_label(ax, settled(up + down, up - down), (end, spot) if horizontal else (spot, end), horizontal, False,
                    "hairline-total", numbers)


def max_total(table: pd.DataFrame, category: str, value: str, by: str | None, names: list[str], groups: list[str],
              options: dict) -> float:
    if options["percent"]:
        return 1.0
    if options["stacked"]:
        parts = [table[value].clip(lower=0), -table[value].clip(upper=0)]
        return max(float(part.groupby(table[category]).sum().max()) for part in parts)
    return float(table[value].abs().max())


def category_n(table: pd.DataFrame, category: str, value: str, names: list[str]) -> dict[str, float]:
    """Each category's total across the groups: the n a share chart would otherwise lose."""
    totals = table.groupby(category, sort=False)[value].sum()
    return {name: float(totals.get(name, 0.0)) for name in names}


def bar_sharing(scales: str, horizontal: bool) -> tuple[bool, bool]:
    """Facets share the value axis when `scales` is shared; the category axis is each panel's own."""
    shared = scales == "shared"
    return (shared, False) if horizontal else (False, shared)


def facet_panels(frames: list[tuple[str, pd.DataFrame]], options: dict, order: Sequence[str] | None, sort: str,
                 groups: list[str]) -> list[dict]:
    """Per facet: its table (the smallest categories folded into `other`), category order and n per category."""
    category, value, by = options["category"], options["value"], options["by"]
    panels = []
    known = group_names(pd.concat([rows[category] for _, rows in frames]))
    for name, rows in frames:
        table, names, _ = bar_table(rows, category, value, by, order, sort, groups, known)
        if not names:
            raise ValueError(f"hairline: bars: order leaves no '{category}' to draw in the panel {name!r}; name one "
                             f"of its own ({', '.join(group_names(rows[category]))}) or leave its rows out")
        if options["given_shares"]:
            check_shares(rows[rows[category].astype(str).isin(names)], options, None)
        cells = missing_in(rows[rows[category].astype(str).isin(names)], name, options)
        table, names = fold_top(table, names, options["top"], options["other"], category, value, by)
        if sort == "value":
            # An answer outside the ranking (an exclusive "none") goes last.
            names = [name for name in names if name not in options["context"]] + \
                [name for name in names if name in options["context"]]
        panels.append({"name": name, "table": table, "names": names, "missing": cells,
                       "n": category_n(table, category, value, names), "total": float(table[value].sum())})
    return panels


def missing_in(rows: pd.DataFrame, facet: str, options: dict) -> list[tuple[str, int, int]]:
    """Each bar's (or stack's) name with its missing values and rows, for the caption."""
    if not options["value_given"]:
        return []
    keys = [rows[options["category"]]] + ([rows[options["by"]]] if options["by"] and not options["stacked"] else [])
    return missing_cells(rows[options["value"]], [pd.Series(facet, index=rows.index), *keys] if facet else keys)


def respondent_shares(data: pd.DataFrame, category: str, facet: str | None,
                      respondents: str) -> tuple[pd.DataFrame, dict[str, int]]:
    """Multiple choice: each respondent once per answer, as a share of the respondents of the panel (not of the
    answers, which add up to more than 100 %); and the respondents per panel."""
    check_columns(data, [respondents])
    keys = [column for column in (facet, category) if column]
    check_labels(data, keys, "bars")
    distinct = data.dropna(subset=[respondents]).drop_duplicates(subset=[respondents, *keys])
    labels = distinct[facet].astype(str) if facet else pd.Series([""] * len(distinct), index=distinct.index)
    totals = distinct.groupby(labels, sort=False)[respondents].nunique()
    shares = distinct.groupby(keys, sort=False).size().reset_index(name="_answers")
    panels = shares[facet].astype(str) if facet else pd.Series([""] * len(shares), index=shares.index)
    shares["_share"] = shares["_answers"] / panels.map(totals).to_numpy(dtype=float)
    return shares, {str(name): int(count) for name, count in totals.items()}


def answers_n(panels: list[dict], shares: pd.DataFrame, category: str, facet: str | None) -> None:
    """The respondents behind each bar of a multiple-choice chart, as its n: the bars hold their shares."""
    for panel in panels:
        rows = shares if facet is None else shares[shares[facet].astype(str) == panel["name"]]
        found = rows.groupby(rows[category].astype(str))["_answers"].sum()
        # Bars folded into `other` add up answers, so a respondent may count twice in them.
        panel["n"] = {name: float(found.get(name, found[~found.index.isin(panel["names"])].sum()))
                      for name in panel["names"]}


def names_with_n(panels: list[dict], explicit: bool, value: str, locale: str) -> None:
    """Each category's label with its n. Amounts that are no counts (rates, costs in cents) have no n: `normalize`
    leaves it out, and `show_n` is refused."""
    counts = [count for panel in panels for count in panel["n"].values()]
    if is_whole(np.asarray(counts)):
        for panel in panels:
            panel["labels"] = labels_with_n(panel["names"], panel["n"], locale)
    elif explicit:
        raise ValueError(f"hairline: bars: show_n writes counts, and '{value}' holds amounts that are none "
                         f"({next(count for count in counts if count != round(count)):g}); leave show_n out")


def check_survey_options(show_n: object, header: str, inside: str | None, context: Sequence[str],
                         respondents: str | None, options: dict) -> None:
    if show_n not in SHOW_N:
        raise ValueError(f"hairline: bars: show_n {show_n!r} must be True, False or 'column'")
    if header not in HEADERS:
        raise ValueError(f"hairline: bars: header {header!r} must be one of {', '.join(HEADERS)}")
    if inside not in INSIDE:
        raise ValueError(f"hairline: bars: inside {inside!r} must be 'name' or None")
    if inside and not (options["by"] and options["stacked"]):
        raise ValueError("hairline: bars: inside='name' writes the names of stacked groups; give by= and stacked=True")
    if context and options["by"]:
        raise ValueError("hairline: bars: context greys categories of a single series; with by=, use colors=")
    if respondents and (options["by"] or options["percent"] or options["value_given"]):
        raise ValueError("hairline: bars: respondents counts one answer per row; leave out value, by, percent "
                         "and normalize")


def bars(data: pd.DataFrame, category: str, value: str | None = None, by: str | None = None, *,
         title: str | None = None, subtitle: str | None = None, caption: str | None = None, stacked: bool = False,
         percent: bool = False, horizontal: bool | None = None, sort: str | None = None,
         order: Sequence[str] | None = None, labels: bool = True, colors: Mapping[str, str] | None = None,
         size: str = "onehalf", facet: str | None = None, scales: str = "free", columns: int | None = None,
         panel_columns: int | None = None,
         top: int | None = None, other: str | None = None, partial: Mapping[str, str] | None = None,
         show_n: bool | str = False, normalize: bool = False, color_by: str | None = None,
         dimension: str | None = None, context: Sequence[str] | None = None, header: str = "total",
         inside: str | None = None, respondents: str | None = None, min_n: int | None = None,
         x_title: str | None = None, y_title: str | None = None, reference: Reference = None,
         reference_legend: bool = False, highlight: Sequence[str] | str | None = None,
         key_title: str | None = None) -> HairlineFigure:
    """Bars per category; without `value` rows are counted. Long or many labels, or labels too wide for upright
    bars at the figure's width, turn the bars horizontal; single series are sorted by value unless `order` or
    `sort="given"` says otherwise.

    `percent` writes the bars as percentages. Rows that are counted, and stacked bars, become shares: of each category's
    total with `by`, else of the panel's total. Values given for bars alone or side by side are taken as shares
    already (0.083 reads 8.3%), one row per bar. `normalize` divides given values too: shares of each category's total
    with `by`, else of the panel's total, with the n kept in the labels.

    `facet` draws one panel per value of that column, each with its own value axis (`scales="free"`) or one shared
    axis, in `columns` columns, the facet's name and total in its panel header. `top` keeps the n largest
    categories per panel and folds the rest into one bar named `other` (the locale's "Other"). `partial` names
    incomplete periods and what they hold ({"2021": "2 months"}): their bars are drawn lighter and the caption
    says so. `show_n` writes each category's n after its label. The caption names bars whose values are missing, and
    those that add up only some of their rows. `color_by` colours the groups of `by` by a coarser column, with
    that column's values in the legend; `dimension` keeps their colours off the slots another dimension holds.

    For surveys: `respondents` names the respondent column of multiple-choice answers (one row per answer): each
    respondent counts once per answer, as a share of the panel's respondents, and the caption says several answers
    were possible. `context` names categories drawn in the context grey (an exclusive "none" answer), last when
    sorted by value. `header="n"` puts each facet's n in its header instead of its total. `show_n="column"`
    writes each bar's n in a column right of the panel. `inside="name"` writes each stacked segment's name and
    value inside it, in greys by position, so rows may hold different answers and no legend is needed.

    Shared with the other charts: `min_n` leaves out categories with fewer rows and names them in the caption;
    `x_title` and `y_title` title the axes; `reference` draws lines on the value axis (0.9, (0.9, "Target") or
    {"Target": 0.9}), and `reference_legend` names its label in the legend row instead of at the line; `highlight`
    keeps these groups of `by` in colour; `key_title` titles the legend row.

    `columns` is the old name of `panel_columns`; it still works until hairline 0.7, with a warning.

    Example::

        stays = pd.DataFrame({"ward": ["ICU", "ICU", "Ward", "Ward"], "sex": ["Female", "Male"] * 2,
                              "patients": [12, 18, 41, 37]})
        hl.bars(stays, "ward", "patients", by="sex", stacked=True)
    """
    columns = deprecations.renamed("bars", "columns", "panel_columns", columns, panel_columns)
    check_columns(data, [category, value, by, facet, color_by, respondents])
    if not isinstance(labels, bool):
        raise ValueError(f"hairline: bars: labels must be True or False (the values at the bars); got "
                         f"{type(labels).__name__}. To rename categories, recode their column first: "
                         f"data['{category}'].replace({{'old': 'new'}})")
    value_given = value is not None
    context = [str(name) for name in (context or ())]
    respondent_n: dict[str, int] = {}
    if respondents is not None:
        if value_given or by or percent or normalize:
            check_survey_options(show_n, header, inside, context, respondents,
                                 {"by": by, "stacked": stacked, "percent": percent or normalize,
                                  "value_given": value_given})
        data, respondent_n = respondent_shares(data, category, facet, respondents)
        value = "_share"
    data, small = without_small_categories(data, category, min_n, "bars")
    data, value = with_counts(data, value)
    stacked = stacked and by is not None
    counted = not value_given and respondents is None
    divide = share_base(percent, normalize, stacked, by is not None and by != category, counted)
    given_shares = percent and value_given and divide is None
    if percent and value_given and not normalize and divide == "category":
        warn_incomplete_shares(data, {"facet": facet, "category": category, "value": value})
    explicit_n, show_n = bool(show_n), "column" if show_n == "column" else bool(show_n or normalize)
    if (sort or "value") not in ("value", "given"):
        raise ValueError(f"hairline: bars: sort {sort!r} must be 'value' or 'given'")
    if color_by is not None and by is None:
        raise ValueError("hairline: bars: color_by needs by=, the groups it colours")
    if sort is None and order is None and numbered(data[category]):
        # Years and other numbered categories keep their own order, lowest first, as on any axis.
        order = sorted(data[category].dropna().astype(str).unique(), key=float)
    sort = sort or ("given" if by and not stacked else "value")
    check_labels(data, [column for column in (by, facet) if column], "bars")
    groups = group_names(data[by]) if by else [""]
    frames = groups_of(data, facet, None, "bars")
    locale = current_settings().locale
    options = {"category": category, "value": value, "by": by, "stacked": stacked,
               "percent": percent or normalize or respondents is not None, "divide": divide,
               "given_shares": given_shares, "labels": labels, "top": top,
               "other": other or word("other", locale), "partial": [], "context": context, "inside": inside,
               "header": header, "value_given": value_given, "respondent_n": respondent_n}
    check_survey_options(show_n, header, inside, context, None, options)
    panels = facet_panels(frames, options, order, sort, groups)
    if respondents is not None:
        answers_n(panels, data, category, facet)
    every_name = list(dict.fromkeys(name for panel in panels for name in panel["names"]))
    check_top(top, scales, partial, every_name)
    unknown = [name for name in context if name not in every_name]
    if unknown:
        raise ValueError(f"hairline: bars: context names {unknown[0]!r}, which is not a category; categories: "
                         f"{', '.join(every_name)}")
    options["partial"] = [str(name) for name in (partial or {})]
    options["shared_values"] = pd.concat([panel["table"][value] for panel in panels]) \
        if facet and scales == "shared" else None
    coarse = coarse_groups(data, by, color_by, "bars") if color_by else None
    series = {group: coarse[group] if coarse else group for group in groups}
    width_mm, _, settings = size_settings(size, None, None)
    width = width_mm / MM_PER_INCH * 72
    columns = columns or (min(len(panels), 2) if facet else 1)
    for panel in panels:
        panel["labels"] = panel["names"]
    if show_n:
        names_with_n(panels, explicit_n, value, locale)
    if show_n == "column":
        for panel in panels:
            panel["labels"] = panel["names"]
    if (show_n == "column" or inside) and horizontal is False:
        raise ValueError("hairline: bars: show_n='column' and inside='name' need horizontal bars")
    if show_n == "column" or inside:
        horizontal = True
    if horizontal is None:
        horizontal = is_horizontal(panels, groups, options, width, columns, settings)
        # Titles name what an axis shows, so bars hairline turns take their titles along.
        x_title, y_title = (y_title, x_title) if horizontal else (x_title, y_title)
    options["show_n"] = show_n
    sharex, sharey = bar_sharing(scales, horizontal) if facet else (False, False)
    split = [category, by] if by and by != category else [category]
    result = figure(title or titled("by", value=humanise(value), group=joined(split)), subtitle=subtitle,
                    caption=with_caption(caption, partial_caption(partial, locale),
                                         word("several_answers", locale) if respondents else None, small,
                                         missing_notes([cell for panel in panels for cell in panel["missing"]],
                                                       locale)),
                    size=size, panels=len(panels),
                    layout="grid" if facet else "rows", columns=columns, sharex=sharex, sharey=sharey)
    with entities.chart(list(dict.fromkeys(series.values())) if by else [], colors if by else None,
                        dimension) as palette:
        options.update(palette={group: palette[series[group]] for group in groups} if by else {}, series=series,
                       color=None if by else single_color(colors, "bars"),
                       horizontal=horizontal)
        for index, panel in enumerate(panels):
            draw_panel(result, index, panel, groups, options, facet, locale)
    if options["labels"] and horizontal and not options["stacked"] and not inside:
        result.min_plot = max(result.min_plot or 0.0, side_by_side_room(panels, groups, columns, settings))
    if inside:
        result.legend([])
    elif by:
        result.legend()
    result.description = bars_description(
        panels, groups, options, facet is not None,
        lambda panel: bar_numbers(panel["table"], category, value, by, panel["names"], groups, options),
        value_text, locale)
    return apply_options(result, "bars", names=list(dict.fromkeys(series.values())) if by else [], x_title=x_title,
                         y_title=y_title, reference=reference, reference_legend=reference_legend,
                         reference_axis="x" if horizontal else "y", highlight=highlight, key_title=key_title)


def side_by_side_room(panels: list[dict], groups: list[str], columns: int, settings) -> float:
    """The least plot height, in base sizes, at which the values beside horizontal bars side by side stand apart:
    each bar as tall as its value's cap height and descender with `ticks.label_rows_gap` between neighbours, as the y
    labels keep (same rule in R). One bar per row needs nothing more than its row's label."""
    if len(groups) < 2:
        return 0.0
    tokens, metrics = load_tokens(), load_font_metrics()
    pitch = role_size(settings, "label") * (metrics.cap_height + metrics.descender + tokens["ticks"]["label_rows_gap"])
    bar = tokens["bars"]["width"] / len(groups)
    span = max(len(panel["names"]) for panel in panels) - 1 + 2 * tokens["bars"]["category_pad"]
    rows = math.ceil(len(panels) / columns)
    return pitch * span / bar * rows / settings.base_size


def draw_panel(result: HairlineFigure, index: int, panel: dict, groups: list[str], options: dict, facet: str | None,
               locale: str) -> None:
    ax, names, horizontal = result.axes[index], panel["names"], options["horizontal"]
    labels = panel["labels"]
    if options["show_n"] == "column":
        result.numbers_column(index, [(len(names) - 1 - position, "n", format_number(panel["n"][name], 0, locale))
                                      for position, name in enumerate(names)])
    if options["inside"]:
        draw_named(result, index, panel, options)
    else:
        draw_bars(ax, panel["table"], names, groups, {**options, "axis_names": labels})
        digits, unit = bar_numbers(panel["table"], options["category"], options["value"], options["by"], names, groups,
                                   options)
        if unit is None:
            result.chart_digits[(index, "x" if horizontal else "y", options["percent"])] = digits
    result.categories(index, list(reversed(labels)) if horizontal else labels, "y" if horizontal else "x")
    pad = load_tokens()["bars"]["category_pad"]
    (ax.set_ylim if horizontal else ax.set_xlim)(-pad, len(names) - 1 + pad)
    if options["percent"]:
        result.percent_axis(index, "x" if horizontal else "y")
    elif is_whole(panel["table"][options["value"]].dropna().to_numpy()):
        result.whole_axes.add((index, "x" if horizontal else "y"))
    if facet:
        result.panel_header(index, panel["name"], stats=header_stats(panel, options, locale))


def header_stats(panel: dict, options: dict, locale: str) -> list[tuple[str, str]]:
    """A facet's total, or its n: the respondents of a multiple-choice panel, else its total count. Shares given as
    values have neither."""
    if options["given_shares"]:
        return []
    if options["header"] == "n" or options["respondent_n"]:
        count = options["respondent_n"].get(panel["name"], panel["total"])
        return [("n", format_number(count, 0, locale))]
    total = settled(panel["total"], float(panel["table"][options["value"]].abs().sum()))
    digits = places_showing(total, auto_digits(deciding_values(panel["table"], options)))
    return [(word("total", locale), format_number(total, digits, locale))]


def named_colors(count: int) -> list[str]:
    """Greys from dark to light, one per position in a row, the near-white step left out."""
    return list(reversed(interpolate(ramp("greys"), count + 1)))[:count]


def draw_named(result: HairlineFigure, index: int, panel: dict, options: dict) -> None:
    """Stacked rows whose groups differ per row, each segment named inside where it fits, in greys by position
    (first answer darkest), each a tooltip target; no legend is needed."""
    ax, category, value, by = result.axes[index], options["category"], options["value"], options["by"]
    rules, settings, names, table = load_tokens()["bars"], result.settings, panel["names"], panel["table"]
    half = rules["width"] * 0.92 / 2
    if options["divide"]:
        check_parts(table, options)
    rows = {name: table[table[category] == name] for name in names}
    colors = named_colors(max(len(found) for found in rows.values()))
    digits = 0 if options["percent"] else auto_digits(deciding_values(table, options))
    for position, name in enumerate(names):
        y, start, found = len(names) - 1 - position, 0.0, rows[name]
        total = float(found[value].sum())
        for slot, (group, amount) in enumerate(zip(found[by].astype(str), found[value].astype(float), strict=True)):
            if not amount > 0:
                continue
            width = amount / total if options["divide"] else amount
            color, shown = colors[slot], value_text(width, options["percent"], (digits, None))
            ax.add_patch(Rectangle((start, y - half), width, 2 * half, facecolor=color,
                                   edgecolor=settings.neutral["surface"], linewidth=rules["gap_pt"] / 2))
            artist = ax.text(start + width / 2, y, f"{group} {shown}", ha="center", va="center",
                             fontsize=role_size(settings, "label"), fontfamily=families(settings.font),
                             color=text_color(color, {"neutral": settings.neutral}), gid=STATIC_ID)
            result.inside_labels.append((index, artist, start, start + width))
            result.hover(index, group, color, (start, y - half, start + width, y + half), f"{group}: {name}, {shown}")
            start += width

