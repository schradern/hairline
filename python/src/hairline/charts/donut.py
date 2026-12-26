"""Donut and nested donut: one ring, or up to three hierarchy levels."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

from hairline import entities
from hairline.charts.common import (
    check_columns,
    check_labels,
    check_numeric,
    errors_named,
    fold_other,
    humanise,
    joined,
    missing_cells,
    missing_notes,
    ordered_names,
    titled,
    with_caption,
    with_counts,
)
from hairline.charts.donut_alt import donut_description
from hairline.charts.donut_geometry import donut_drawing
from hairline.color.tints import tints
from hairline.drawing import fit_height
from hairline.figure import HairlineFigure, figure
from hairline.marks import context_color
from hairline.numbers import auto_digits, format_number, share_text
from hairline.settings import current_settings
from hairline.tokens import load_tokens

LABEL_MODES = ("outside", "key", "ring")


def totals(data: pd.DataFrame, columns: list[str], value: str) -> pd.DataFrame:
    """Sum of `value` per combination of `columns`, in order of first appearance."""
    grouped = data.groupby(columns, sort=False, dropna=False)[value].sum().reset_index()
    for _, row in grouped.iterrows():
        if row[value] < 0:
            raise ValueError(f"hairline: donut: {' / '.join(map(str, row[columns]))!r} has a negative value "
                             f"({row[value]}); shares need values of zero or more")
    return grouped[grouped[value] > 0]


def segment(name: str, amount: float, total: float, color: str, parent: dict | None, index: int) -> dict:
    """One slice; `path` names it with all its ancestors, so a label repeated under two parents stays apart."""
    share = amount / total
    path = (*parent["path"], name) if parent else (name,)
    return {"name": name, "value": float(amount), "share": share, "share_text": share_text(share),
            "color": color, "parent": parent["index"] if parent else None, "index": index, "path": path}


def top_ring(data: pd.DataFrame, column: str, value: str, fold: bool,
             colors: Mapping[str, str] | None = None, order: Sequence[str] | None = None) -> list[dict]:
    """Top-level segments in entity colours; a folded "Other" slice is drawn in context grey."""
    grouped = totals(data, [column], value)
    names, amounts = [str(name) for name in grouped[column]], list(grouped[value])
    if order:
        # Any name of the data may be ordered, one without a value too; the names left out follow in data order.
        ranked = ordered_names(data[column], order, "donut", column, complete=True)
        pairs = sorted(zip(names, amounts, strict=True), key=lambda pair: ranked.index(pair[0]))
        names, amounts = [name for name, _ in pairs], [amount for _, amount in pairs]
    folded = fold and len(names) > load_tokens()["donut"]["max_slices"]
    if folded:
        names, amounts = fold_other(names, amounts, load_tokens()["donut"]["max_slices"])
    named = names[:-1] if folded else names
    palette = entities.colors_for(named, colors)
    colors = [palette[name] for name in named] + ([context_color()] if folded else [])
    total = sum(amounts)
    return [segment(name, amount, total, color, None, index)
            for index, (name, amount, color) in enumerate(zip(names, amounts, colors, strict=True))]


def child_ring(data: pd.DataFrame, levels: list[str], value: str, parents: list[dict], total: float) -> list[dict]:
    grouped, ring = totals(data, levels, value), []
    for parent in parents:
        is_child = pd.Series(True, index=grouped.index)
        for column, name in zip(levels[:-1], parent["path"], strict=True):
            is_child &= grouped[column].astype(str) == name
        rows = grouped[is_child]
        colors = tints(parent["color"], len(rows))
        for color, (_, row) in zip(colors, rows.iterrows(), strict=True):
            ring.append(segment(str(row[levels[-1]]), row[value], total, color, parent, len(ring)))
    return ring


def donut_rings(data: pd.DataFrame, label: str | None, value: str, levels: Sequence[str] | None,
                chart: str = "donut", colors: Mapping[str, str] | None = None,
                order: Sequence[str] | None = None) -> list[list[dict]]:
    """Segments per ring, inner to outer; children follow their parent's order and use its tints."""
    levels = list(levels) if levels else [label]
    check_columns(data, levels + [value])
    if not levels or None in levels:
        raise ValueError(f"hairline: {chart}: name the column that labels the segments")
    check_labels(data, levels, chart)
    check_numeric(data, [value], chart)
    if len(levels) > load_tokens()["donut"]["max_levels"]:
        raise ValueError(f"hairline: {chart}: {len(levels)} levels given ({', '.join(levels)}); at most 3 levels fit")
    with errors_named(chart, "donut"):
        rings = [top_ring(data, levels[0], value, fold=len(levels) == 1, colors=colors, order=order)]
        if not rings[0]:
            raise ValueError(f"hairline: {chart}: no values above zero to draw in '{value}'")
        total = sum(item["value"] for item in rings[0])
        for depth in range(1, len(levels)):
            rings.append(child_ring(data, levels[:depth + 1], value, rings[-1], total))
    return rings


def slices_missing(data: pd.DataFrame, levels: Sequence[str], value: str) -> str | None:
    """The caption note naming slices without a value, and those that add up only some of their rows."""
    return missing_notes(missing_cells(data[value], [data[level] for level in levels]))


def donut(data: pd.DataFrame, label: str | None = None, value: str | None = None, *,
          levels: Sequence[str] | None = None, title: str | None = None,
          subtitle: str | None = None, caption: str | None = None, labels: str | None = None, total: bool = True,
          total_label: str | None = None, colors: Mapping[str, str] | None = None,
          order: Sequence[str] | None = None, size: str = "onehalf") -> HairlineFigure:
    """Donut with labels outside (one ring; a key where many small segments would tangle their leaders) or a
    hierarchical key (nested rings); `labels="outside"`, `"key"` or `"ring"` (on the arcs) chooses.

    Without `value`, every row counts once.

    Example::

        discharge = pd.DataFrame({"route": ["Home", "Rehabilitation", "Died"], "patients": [120, 30, 8]})
        hl.donut(discharge, "route", "patients", total_label="patients")
    """
    data, value = with_counts(data, value)
    title = title or titled("by", value=humanise(value), group=joined(levels or [label]))
    rings = donut_rings(data, label, value, levels, colors=colors, order=order)
    mode = labels or ("outside" if len(rings) == 1 else "key")
    if mode not in LABEL_MODES or (mode == "outside" and len(rings) > 1):
        raise ValueError(f"hairline: donut: labels {mode!r} does not fit {len(rings)} ring(s); use "
                         f"{'outside, key or ring' if len(rings) == 1 else 'key or ring'}")
    amounts = [item["value"] for ring in rings for item in ring]
    amount = format_number(sum(item["value"] for item in rings[0]), auto_digits(amounts), current_settings().locale)
    spec = {"rings": rings, "labels": mode, "free": labels is None, "total": amount if total else None,
            "total_label": total_label}
    caption = with_caption(caption, slices_missing(data, levels or [label], value))
    result = figure(title, subtitle=subtitle, caption=caption, size=size)
    result.description = donut_description(rings[0], spec["total"], total_label, current_settings().locale)
    result.draw(0, lambda box, measure, style: donut_drawing(spec, box, measure, style))
    return fit_height(result, shrink=False)
