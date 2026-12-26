"""Dot plot with intervals: sorted by value, labels on the left, the value on the right."""

from __future__ import annotations

import math
from collections.abc import Collection, Sequence

import numpy as np
import pandas as pd

from hairline import deprecations
from hairline.charts.bars_alt import NAME_PARTS
from hairline.charts.common import (
    check_columns,
    check_labels,
    check_numeric,
    drop_small,
    errors_named,
    humanise,
    joined,
    labels_with_n,
    ordered_names,
    titled,
    warn_percent,
    with_caption,
)
from hairline.charts.comparisons import section_comparisons
from hairline.charts.dotplot_alt import dotplot_description
from hairline.charts.forest import default_digits, forest_spec
from hairline.charts.forest_geometry import forest_drawing
from hairline.charts.options import (
    Reference,
    add_reference_legend,
    check_numbers,
    checked_highlight,
    legend_references,
    references,
)
from hairline.charts.summaries import (
    LEGEND_WORDS,
    SUMMARY_NAMES,
    Numbers,
    Writer,
    are_shares,
    as_names,
    check_paired,
    check_summary,
    interval_of,
    shares_note,
    summary_values,
)
from hairline.drawing import fit_height
from hairline.figure import HairlineFigure, figure
from hairline.marks import context_color, lone_color
from hairline.numbers import auto_digits, format_number, listed, snap_noise, takes_halves, word
from hairline.settings import current_settings

PERCENT = 100.0
SUMMARY_LOW, SUMMARY_HIGH, SUMMARY_N = "_hairline_low", "_hairline_high", "_hairline_n"


