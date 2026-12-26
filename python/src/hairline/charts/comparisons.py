"""compare=: each group against a reference group or the group before it, written as numbers beside the others
(never over the data): the difference with its 95 % CI and p, the test named in the caption. The test follows the
chart's centre: with the median the Hodges–Lehmann shift (distribution-free CI) and the Wilcoxon rank-sum p, with the
mean alone the difference in means and Welch's t-test. The R package mirrors this in comparisons.R."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import numpy as np

from hairline.charts.summaries import DASH, Numbers, Writer
from hairline.numbers import format_p, snap_noise, word
from hairline.stats.distributions import t_quantile, t_two_sided
from hairline.stats.rank_sum import exact_applies, rank_sum_interval_rank, tied, tied_interval
from hairline.stats.tests import rank_sum

ADJACENT = "adjacent"
# The normal quantile of a two-sided 95 % interval, as R's qnorm(0.975).
Z_975 = 1.959963984540054
# Pairwise differences the shift writes out at most (two groups of 3,000 values); beyond, it finds the few it needs.
MAX_PAIRS = 9_000_000
HALVINGS = 100
# Decimals a difference may take beyond the chart's, and beyond those to show a limit near 0 as other than 0.
MOST_MORE, MORE_FOR_ZERO = 6, 2


def check_compare(compare: str | None, names: Sequence[str], chart: str) -> str | None:
    """A group to compare against, or "adjacent"; None compares nothing."""
    if compare is None:
        return None
    compare = str(compare)
    if compare == "all":
        raise ValueError(f"hairline: {chart}: compare='all' would need a number for every pair, which no row can "
                         f"hold; compare against one group (compare={names[0]!r}) or 'adjacent'")
    if compare != ADJACENT and compare not in names:
        raise ValueError(f"hairline: {chart}: compare names {compare!r}, which is not a group; use 'adjacent' or one "
                         f"of: {', '.join(names)}")
    return compare


def compare_method(marks: Sequence[str]) -> str:
    """'means' when the chart's centre is the mean alone, 'shift' (rank-based) otherwise."""
    return "means" if "mean" in marks and "median" not in marks else "shift"


def variance(values: np.ndarray) -> float:
    """The sample variance, exactly 0 for equal values: the mean of many 0.1 is not quite 0.1, and that noise alone
    would give two equal groups a p value."""
    return float(np.var(values, ddof=1)) if np.ptp(values) > 0 else 0.0


def welch(first: np.ndarray, second: np.ndarray) -> dict:
    """Difference in means (first minus second) with Welch's 95 % CI and two-sided p; NaN where a group has fewer
    than two values or neither varies."""
    count_x, count_y = len(first), len(second)
    difference = float(np.mean(first) - np.mean(second))
    if count_x < 2 or count_y < 2:
        return {"estimate": difference, "low": math.nan, "high": math.nan, "p": math.nan}
    share_x, share_y = variance(first) / count_x, variance(second) / count_y
    error = math.sqrt(share_x + share_y)
    if error == 0:
        return {"estimate": difference, "low": math.nan, "high": math.nan, "p": math.nan}
    freedom = (share_x + share_y) ** 2 / (share_x ** 2 / (count_x - 1) + share_y ** 2 / (count_y - 1))
    half = t_quantile(0.975, freedom) * error
    p = t_two_sided(difference / error, freedom)
    return {"estimate": difference, "low": difference - half, "high": difference + half, "p": min(1.0, p)}


