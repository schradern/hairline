"""The exact Wilcoxon rank-sum test for two small samples, as R's wilcox.test computes it (R 4.6 with ties): the
distribution of W over every way to split the pooled ranks, the two-sided p and the interval of the shift."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from functools import lru_cache

import numpy as np

EXACT_BELOW = 50
TAIL = 0.025
TOLERANCE = 10 * np.finfo(float).eps


def ranks(values: Sequence[float]) -> np.ndarray:
    """Ranks with ties sharing their average rank."""
    data = np.asarray(values, dtype=float)
    order = np.argsort(data, kind="mergesort")
    result = np.empty(len(data))
    position = 0
    while position < len(data):
        end = position
        while end + 1 < len(data) and data[order[end + 1]] == data[order[position]]:
            end += 1
        result[order[position:end + 1]] = (position + end) / 2 + 1
        position = end + 1
    return result


def exact_applies(count_x: int, count_y: int) -> bool:
    """Both samples hold values and fewer than 50 of them: the rule of R's wilcox.test."""
    return 0 < count_x < EXACT_BELOW and 0 < count_y < EXACT_BELOW


def tied(first: Sequence[float], second: Sequence[float]) -> bool:
    values = [*first, *second]
    return len(set(values)) < len(values)


@lru_cache(maxsize=256)
def rank_sum_counts(count_x: int, count_y: int) -> tuple[int, ...]:
    """Without ties: how many of the equally likely orderings of two samples give each W from 0 to count_x *
    count_y, the coefficients of the Gaussian binomial, product over i of (1 - q^(count_y + i)) / (1 - q^i), in
    whole numbers."""
    size = count_x * count_y + 1
    counts = [1] + [0] * (size - 1)
    for i in range(1, count_x + 1):
        for k in range(size - 1, count_y + i - 1, -1):
            counts[k] -= counts[k - count_y - i]
        for k in range(i, size):
            counts[k] += counts[k - i]
    return tuple(counts)


def rank_sum_interval_rank(count_x: int, count_y: int) -> int:
    """Without ties: the rank of the pairwise differences that bounds the exact 95 % interval of the shift, the
    smallest W whose lower tail is above 2.5 % (1 in 40, compared in whole numbers). 0 when even W = 0 is more
    likely than that: the samples are too small for a 95 % interval."""
    counts, total = rank_sum_counts(count_x, count_y), math.comb(count_x + count_y, count_x)
    reached = 0
    for statistic, count in enumerate(counts):
        reached += count
        if 40 * reached > total:
            return statistic
    return len(counts) - 1


def conditional_tails(pooled: np.ndarray, count_x: int) -> tuple[float, float]:
    """P(W <= w) and P(W >= w) for the rank sum of the first `count_x` of the `pooled` ranks, among every choice of
    `count_x` of them: exact given the ties. Ranks are doubled to whole numbers (a tie's average rank ends in .5);
    row j of the table counts the choices of j ranks by their doubled sum."""
    doubled = np.rint(2 * pooled).astype(int)
    observed = int(doubled[:count_x].sum())
    size = int(np.sort(doubled)[-count_x:].sum()) + 1
    table = np.zeros((count_x + 1, size))
    table[0, 0] = 1
    for rank in doubled:
        table[1:, rank:] += table[:-1, :size - rank]
    chosen = np.cumsum(table[count_x])
    below = chosen[observed - 1] if observed else 0.0
    return float(chosen[observed] / chosen[-1]), float((chosen[-1] - below) / chosen[-1])


def exact_p(first: Sequence[float], second: Sequence[float]) -> float:
    """The exact two-sided p: twice the smaller tail, at most 1."""
    count_x, count_y = len(first), len(second)
    pooled = ranks([*first, *second])
    if tied(first, second):
        return min(1.0, 2 * min(conditional_tails(pooled, count_x)))
    statistic = round(pooled[:count_x].sum() - count_x * (count_x + 1) / 2)
    nearer = min(statistic, count_x * count_y - statistic)
    return min(1.0, 2 * sum(rank_sum_counts(count_x, count_y)[:nearer + 1]) / math.comb(count_x + count_y, count_x))


def first_above(tail: Callable[[int], float], count: int) -> int:
    """The first of `count` positions whose tail is above 2.5 %, by bisection (the tail grows along them); `count`
    when none is."""
    low, high = 0, count
    while low < high:
        middle = (low + high) // 2
        if tail(middle) > TAIL + TOLERANCE:
            high = middle
        else:
            low = middle + 1
    return low


def tied_interval(first: np.ndarray, second: np.ndarray, differences: np.ndarray) -> tuple[float, float]:
    """With ties: the exact 95 % interval of the shift, the sorted pairwise `differences` between which the test of
    that shift is not rejected in either tail. NaN on both sides when the samples are too small for one."""
    count_x, last = len(first), len(differences) - 1

    def tail(shift: float, upper: bool) -> float:
        return conditional_tails(ranks(np.concatenate([first - shift, second])), count_x)[1 if upper else 0]

    if tail(differences[0] - 1, True) > TAIL + TOLERANCE or tail(differences[-1] + 1, False) > TAIL + TOLERANCE:
        return math.nan, math.nan
    middles = (differences[:-1] + differences[1:]) / 2
    low = first_above(lambda k: tail(middles[k], True), last)
    high = last - first_above(lambda k: tail(middles[last - 1 - k], False), last)
    return float(differences[low]), float(differences[high])