def dotplot(data: pd.DataFrame, label: str, estimate: str, low: str | None = None, high: str | None = None, *,
            title: str | None = None, subtitle: str | None = None, caption: str | None = None, sort: bool = True,
            ratio: bool = False, reference: Reference = None, reference_legend: bool = False,
            digits: int | None = None,
            size: str = "onehalf", n: str | None = None, percent: bool = False, order: Sequence[str] | None = None,
            min_n: int | None = None, x_title: str | None = None,
            highlight: Sequence[str] | str | None = None, facet: str | None = None,
            show_n: bool = True, summary: str | Sequence[str] | None = None,
            compare: str | None = None, numbers: str = "auto", interval: str | None = None) -> HairlineFigure:
    """One dot per row, largest at the top; with `low` and `high` an interval and its numbers on the right.
    `n` names the column holding each row's n, written after its label in the locale ("Medical (n = 1,010)").
    `percent=True` draws shares (0.15) as percent (15), the heading naming the unit. `order` gives the rows'
    order instead of sorting by value. `show_n=False` leaves the n out of the labels (it still counts for `min_n`).

    Shared with the other charts: `reference` draws dashed lines (a target, a null value: 0.1, (0.1, "Target") or
    {"Target": 0.1}; `reference_legend` names the label in the legend row); `min_n` leaves out rows whose `n` is smaller
    and names them; `x_title` titles the axis; `highlight` keeps these rows in colour; `facet` draws a block of rows per
    value of that column under its name, on the one axis, each block sorted on its own.

    `summary` takes the rows as values and draws one row per label (per block with `facet`): a centre, "median"
    or "mean", with an interval that belongs to it, "iqr" or "range" with the median, "sd", "ci" or "range" with
    the mean (summary=("mean", "ci")). Each row's n is counted, written after its label and used by `min_n`; the
    heading names the measures and the axis takes the column's name. With `summary`, `compare` adds columns with
    each row's difference against one label (compare="Medical") or the row above ("adjacent"), its 95 % CI and p,
    within each block; the caption names the test (Welch's t-test with the mean, the Hodges–Lehmann shift and
    Wilcoxon rank-sum test with the median).

    `interval` says what `low` and `high` are, in the heading: "95% CI" unless their columns are called q1 and q3 (or
    p25 and p75: "IQR") or min and max ("Range"); any other text is taken as given (interval="90% CI").

    `digits` sets the decimals of the numbers; by default there are two, or more for small or close values, and with
    `summary` the values' size and spread decide.

    `numbers` places the numbers: beside the intervals while they keep their least width, else under each row
    ("auto"), always beside them ("right"), or always under each row ("below").

    Example::

        rates = pd.DataFrame({"unit": ["Unit A", "Unit B"], "rate": [0.21, 0.34], "low": [0.15, 0.26],
                              "high": [0.28, 0.43]})
        hl.dotplot(rates, "unit", "rate", "low", "high", percent=True)
    """
    check_columns(data, [label, estimate, low, high, n, facet])
    if (low is None) != (high is None):
        raise ValueError(f"hairline: dotplot: an interval needs both low and high; got only "
                         f"{'low' if low is not None else 'high'}={low if low is not None else high!r}")
    if interval is not None and low is None:
        raise ValueError("hairline: dotplot: interval names what low and high are; "
                         + ("summary names its own" if summary is not None else "give both columns with it"))
    if percent:
        data, reference = as_percent(data, [estimate, low, high]), percent_references(reference)
    heading, raw, shares, automatic = None, data, False, digits is None
    if compare is not None and summary is None:
        raise ValueError("hairline: dotplot: compare needs summary=, so each row has the values it is compared on "
                         "(summary=('mean', 'ci'))")
    if summary is not None:
        # Decimals as the other charts write a mean of these values: auto_digits(), one more for whole numbers and for
        # a share of yes and no.
        values = pd.to_numeric(data[estimate], errors="coerce").dropna().to_numpy(dtype=float)
        scale = PERCENT if percent else 1.0
        shares = are_shares(values / scale)
        if automatic:
            digits = auto_digits(values, percent) + (1 if shares or takes_halves(values, percent) else 0)
        data, low, high, n, heading = summarised(data, label, estimate, (low, high, n), facet, summary,
                                                  scale if shares else None)
        x_title = x_title or (f"{humanise(estimate)} (%)" if percent else humanise(estimate))
    has_interval = low is not None and high is not None
    every_name = set(data[label].astype(str))
    data, missing = rows_with_values(data, label, [estimate, low, high], facet)
    data, small = rows_with_min_n(data, label, n, min_n, facet)
    gone = every_name - set(data[label].astype(str))
    order, highlight = without_names(order, gone), without_names(highlight, gone)
    rows, blocks = faceted_rows(data, label, estimate, sort, order, facet)
    names = [str(name) for name in rows[label]]
    rows, columns, compared = dot_comparisons(raw, rows, names, blocks, (label, estimate, facet), compare, summary,
                                              dot_numbers(digits, automatic))
    chosen = checked_highlight(highlight, names, "dotplot")
    drawn_references, legend_labels = legend_references(reference, reference_legend, "dotplot")
    if n is not None:
        check_numeric(rows, [n], "dotplot")
    if n is not None and show_n:
        # Each row its own n: with facets one name stands in several blocks.
        rows = rows.assign(**{label: [labels_with_n([name], {name: count}, current_settings().locale)[0]
                                      for name, count in zip(names, rows[n], strict=True)]})
    if not has_interval:
        rows = rows.assign(_low=rows[estimate], _high=rows[estimate])
        low, high = "_low", "_high"
    name = f"{humanise(estimate)} (%)" if percent else humanise(estimate)
    heading = heading or (interval_heading(name, interval, low, high) if has_interval else name)
    with errors_named("dotplot", "forest"):
        spec = forest_spec(rows, label, estimate, low, high, ratio=ratio, color=lone_color(),
                           study_heading=humanise(label), effect_heading=heading, digits=digits, marker="dot",
                           columns=columns, numbers=check_numbers(numbers, "dotplot"),
                           interval=has_interval, null=None, references=references(drawn_references, "dotplot"),
                           axis_title=x_title)
    spec["chart"] = "dotplot"
    centre = check_paired(check_summary(summary, "dotplot"), "dotplot")[0] if summary is not None else None
    described = dotplot_description(names, blocks, rows[estimate].tolist(),
                                    default_digits(rows, [estimate, low, high]) if digits is None else digits,
                                    percent, centre, current_settings().locale)
    if chosen:
        grey = context_color(current_settings())
        for row, row_name in zip(spec["rows"], names, strict=True):
            row["color"] = spec["color"] if row_name in chosen else grey
    if blocks:
        spec["rows"] = with_headings(spec["rows"], blocks)
    result = figure(title or titled("by", value=humanise(estimate), group=joined([label])), subtitle=subtitle,
                    caption=with_caption(caption, missing_note(missing), small,
                                         shares_note(as_names(summary or (), "dotplot", "summary", SUMMARY_NAMES),
                                                     shares), compared), size=size)
    result.description = described
    result.draw(0, lambda box, measure, style: forest_drawing(spec, box, measure, style))
    add_reference_legend(result, legend_labels)
    return fit_height(result)


def dot_numbers(digits: int | None, automatic: bool) -> Numbers:
    """The writers of a difference between rows, in the decimals of the rows' own estimates."""
    def writer(places: int) -> Writer:
        return lambda value: format_number(value, places)
    places = digits if digits is not None else 2
    return Numbers(writer(places), writer(places), (lambda more, _: writer(places + more)) if automatic else None)


