"""Raincloud: per group a half density, the box (IQR and median) and the points, with
"n = …" under the group names and comparison brackets stacked without overlap."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd
from matplotlib.patches import Polygon, Rectangle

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
    series_colors,
    titled,
    warn_percent,
    with_caption,
)
from hairline.charts.distribution_alt import distribution_description, facet_named
from hairline.charts.options import Reference, apply_options, sorted_groups
from hairline.charts.raincloud_numbers import check_raincloud_stats, compare_rows, group_tips, stat_rows
from hairline.charts.spread_geometry import DIAMOND, OPEN_EDGE
from hairline.charts.summaries import (
    BARS,
    check_summary,
    interval_of,
    summary_legend,
    summary_values,
)
from hairline.charts.timeseries import groups_of
from hairline.figure import HairlineFigure, figure
from hairline.fonts import families
from hairline.layout.geometry import load_font_metrics
from hairline.marks import FIXED_ID, STATIC_ID
from hairline.numbers import format_number, format_p, word
from hairline.settings import current_settings, role_size
from hairline.stats.density import density, jitter_offsets
from hairline.stats.tests import rank_sum
from hairline.tokens import load_tokens

DENSITY_ID = "hairline-density"
DEFAULT_SUMMARY = ("median", "iqr")
RANGE_LAYER = 0.9  # under the bars (patches draw at 1), so a slim bar shows over the range line
BRACKET_HEADROOM = 0.6  # bracket steps above the highest bracket, for its label


def bracket_levels(spans: Sequence[tuple[int, int]]) -> list[int]:
    """Lowest free level for each bracket, shorter brackets first, so no two brackets on a level overlap."""
    order = sorted(range(len(spans)), key=lambda index: (abs(spans[index][1] - spans[index][0]), index))
    levels, taken = [0] * len(spans), []
    for index in order:
        low, high = sorted(spans[index])
        level = 0
        while any(other_level == level and not (high < other_low or low > other_high)
                  for other_level, other_low, other_high in taken):
            level += 1
        levels[index] = level
        taken.append((level, low, high))
    return levels


def bracket_plot_height(levels: int) -> float | None:
    """The least plot height (x the base size) at which each of `levels` bracket levels has room for its p label:
    the label (pad, cap height and descender at the label size) above its bracket and clear of the next bracket's
    ticks, on a value axis spanning the data and the brackets, with room for the ticks' overshoot. None without
    brackets; never below `spacing.min_plot_height`."""
    if not levels:
        return None
    tokens, metrics = load_tokens(), load_font_metrics()
    rules, ticks = tokens["raincloud"], tokens["ticks"]
    label = tokens["type"]["roles"]["label"]["factor"] * (rules["label_pad"] + metrics.cap_height + metrics.descender)
    level = label / (1 - rules["bracket_tick"] / rules["bracket_step"])
    steps = 1 / rules["bracket_step"] + levels + BRACKET_HEADROOM
    overshoot = 1 + ticks["overshoot_low"] + ticks["overshoot_high"]
    return max(tokens["spacing"]["min_plot_height"], level * steps * overshoot)


def draw_group(ax, values: pd.Series, position: int, color: str, rules: dict, counted: pd.Series | None = None,
               marks: Sequence[str] = DEFAULT_SUMMARY) -> dict:
    """Density and points of the values drawn; the summary marks of the values counted, quartiles held within the
    drawn range. Returns what was drawn, for the group's tooltip targets: the marks in data units, where the summary
    tip points and the points drawn."""
    counted = values if counted is None else counted
    curve, shapes = density(values), []
    if curve is not None:
        grid, height = curve
        peak, start = max(height), position + rules["density_offset"]
        outline = [(start + value / peak * rules["density_width"], level) for level, value in zip(grid, height,
                                                                                                    strict=True)]
        corners = [(start, grid[0])] + outline + [(start, grid[-1])]
        ax.add_patch(Polygon(corners, closed=True, facecolor=color, alpha=rules["density_opacity"], edgecolor="none",
                             linewidth=0, gid=DENSITY_ID))
        shapes.append({"polygon": corners, "alpha": rules["density_opacity"]})
    summary, top = draw_summary(ax, counted, (float(values.min()), float(values.max())), position, color, marks,
                                rules)
    xs = [position + rules["points_centre"] + offset * rules["points_spread"] for offset in jitter_offsets(len(values))]
    dots = ax.scatter(xs, values, color=color, label="_nolegend_", gid=STATIC_ID)
    radius = float(np.sqrt(dots.get_sizes()[0]) / 2) if len(dots.get_sizes()) else load_tokens()["lines"][
        "point_radius"] * current_settings().base_size
    points = list(zip(xs, values.to_numpy(dtype=float), strict=True))
    return {"marks": shapes + summary + [{"dot": point, "r": radius} for point in points],
            "at": (float(position), top), "points": points}


def draw_summary(ax, counted: pd.Series, drawn: tuple[float, float], position: int, color: str,
                 marks: Sequence[str], rules: dict) -> tuple[list[dict], float]:
    """At the box's place: the range as a thin line, the IQR as the box or an SD or CI as a slim bar, the median as
    a tick across it (in the surface colour on the box) and the mean as an open diamond. Returns those marks in
    data units, for the tooltip targets, and where the summary tip points: the top of the bar, else the centre
    mark, else the top of the range; so hovering the box reads the summary, not a point beside it."""
    settings, tokens = current_settings(), load_tokens()
    found, (low, high) = summary_values(counted), drawn
    width, half = tokens["lines"]["data"] * settings.base_size, rules["box_half"]
    shapes, anchors = [], {}

    def held(value: float) -> float:
        return min(max(value, low), high)
    if "range" in marks:
        line = tokens["reference"]["width"] * settings.base_size
        ends = [(position, held(found["low"])), (position, held(found["high"]))]
        ax.plot(*zip(*ends, strict=True), color=settings.neutral["faint"], linewidth=line, solid_capstyle="butt",
                label="_nolegend_", gid=FIXED_ID, zorder=RANGE_LAYER)
        shapes.append({"line": ends, "width": line, "color": settings.neutral["faint"]})
        anchors["range"] = ends[1][1]
    bar = next((name for name in marks if name in BARS), None)
    box = None
    if bar == "iqr":
        box = (position - half, held(found["q1"]), position + half, held(found["q3"]))
    elif bar and math.isfinite(found["sd"]):
        bottom, top = interval_of(found, bar)
        slim = half * tokens["summary"]["thin_bar"]
        box = (position - slim, bottom, position + slim, top)
    if box is not None:
        ax.add_patch(Rectangle(box[:2], box[2] - box[0], box[3] - box[1], facecolor=color, edgecolor="none",
                               linewidth=0))
        shapes.append({"rect": box})
        anchors["bar"] = box[3]
    if "median" in marks:
        tick = settings.neutral["surface"] if bar == "iqr" else color
        ends = [(position - half, held(found["median"])), (position + half, held(found["median"]))]
        ax.plot(*zip(*ends, strict=True), linewidth=width, color=tick, solid_capstyle="butt", label="_nolegend_",
                gid=FIXED_ID)
        shapes.append({"line": ends, "width": width, "color": tick})
        anchors["median"] = ends[0][1]
    if "mean" in marks:
        radius = DIAMOND * tokens["lines"]["point_radius"] * settings.base_size
        ax.plot([position], [held(found["mean"])], marker="D", markersize=radius * math.sqrt(2), linestyle="none",
                markerfacecolor=settings.neutral["surface"], markeredgecolor=color, markeredgewidth=width * OPEN_EDGE,
                label="_nolegend_", gid=FIXED_ID)
        shapes.append({"diamond": (position, held(found["mean"])), "r": radius, "color": settings.neutral["surface"],
                       "edge": color, "edge_width": width * OPEN_EDGE})
        anchors["mean"] = held(found["mean"])
    return shapes, next((anchors[name] for name in ("bar", "median", "mean", "range") if name in anchors), high)


def draw_brackets(ax, comparisons: Sequence[tuple[str, str, str]], names: list[str], values: pd.Series,
                  rules: dict) -> int:
    """The brackets, each on the lowest level free of the others; returns the number of levels."""
    settings = ax.figure.hairline_figure.settings
    top, spread = float(values.max()), float(values.max() - values.min()) or 1.0
    spans = [(names.index(first), names.index(second)) for first, second, _ in comparisons]
    width, color = load_tokens()["reference"]["width"] * settings.base_size, settings.neutral["muted"]
    levels = bracket_levels(spans)
    for (low, high), level, (_, _, label) in zip(spans, levels, comparisons, strict=True):
        y = top + spread * rules["bracket_step"] * (level + 1)
        tick = spread * rules["bracket_tick"]
        ax.plot([low, low, high, high], [y - tick, y, y, y - tick], color=color, linewidth=width,
                label="_nolegend_", gid=FIXED_ID)
        ax.annotate(label, xy=((low + high) / 2, y), xytext=(0, rules["label_pad"] * role_size(settings, "label")),
                    textcoords="offset points", ha="center", va="bottom", fontsize=role_size(settings, "label"),
                    color=color, fontfamily=families(settings.font), annotation_clip=False)
        ax.update_datalim([(low, y + spread * rules["bracket_step"] * BRACKET_HEADROOM)])
    return max(levels, default=-1) + 1


def resolve_comparisons(comparisons: str | Sequence[tuple], groups: list, value: str) -> list[tuple[str, str, str]]:
    names = [name for name, _ in groups]
    if isinstance(comparisons, str):
        if comparisons not in ("all", "adjacent"):
            raise ValueError(f"hairline: raincloud: comparisons {comparisons!r} must be 'all', 'adjacent' or a list")
        pairs = [(names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))
                 if comparisons == "all" or j == i + 1]
    else:
        pairs = list(comparisons)
    check_comparisons([(*pair[:2], "") for pair in pairs], names)
    values = dict(groups)
    return [tuple(pair) if len(pair) == 3 else (pair[0], pair[1], format_p(rank_sum(values[pair[0]][value],
                                                                                    values[pair[1]][value])))
            for pair in pairs]


def check_comparisons(comparisons: Sequence[tuple[str, str, str]], names: list[str]) -> None:
    for first, second, _ in comparisons:
        for name in (first, second):
            if name not in names:
                raise ValueError(f"hairline: raincloud: comparison group {name!r} is not one of: {', '.join(names)}")


def draw_panel(ax, drawn: list, counted: list, comparisons: str | Sequence[tuple], value: str,
               palette: dict, marks: Sequence[str] = DEFAULT_SUMMARY) -> tuple[int, dict[str, dict], int]:
    """One panel's groups at their positions (a group without values here is left empty) and its comparisons,
    tested on this panel's values; returns the bracket levels, what each group drew (see draw_group) and how many
    comparisons were tested here rather than given with their text."""
    rules, names = load_tokens()["raincloud"], [name for name, _ in drawn]
    present = [(name, rows) for name, rows in counted if len(rows)]
    groups = {}
    for position, ((name, rows), (_, all_rows)) in enumerate(zip(drawn, counted, strict=True)):
        if len(rows):
            groups[name] = draw_group(ax, rows[value], position, palette[name], rules, all_rows[value], marks)
    pairs = resolve_comparisons(comparisons, present, value)
    check_comparisons(pairs, [name for name, _ in present])
    shown = pd.concat([rows[value] for _, rows in drawn if len(rows)])
    tested = len(pairs) if isinstance(comparisons, str) else sum(len(pair) == 2 for pair in comparisons)
    return draw_brackets(ax, pairs, names, shown, rules), groups, tested


def bracket_note(tested: int, compared: str | None, locale: str) -> str | None:
    """Names the test behind the brackets' p values and that they are not adjusted, unless the `compare` rows' own
    note says so already."""
    if not tested:
        return None
    unadjusted = word("unadjusted", locale)
    test = word("rank_sum_p", locale) if compared is None else None
    return with_caption(test, unadjusted if tested > 1 and unadjusted not in (compared or "") else None)


def group_targets(result: HairlineFigure, index: int, groups: dict[str, dict], tips: dict[str, str],
                  palette: dict) -> None:
    """Each group's tooltip targets: its summary tip first (the one a keyboard focus shows), then a value per
    point; its density, summary marks and points stay in colour while it is hovered."""
    for name, drawn in groups.items():
        summary = [{"at": drawn["at"], "text": tips[name]}] if name in tips else []
        result.target(index, name, palette[name], drawn["marks"],
                      summary + [{"at": point, "value": point[1]} for point in drawn["points"]])


def raincloud(data: pd.DataFrame, group: str, value: str, *, title: str | None = None, subtitle: str | None = None,
              caption: str | None = None, y_title: str | None = None, order: Sequence[str] | None = None,
              comparisons: str | Sequence[tuple] = (), colors: Mapping[str, str] | None = None,
              size: str = "onehalf", min_n: int | None = None,
              clip: float | tuple[float | None, float | None] | None = None, clip_stats: bool = False,
              color_by: str | None = None, dimension: str | None = None, sort: str | None = None,
              percent: bool = False, show_n: bool = True, x_title: str | None = None, reference: Reference = None,
              reference_legend: bool = False,
              highlight: Sequence[str] | str | None = None, key_title: str | None = None, facet: str | None = None,
              columns: int | None = None, panel_columns: int | None = None, summary: str | Sequence[str] | None = None,
              stats: str | Sequence[str] = (), compare: str | None = None,
              digits: int | None = None) -> HairlineFigure:
    """Distributions per group. `comparisons`: "all" or "adjacent" pairs, (group, group) pairs, or
    (group, group, text) with your own result; pairs without a text get a Wilcoxon rank-sum p. Missing values are left
    out, and "n = …" counts the values the statistics use (`show_n=False` leaves it out). `min_n`, `clip`, `color_by`
    and `dimension` work as in `spread()`: groups too small and values clipped off are named in the caption. Shared with
    the other charts: `sort` ("median", "mean", "n"), `percent`, `x_title`, `reference` (lines on the value axis;
    `reference_legend` names the label in the legend row), `highlight` (groups kept in colour), `key_title` and `facet`
    (one panel per value, in `columns` columns, on a shared value axis; each panel's n in its header, its comparisons
    within it).

    `summary` chooses the marks at the box's place, from "median" (a tick), "mean" (an open diamond), "iqr" (the
    box), "range" (a thin line), "sd" and "ci" (the mean's SD or 95 % CI as a slim bar); one bar at most. The
    default is ("median", "iqr"); a summary you give is named in the legend. `stats` writes the same measures as
    rows of numbers under the groups ("median", "mean", "iqr", "range", "sd", "ci"). `compare` adds rows with each
    group's difference against one group or the group to its left ("adjacent"), its 95 % CI and p; the caption
    names the test, which follows the centre as in spread().

    `digits` sets the decimals of the numbers and tooltips (the mean of whole numbers takes one more; a clip limit is
    written as given); by default the values' size and spread decide.

    `columns` is the old name of `panel_columns`; it still works until hairline 0.7, with a warning.

    Example::

        stays = pd.DataFrame({"unit": ["A"] * 8 + ["B"] * 8,
                              "days": [2, 3, 3, 4, 5, 6, 8, 12, 4, 5, 6, 7, 8, 9, 13, 15]})
        hl.raincloud(stays, "unit", "days", comparisons="all")
    """
    check_digits(digits, "raincloud")
    columns = deprecations.renamed("raincloud", "columns", "panel_columns", columns, panel_columns)
    check_columns(data, [group, value, color_by, facet])
    marks = DEFAULT_SUMMARY if summary is None else check_summary(summary, "raincloud")
    stats = check_raincloud_stats(stats, facet)
    check_present(data, value, "raincloud")
    check_numeric(data, [value], "raincloud")
    if percent:
        warn_percent(data, [value], "raincloud")
    locale = current_settings().locale
    # Groups are taken before rows without a value go, so `order` may name one that has none, and the caption does.
    groups = [(name, rows[rows[value].notna()]) for name, rows in groups_of(data, group, order, "raincloud")]
    data = data[data[value].notna()]
    groups, empty_groups = groups_with_values(groups, "raincloud", value)
    kept, small = drop_small([(name, rows[value].to_numpy(dtype=float)) for name, rows in groups], min_n,
                             "raincloud", locale)
    unsorted = [name for name, _ in kept]
    groups = sorted_groups([(name, rows) for name, rows in groups if name in dict(kept)], sort, "raincloud",
                           lambda rows: rows[value].to_numpy(dtype=float))
    every = np.concatenate([values for _, values in kept])
    limits = clip_limits(every, clip, "raincloud")
    drawn = [(name, rows[rows[value].between(*limits)]) for name, rows in groups]
    counted = drawn if clip_stats else groups
    names = [name for name, _ in groups]
    title = title or titled("by", value=humanise(value), group=joined([group]))
    compared, note, differences = compare_rows([(name, rows[value].to_numpy(dtype=float)) for name, rows in counted],
                                               compare, facet, marks, percent, locale, digits)
    every_counted = np.concatenate([rows[value].to_numpy(dtype=float) for _, rows in counted])
    notes = [empty_groups, small, clip_caption(every, limits, clip, clip_stats, locale, percent), note]
    panels = groups_of(data, facet, None, "raincloud") if facet else [(None, data)]
    result = figure(title, subtitle=subtitle, caption=with_caption(caption, *notes), size=size, panels=len(panels),
                    layout="grid" if facet else "rows", columns=columns or (min(len(panels), 2) if facet else 1),
                    sharey=bool(facet))
    # Colours follow the groups' own order, not the sort: a unit keeps its colour however the clouds run.
    palette, coarse = series_colors(unsorted, data, group, color_by, colors, dimension, "raincloud", highlight,
                                    named=True)
    levels, tested, described = 0, 0, []
    for index, (panel, _) in enumerate(panels):
        def in_panel(rows: pd.DataFrame, panel: str | None = panel) -> pd.DataFrame:
            return rows if panel is None else rows[rows[facet].astype(str) == panel]
        drawn_here = [(name, in_panel(rows)) for name, rows in drawn]
        counted_here = [(name, in_panel(rows)) for name, rows in counted]
        described.append((panel, [(name, rows[value].to_numpy(dtype=float)) for name, rows in counted_here]))
        found, groups_here, tested_here = draw_panel(result.axes[index], drawn_here, counted_here, comparisons, value,
                                                     palette, marks)
        levels, tested = max(levels, found), tested + tested_here
        tips = group_tips([(name, rows[value].to_numpy(dtype=float)) for name, rows in counted_here], every_counted,
                          marks, stats, differences, percent, locale, digits)
        group_targets(result, index, groups_here, tips, palette)
        result.categories(index, names)
        result.axes[index].set_xlim(-0.6, len(names) - 0.4)
        if panel is not None:
            total = sum(len(rows) for _, rows in counted_here)
            result.panel_header(index, panel, stats=[("n", format_number(total, 0, locale))] if show_n else None)
        if percent:
            result.percent_axis(index, "y")
        if digits is not None:
            result.chart_digits[(index, "y", percent)] = digits
    result.caption = with_caption(result.caption, bracket_note(tested, note, locale))
    result.description = distribution_description("kind_raincloud", facet_named(described), marks, every_counted,
                                                  percent, locale, digits)
    # A short plot (one column of a two-column page) would stack the p labels into the brackets above them.
    result.min_plot = bracket_plot_height(levels)
    counts = [format_number(len(rows), 0, locale) for _, rows in counted]
    table = [("", None, [(float(position), word("n_equals", locale, n=count)) for position, count in
                         enumerate(counts)])] if show_n and not facet else []
    # Where "n = 20" under each group would meet, the row reads "n" and then the bare counts.
    compact = [("n", list(enumerate(counts)))] if table else []
    table += stat_rows([rows[value] for _, rows in counted], stats, percent, locale, digits) + compared
    if table:
        result.table(table, compact=compact)
    legend = [("square", color, label) for label, color in
              dict.fromkeys((coarse[name], palette[name]) for name in names)] if color_by else []
    legend += summary_legend(marks, "line", current_settings().neutral["ink"], locale) if summary is not None else []
    if legend:
        result.legend(legend)
    return apply_options(result, "raincloud", names=names, x_title=x_title, y_title=y_title, reference=reference,
                         reference_legend=reference_legend, key_title=key_title)