def ranked_difference(first: np.ndarray, second: np.ndarray, rank: int) -> float:
    """The `rank`-th smallest (from 1) of every pairwise difference first - second of two sorted samples, without
    writing them all out: the interval that holds it is halved, counting the differences up to the middle, and the
    result is the difference of two values that lies in it."""
    def up_to(limit: float) -> int:
        return int((len(second) - np.searchsorted(second, first - limit, side="left")).sum())
    low, high = float(first[0] - second[-1]), float(first[-1] - second[0])
    if up_to(low) >= rank:
        return low
    for _ in range(HALVINGS):
        middle = (low + high) / 2
        if not low < middle < high:
            break
        if up_to(middle) >= rank:
            high = middle
        else:
            low = middle
    nearest = np.searchsorted(second, first - low, side="left") - 1
    found = (first - second[np.maximum(nearest, 0)])[nearest >= 0]
    found = found[found > low]
    return float(found.min()) if len(found) else high


def large_shift(first: np.ndarray, second: np.ndarray, p: float) -> dict:
    """shift() for two large samples: the middle difference and the interval's two, each found on its own."""
    first, second = np.sort(first), np.sort(second)
    pairs = len(first) * len(second)
    rank = math.floor(pairs / 2 - Z_975 * math.sqrt(pairs * (len(first) + len(second) + 1) / 12))
    middles = {(pairs + 1) // 2, pairs // 2 + 1}
    return {"estimate": sum(ranked_difference(first, second, middle) for middle in middles) / len(middles),
            "low": ranked_difference(first, second, rank) if rank >= 1 else math.nan,
            "high": ranked_difference(first, second, pairs - rank + 1) if rank >= 1 else math.nan, "p": p}


def shift(first: np.ndarray, second: np.ndarray) -> dict:
    """Hodges–Lehmann shift (first minus second): the median of every pairwise difference, its distribution-free 95 %
    CI between two of those differences (Bauer 1972) and the rank-sum p. As R's wilcox.test, the interval is exact
    for two samples below 50, else from the normal approximation; samples too small for a 95 % interval have
    none."""
    count_x, count_y = len(first), len(second)
    pairs = count_x * count_y
    p = rank_sum(first, second)
    if pairs > MAX_PAIRS:
        return large_shift(first, second, p)
    differences = np.sort(np.subtract.outer(first, second).ravel())
    estimate = float(np.median(differences))
    exact = exact_applies(count_x, count_y)
    if exact and tied(first.tolist(), second.tolist()):
        low, high = tied_interval(first, second, differences)
        return {"estimate": estimate, "low": low, "high": high, "p": p}
    rank = rank_sum_interval_rank(count_x, count_y) if exact else math.floor(
        pairs / 2 - Z_975 * math.sqrt(pairs * (count_x + count_y + 1) / 12))
    if rank < 1:
        return {"estimate": estimate, "low": math.nan, "high": math.nan, "p": p}
    return {"estimate": estimate, "low": float(differences[rank - 1]), "high": float(differences[pairs - rank]),
            "p": p}


def p_text(value: float, locale: str | None = None) -> str:
    """A p as a key number's value: '0.004', '< 0.001'; a dash where the test is undefined."""
    if math.isnan(value):
        return DASH
    return format_p(value, locale).removeprefix("p ").removeprefix("= ")


def told_apart(values: Sequence[float], texts: Sequence[str]) -> bool:
    """Whether an estimate reads unlike each limit it differs from."""
    return all(texts[0] != text or values[0] == value for value, text in zip(values[1:], texts[1:], strict=True))


def limits_off_zero(values: Sequence[float], texts: Sequence[str], zero: str) -> bool:
    """Whether no limit other than 0 reads as 0."""
    return all(value == 0 or text != zero for value, text in zip(values[1:], texts[1:], strict=True))


def interval_texts(values: Sequence[float], write: Writer, closer: Callable[[int], Writer] | None = None) -> list[str]:
    """An estimate and its limits as `write` writes them, or with the fewest decimals more that keep them apart and
    a limit near 0 from reading as 0: 0.6 [0.1; 1.2], not 1 [0; 1]. Without `closer` the decimals stay."""
    if closer is None:
        return [write(value) for value in values]
    first, found = 0, None
    for more in range(MOST_MORE + 1):
        writer = closer(more) if more else write
        texts = [writer(value) for value in values]
        if found is None and told_apart(values, texts):
            first, found = more, texts
        if found is None:
            continue
        if limits_off_zero(values, texts, writer(0.0)):
            return texts
        if more - first == MORE_FOR_ZERO:
            break
    return found or [write(value) for value in values]


def difference_text(found: dict, numbers: Numbers, method: str) -> str:
    means = method == "means"
    write, closer = numbers.mean if means else numbers.quantile, numbers.closer
    if math.isnan(found["low"]):
        return write(found["estimate"])
    values = [snap_noise(found[key]) for key in ("estimate", "low", "high")]
    texts = interval_texts(values, write, None if closer is None else lambda more: closer(more, means))
    return f"{texts[0]} [{texts[1]}; {texts[2]}]"


def comparison_pairs(groups: Sequence[tuple[str, np.ndarray]], compare: str, method: str, numbers: Numbers,
                     locale: str | None = None) -> dict[str, list[list[str]]]:
    """Each group's Δ and p as key-number pairs, in the groups' order: against the reference ('Reference' on its own
    row) or against the group before it (a dash on the first). A reference absent here leaves dashes."""
    values = dict(groups)
    label = word("difference", locale)
    found = {}
    for index, (name, data) in enumerate(groups):
        other = (groups[index - 1][0] if index else None) if compare == ADJACENT else compare
        if compare != ADJACENT and name == compare:
            found[name] = [[label, word("reference_group", locale)], ["p", DASH]]
        elif other is None or other not in values or not len(data) or not len(values[other]):
            found[name] = [[label, DASH], ["p", DASH]]
        else:
            test = (welch if method == "means" else shift)(np.asarray(data, float), np.asarray(values[other], float))
            found[name] = [[label, difference_text(test, numbers, method)], ["p", p_text(test["p"], locale)]]
    return found


def compare_caption(compare: str, method: str, comparisons: int, locale: str | None = None) -> str:
    """The test named for the caption, and that several p values are not adjusted."""
    against = word("against_previous", locale) if compare == ADJACENT else word("against_group", locale,
                                                                                  name=compare)
    text = word(f"compare_{method}", locale, against=against)
    return f"{text} {word('unadjusted', locale)}" if comparisons > 1 else text


def compared_sections(rows: list[dict], values: dict, compare: str, method: str, numbers: Numbers,
                      shown: dict | None = None) -> int:
    """Rows drawn in sections (spread, dot plot blocks): each section's groups compared within it, in row order,
    their Δ and p added to each row's pairs; returns the number of comparisons. `shown` names a row's group where
    its key differs (a facet's "2025 · Unit A" is the group "Unit A")."""
    shown = shown or {}
    count = 0
    for section in dict.fromkeys(row.get("section") for row in rows):
        members = [row for row in rows if row.get("section") == section]
        groups = [(shown.get(row["name"], row["name"]), values[row["name"]]) for row in members]
        found = comparison_pairs(groups, compare, method, numbers)
        for row, (name, _) in zip(members, groups, strict=True):
            row["pairs"] = row["pairs"] + found[name]
        count += sum(text != DASH and text != word("reference_group") for _, text in
                     (found[name][0] for name, _ in groups))
    return count


def section_comparisons(rows: list[dict], values: dict, compare: str | None, marks: Sequence[str], numbers: Numbers,
                        chart: str, group_names: dict | None = None) -> str | None:
    """Each row's Δ and p against `compare` within its section, added to its numbers; the caption note naming the
    test. None without compare."""
    group_names = dict(group_names or {})
    names = list(dict.fromkeys(group_names.get(row["name"], row["name"]) for row in rows))
    compare = check_compare(compare, names, chart)
    if compare is None:
        return None
    method = compare_method(marks)
    count = compared_sections(rows, values, compare, method, numbers, group_names)
    return compare_caption(compare, method, count)