def dot_comparisons(raw: pd.DataFrame, rows: pd.DataFrame, names: list[str], blocks: list[str], columns: tuple,
                    compare: str | None, summary: str | Sequence[str] | None, numbers: Numbers) -> tuple:
    """With `compare`: each row's Δ and p within its block as two text columns, the columns for the forest layout and
    the caption note naming the test; otherwise the rows as they are."""
    if compare is None:
        return rows, None, None
    label, estimate, facet = columns
    blocked = blocks or [""] * len(names)
    keys = [f"{block}\x1f{name}" for block, name in zip(blocked, names, strict=True)]
    labels = raw[label].astype(str)
    within = raw[facet].astype(str) if facet else pd.Series("", index=raw.index)
    values = {key: pd.to_numeric(raw[estimate][(within == block) & (labels == name)], errors="coerce").dropna()
              .to_numpy(dtype=float) for key, block, name in zip(keys, blocked, names, strict=True)}
    found = [{"name": key, "section": block, "pairs": []} for key, block in zip(keys, blocked, strict=True)]
    note = section_comparisons(found, values, compare, check_summary(summary, "dotplot"), numbers,
                               "dotplot", {key: name for key, name in zip(keys, names, strict=True)})
    texts = {"_hairline_difference": [row["pairs"][0][1] for row in found],
             "_hairline_p": [row["pairs"][1][1] for row in found]}
    headings = {word("interval", name=word("difference")): "_hairline_difference", "p": "_hairline_p"}
    return rows.assign(**texts), headings, note


# Column names that say what an interval is, compared without case, spaces and signs.
INTERVAL_COLUMNS = {("q1", "q3"): "iqr", ("p25", "p75"): "iqr", ("q25", "q75"): "iqr", ("min", "max"): "range",
                    ("minimum", "maximum"): "range"}


def interval_heading(name: str, interval: str | None, low: str, high: str) -> str:
    """'Rate (%) [95% CI]': the interval as named, as its columns say, else a 95 % CI."""
    if interval is not None:
        return word("summary_heading", centre=name, interval=interval)
    plain = tuple("".join(letter for letter in column.lower() if letter.isalnum()) for column in (low, high))
    known = INTERVAL_COLUMNS.get(plain)
    return word("summary_heading", centre=name, interval=word(known)) if known else word("interval", name=name)


def share_summary(values: np.ndarray, yes: float) -> dict:
    """summary_values() of yes and no, with a yes of 1 or of 100 (percent)."""
    found = summary_values(values / yes, shares=True)
    return {name: value if name == "n" else value * yes for name, value in found.items()}


def summarised(data: pd.DataFrame, label: str, estimate: str, given: tuple, facet: str | None,
               summary: str | Sequence[str], yes: float | None) -> tuple:
    """One row per label (per block and label with `facet`), in the order labels first appear: the centre as the
    estimate, the interval's ends and n; with the columns to read them from and the heading naming them. `yes`: the
    value of a yes (1, or 100 in percent) when the column holds yes and no."""
    centre, interval = check_paired(check_summary(summary, "dotplot"), "dotplot")
    if any(column is not None for column in given):
        raise ValueError("hairline: dotplot: summary computes each row's centre, interval and n from the values; "
                         "leave out low, high and n")
    check_labels(data, [label, *([facet] if facet else [])], "dotplot")
    check_numeric(data, [estimate], "dotplot")
    keys = [facet, label] if facet else [label]
    rows = []
    for key, part in data.groupby(keys, sort=False, observed=True):
        values = part[estimate].dropna().to_numpy(dtype=float)
        if not len(values):
            continue
        found = summary_values(values) if yes is None else share_summary(values, yes)
        name = str(key[-1] if isinstance(key, tuple) else key)
        if interval in ("sd", "ci") and not math.isfinite(interval_of(found, interval)[0]):
            raise ValueError(f"hairline: dotplot: '{name}' has one value, and an {interval.upper()} needs two or "
                             f"more; min_n=2 leaves such rows out")
        ends = interval_of(found, interval) if interval else (found[centre], found[centre])
        rows.append({**({facet: key[0]} if facet else {}), label: name, estimate: found[centre],
                     SUMMARY_LOW: ends[0], SUMMARY_HIGH: ends[1], SUMMARY_N: found["n"]})
    locale = current_settings().locale
    heading = word("summary_heading", locale, centre=word(centre, locale),
                   interval=word(LEGEND_WORDS[interval], locale)) if interval else word(centre, locale)
    found = pd.DataFrame(rows, columns=[*([facet] if facet else []), label, estimate, SUMMARY_LOW, SUMMARY_HIGH,
                                        SUMMARY_N])
    return found, (SUMMARY_LOW if interval else None), (SUMMARY_HIGH if interval else None), SUMMARY_N, heading


