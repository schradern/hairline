"""Formatted summaries for study tables and values: the shared digits rule, median (IQR), mean (SD), n (%)."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence

import numpy as np

from hairline.numbers import auto_digits, format_number, format_percent, quantile_places, snap_noise, word
from hairline.stats.density import quantiles
from hairline.study.checks import counted_text
from hairline.tokens import load_tokens

STAT_LABELS = {"median_iqr": "median (IQR)", "mean_sd": "mean (SD)", "range": "range", "n_missing": "missing"}
EMPTY = "–"
STAT_KEYS = {"median_iqr": ("median", "q1", "q3"), "mean_sd": ("mean", "sd"), "range": ("min", "max"),
             "n_missing": ()}


def stat_label(stat: str, locale: str | None = None) -> str:
    """A statistic's name in a table row: 'median (IQR)', 'Median (IQR)' in de."""
    return word(f"study_{stat}", locale)


def check_stats(stats: tuple[str, ...]) -> None:
    if not stats:
        raise ValueError(f"hairline: study: stats is empty; use one or more of {', '.join(STAT_LABELS)}")
    for name in stats:
        if name not in STAT_LABELS:
            raise ValueError(f"hairline: study: unknown statistic {name!r}; use one of {', '.join(STAT_LABELS)}")


def digits_for(values: np.ndarray) -> int:
    return auto_digits(values)


def summary_numbers(values: np.ndarray, stats: tuple[str, ...], missing: int) -> dict:
    """The unrounded quantities behind the statistics: n and missing, then each statistic's own (NaN without
    values)."""
    found: dict = {"n": len(values), "missing": missing}
    for stat in stats:
        found.update(dict.fromkeys(STAT_KEYS[stat], math.nan))
        if not len(values):
            continue
        if stat == "median_iqr":
            found["q1"], found["median"], found["q3"] = quantiles(values, [0.25, 0.5, 0.75])
        elif stat == "mean_sd":
            found["mean"] = float(np.mean(values))
            found["sd"] = float(np.std(values, ddof=1)) if len(values) > 1 else math.nan  # undefined for one value
        elif stat == "range":
            found["min"], found["max"] = float(np.min(values)), float(np.max(values))
    return found


def mean_text(mean: float, digits: int, whole: bool) -> str:
    """The mean, with one more decimal when the variable holds whole numbers."""
    if math.isnan(mean):
        return EMPTY
    return format_number(snap_noise(mean), digits + (1 if whole else 0))


def summary_text(found: dict, stat: str, digits: int, whole: bool = False, halves: bool | None = None) -> str:
    """One statistic as text from summary_numbers(); `whole` (the variable holds whole numbers) gives means one more
    decimal, and `halves` (as `whole` by default) a median between two of them."""
    halves = whole if halves is None else halves
    if stat == "n_missing":
        return format_number(found["missing"], 0)
    if not found["n"]:
        return EMPTY

    def number(value: float) -> str:
        # Snap away float noise first: R and numpy reach the same quantile by different arithmetic.
        return format_number(snap_noise(value), quantile_places(value, digits, halves))
    if stat == "median_iqr":
        return f"{number(found['median'])} ({number(found['q1'])}{EMPTY}{number(found['q3'])})"
    if stat == "mean_sd":
        places = digits + (1 if whole else 0)
        return f"{mean_text(found['mean'], digits, whole)} ({format_number(snap_noise(found['sd']), places)})"
    return f"{number(found['min'])}{EMPTY}{number(found['max'])}"


def count_share(count: int, total: int) -> str:
    """'42 (23.3%)'; the share of the non-missing values in that column."""
    share = format_percent(count / total, load_tokens()["study"]["percent_digits"]) if total else EMPTY
    return f"{format_number(count, 0)} ({share})"


def share_of(count: int, total: int) -> float:
    return count / total if total else math.nan


def listed(items: list[str], locale: str | None = None) -> str:
    """'a, b and c', 'a, b und c' in de."""
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {word('and', locale)} {items[-1]}"


def unit_nouns(unit: str | Sequence[str]) -> tuple[str, str]:
    """What a row is, (singular, plural): a pair as given, or one plural noun whose singular drops a final s
    ('patients': '1 patient', '2 patients')."""
    if isinstance(unit, str) and unit:
        return (unit[:-1] if re.search(r"[^s]s$", unit) else unit), unit
    if not isinstance(unit, str) and isinstance(unit, Sequence) and len(unit) == 2 \
            and all(isinstance(noun, str) and noun for noun in unit):
        return unit[0], unit[1]
    raise ValueError(f"hairline: study: unit must be a plural noun ('patients') or a singular and plural pair "
                     f"(('mouse', 'mice')); got {unit!r}")


def left_out_text(rows: dict, nouns: tuple[str, str], in_overall: bool = False) -> str:
    """' 39 of 40 participants; 1 without a value was left out.' from a result's rows, in the session's locale;
    empty when none were. With `in_overall`, rows without a group or in other groups are not left out (they count in
    Overall)."""
    counts = [(count, word(f"study_without_{role}")) for role, count in rows["missing"].items()
              if not (in_overall and role == "group")]
    counts.append((0 if in_overall else rows.get("other_groups", 0), word("study_other_groups")))
    lead = word("study_of_total", analysed=format_number(rows["analysed"], 0), total=counted_text(rows["total"], nouns))
    return parts_text(counts, lead, "study_left_out")


def overall_only_text(rows: dict, overall: str) -> str:
    """' 1 without a group is counted in Overall only.'; empty when every row is in a group of the study."""
    counts = [(rows["missing"].get("group", 0), word("study_without_group")),
              (rows.get("other_groups", 0), word("study_other_groups"))]
    return parts_text(counts, "", "study_overall_only", overall=overall)


def parts_text(counts: list[tuple[int, str]], lead: str, key: str, **fields: str) -> str:
    """'<lead> 2 without a value and 1 without a group were left out.' over the nonzero counts, from the words
    `<key>_one` and `<key>_many`; empty without any."""
    shown = [(count, what) for count, what in counts if count]
    if not shown:
        return ""
    items = listed([f"{format_number(count, 0)} {what}" for count, what in shown])
    number = "one" if sum(count for count, _ in shown) == 1 else "many"
    return f"{lead} {word(f'{key}_{number}', items=items, **fields)}."
