"""Arc diagram: nodes on a baseline, arcs above joining each pair, width by value, one hue."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

from hairline.charts.arcs_geometry import arcs_drawing
from hairline.charts.common import flow_rows, flows_missing, humanise, joined, titled, with_caption, with_counts
from hairline.charts.diagrams_alt import arcs_description
from hairline.charts.tips import amount_text
from hairline.drawing import fit_height
from hairline.figure import HairlineFigure, figure
from hairline.marks import lone_color
from hairline.numbers import auto_digits, fixed_text, word
from hairline.settings import current_settings


def arcs_spec(data: pd.DataFrame, source: str, target: str, value: str | None,
              order: Sequence[str] | None = None, key_title: str | None = None) -> dict:
    """Nodes in order of first appearance (or `order`) and one link per pair with its summed value; the width
    key's title is `key_title`, the value's name or the locale's word for a count."""
    title = key_title or (humanise(value) if value else word("people"))
    data, value = with_counts(data, value)
    rows, names = flow_rows(data, source, target, value, "arcs", order)
    totals: dict[tuple[str, str], float] = {}
    directions: dict[tuple[str, str], set] = {}
    for first, second, amount in zip(rows[source].astype(str), rows[target].astype(str), rows[value], strict=True):
        # An arc has no direction: A → B and B → A share one arc, so they add up rather than overlap.
        key = (first, second) if names.index(first) <= names.index(second) else (second, first)
        totals[key] = totals.get(key, 0.0) + float(amount)
        directions.setdefault(key, set()).add((first, second))
    amounts = [amount for amount in totals.values() if amount > 0]
    digits = auto_digits(amounts)
    links = [{"source": first, "target": second, "value": amount,
              "value_text": amount_text(amount, digits), "pair": pair_text(directions[(first, second)])}
             for (first, second), amount in totals.items() if amount > 0]
    return {"nodes": names, "links": links, "color": lone_color(), "key": arcs_key(amounts, digits),
            "key_title": title}


def pair_text(directions: set) -> str:
    """'A → B' for one direction, 'A ↔ B' when the arc carries both."""
    (first, second), *rest = sorted(directions)
    return f"{first} ↔ {second}" if rest else f"{first} → {second}"


def arcs_key(amounts: list[float], digits: int) -> list[dict]:
    """Key widths for the largest link, half of it and the smallest, each once and above zero, in the data's
    decimals (half of a largest link of 1 is 0.5, not 0)."""
    largest = max(amounts)
    half = float(fixed_text(largest / 2, digits))
    shown = sorted({value for value in (largest, half, min(amounts)) if value > 0})
    return [{"value": value, "text": amount_text(value, digits)} for value in shown]


def arcs(data: pd.DataFrame, source: str, target: str, value: str | None = None, *, title: str | None = None,
         subtitle: str | None = None, caption: str | None = None, order: Sequence[str] | None = None,
         size: str = "onehalf", key_title: str | None = None) -> HairlineFigure:
    """Flows between nodes as arcs above a baseline; without `value` each row counts once. `key_title` names the
    width key (the value's name, or "Count").

    Example::

        moves = pd.DataFrame({"origin": ["ICU", "Ward"], "destination": ["Ward", "Home"], "patients": [40, 65]})
        hl.arcs(moves, "origin", "destination", "patients")
    """
    spec = arcs_spec(data, source, target, value, order, key_title)
    label = humanise(value) if value else word("count_column")
    missing = flows_missing(data, [source, target], value) if value else None
    result = figure(title or titled("from_to", value=label, source=joined([source]), target=joined([target])),
                    subtitle=subtitle, caption=with_caption(caption, missing), size=size)
    result.description = arcs_description(spec, current_settings().locale)
    result.draw(0, lambda box, measure, style: arcs_drawing(spec, box, measure, style))
    return fit_height(result)