def row_names(data: pd.DataFrame, label: str, facet: str | None) -> list[str]:
    """The rows' names for a caption: 'East · B' where facets repeat a label."""
    names = data[label].astype(str)
    return (names if facet is None else data[facet].astype(str) + NAME_PARTS + names).tolist()


def rows_with_values(data: pd.DataFrame, label: str, columns: Sequence[str | None],
                     facet: str | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Rows with a value in every one of `columns` (the estimate and its limits), and the names of the others: a
    row without one has no place on the axis, so it is left out and named in the caption. No row with values is an
    error."""
    present = data[[column for column in columns if column]].notna().all(axis=1).to_numpy()
    if not present.any():
        raise ValueError(f"hairline: dotplot: no values to draw; every row misses its {columns[0]!r} or a limit")
    return data[present], row_names(data[~present], label, facet)


def without_names(names: Sequence[str] | str | None, left_out: Collection[str]) -> Sequence[str] | str | None:
    """`order` or `highlight` without the names whose every row is left out; they name real rows, so a typo is still
    refused."""
    if names is None or not left_out:
        return names
    kept = [name for name in ([names] if isinstance(names, str) else names) if str(name) not in left_out]
    return kept or None


def missing_note(names: list[str]) -> str | None:
    return word("not_shown_missing", items=listed(names)) if names else None


def rows_with_min_n(data: pd.DataFrame, label: str, n: str | None, min_n: int | None,
                    facet: str | None = None) -> tuple[pd.DataFrame, str | None]:
    """Rows whose own `n` reaches `min_n`, and the caption note naming the others; `min_n` needs the n column."""
    if min_n is None:
        return data, None
    if n is None:
        raise ValueError("hairline: dotplot: min_n needs n=, the column holding each row's n")
    check_numeric(data, [n], "dotplot")
    counts = [int(count) for count in data[n]]
    _, note = drop_small([(name, np.ones(count)) for name, count in zip(row_names(data, label, facet), counts,
                                                                         strict=True)], min_n, "dotplot")
    return data[[count >= min_n for count in counts]], note


def ordered_rows(data: pd.DataFrame, label: str, estimate: str, sort: bool, order: Sequence[str] | None) -> \
        pd.DataFrame:
    """The rows in `order` when given, else largest first when sorted, else as given."""
    if order is not None:
        names = ordered_names(data[label], order, "dotplot", label)
        return data.set_index(data[label].astype(str)).loc[names].reset_index(drop=True)
    return data.sort_values(estimate, ascending=False, kind="mergesort") if sort else data


def as_percent(data: pd.DataFrame, columns: list[str | None]) -> pd.DataFrame:
    """Shares as percent: each named column × 100."""
    check_numeric(data, [column for column in columns if column], "dotplot")
    warn_percent(data, columns[:1], "dotplot")
    return data.assign(**{column: data[column] * 100 for column in columns if column})


def percent_references(reference: Reference) -> Reference:
    """References are shares, as the values are: 0.1 is the line at 10%. One above 1 was written in percent before
    0.7 and is taken so until then, with a warning."""
    found = references(reference, "dotplot")
    old = [value for value, _ in found if abs(value) > 1]
    if old:
        deprecations.warn("dotplot", f"with percent=True a reference is a share, as the values are: write "
                                     f"{old[0] / 100:g} for {old[0]:g}%; values above 1 stop working in hairline "
                                     f"{deprecations.REMOVED_IN}")
    return [(value if abs(value) > 1 else snap_noise(value * 100), label) for value, label in found]


def faceted_rows(data: pd.DataFrame, label: str, estimate: str, sort: bool, order: Sequence[str] | None,
                 facet: str | None) -> tuple[pd.DataFrame, list[str]]:
    """The rows, block after block when faceted (each block ordered on its own), and each row's block."""
    if facet is None:
        return ordered_rows(data, label, estimate, sort, order), []
    parts = []
    for block in dict.fromkeys(data[facet].astype(str)):
        rows = data[data[facet].astype(str) == block]
        present = set(rows[label].astype(str))
        parts.append(ordered_rows(rows, label, estimate, sort,
                                  None if order is None else [name for name in order if str(name) in present]))
    rows = pd.concat(parts)
    return rows, rows[facet].astype(str).tolist()


def with_headings(rows: list[dict], blocks: list[str]) -> list[dict]:
    """A heading row before the first row of each block."""
    found, previous, empty = [], None, [""] * len(rows[0]["cells"])
    for row, block in zip(rows, blocks, strict=True):
        if block != previous:
            found.append({"heading": block, "study": block, "cells": empty, "effect_text": "", "weight_text": ""})
            previous = block
        found.append(row)
    return found
