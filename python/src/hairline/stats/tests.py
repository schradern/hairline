"""Tests and fits the charts compute from raw data, matching R's survdiff, wilcox.test, lm and cor.test."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
import pandas as pd

from hairline.stats.distributions import chi2_sf, t_quantile, t_two_sided
from hairline.stats.rank_sum import exact_applies, exact_p, ranks


def rank_sum_test(first: Sequence[float], second: Sequence[float]) -> dict:
    """Two-sided Wilcoxon rank-sum test: W and p as R's wilcox.test gives them (R 4.6 with ties). Exact for two
    samples below 50, given their ties; otherwise the normal approximation with tie and continuity correction. p is
    NaN when every value ties, which leaves the test undefined."""
    count_x, count_y = len(first), len(second)
    combined = ranks(list(first) + list(second))
    statistic = float(combined[:count_x].sum() - count_x * (count_x + 1) / 2)
    if len(np.unique(combined)) < 2:
        return {"statistic": statistic, "p": math.nan}
    if exact_applies(count_x, count_y):
        return {"statistic": statistic, "p": exact_p(first, second)}
    total = count_x + count_y
    _, ties = np.unique(combined, return_counts=True)
    sigma = math.sqrt(count_x * count_y / 12 * ((total + 1) - (ties ** 3 - ties).sum() / (total * (total - 1))))
    if sigma == 0:
        return {"statistic": statistic, "p": math.nan}
    shift = statistic - count_x * count_y / 2
    z = (shift - math.copysign(0.5, shift) if shift else 0.0) / sigma
    # The two tails as one complementary error function: 1 - cdf would lose a far tail to rounding.
    return {"statistic": statistic, "p": min(1.0, math.erfc(abs(z) / math.sqrt(2)))}


def rank_sum(first: Sequence[float], second: Sequence[float]) -> float:
    """The rank-sum p; NaN when every value ties."""
    return rank_sum_test(first, second)["p"]


def logrank(time: Sequence[float], event: Sequence[int], group: Sequence[str]) -> dict:
    """Log-rank test over all groups (order of appearance): chi-square, degrees of freedom and p. As
    survival::survdiff, only groups with expected events take part, one of them left out of the quadratic form. With
    fewer than two such groups, or a singular variance (every event at one time), the test is undefined: p is NaN."""
    time, event = np.asarray(time, dtype=float), np.asarray(event, dtype=float)
    labels = list(dict.fromkeys(group))
    moments = np.unique(time[event == 1])
    # Each group's number at risk and deaths at every event time, from its sorted times at once: linear in the rows.
    names = np.asarray(list(group), dtype=object)
    at_risk, deaths = np.zeros((len(moments), len(labels))), np.zeros((len(moments), len(labels)))
    for column, label in enumerate(labels):
        member = names == label
        times = np.sort(time[member])
        at_risk[:, column] = len(times) - np.searchsorted(times, moments, side="left")
        dead = np.searchsorted(moments, time[member & (event == 1)])
        deaths[:, column] = np.bincount(dead, minlength=len(moments))
    return logrank_from_counts(at_risk, deaths)


def logrank_from_tables(tables: Sequence[pd.DataFrame]) -> dict:
    """The log-rank test of the curves drawn, from each group's number at risk and events per time: the same test as
    from its rows. Curves of weighted or late-entering people do not hold the counts it needs: p is NaN."""
    undefined = {"chisq": math.nan, "df": len(tables) - 1, "p": math.nan}
    times = [table["time"].to_numpy(dtype=float) for table in tables]
    counts = [table[["at_risk", "events", "censored"]].to_numpy(dtype=float) for table in tables]
    for found in counts:
        left = found[:-1, 0] - found[:-1, 1] - found[:-1, 2]
        if not np.allclose(found, np.round(found)) or not np.allclose(left, found[1:, 0]):
            return undefined
    moments = np.unique(np.concatenate([time[found[:, 1] > 0] for time, found in zip(times, counts, strict=True)]))
    at_risk, deaths = np.zeros((len(moments), len(tables))), np.zeros((len(moments), len(tables)))
    for column, (time, found) in enumerate(zip(times, counts, strict=True)):
        # At risk at a moment: everyone still followed at the group's next time.
        later = np.searchsorted(time, moments, side="left")
        at_risk[:, column] = np.append(found[:, 0], 0.0)[later]
        deaths[np.searchsorted(moments, time[found[:, 1] > 0]), column] = found[found[:, 1] > 0, 1]
    return logrank_from_counts(at_risk, deaths)


def logrank_from_counts(at_risk: np.ndarray, deaths: np.ndarray) -> dict:
    """The test from the number at risk and deaths per event time (rows) and group (columns)."""
    undefined = {"chisq": math.nan, "df": at_risk.shape[1] - 1, "p": math.nan}
    if not len(at_risk):
        return undefined
    n, d = at_risk.sum(axis=1), deaths.sum(axis=1)
    share = at_risk / n[:, None]
    expected = (d[:, None] * share).sum(axis=0)
    observed_minus_expected = deaths.sum(axis=0) - expected
    weight = np.where(n > 1, d * (n - d) / np.maximum(n - 1, 1), 0.0)
    variance = np.diag((weight[:, None] * share).sum(axis=0)) - (share * weight[:, None]).T @ share
    kept = np.flatnonzero(expected > 0)
    if len(kept) < 2:
        return undefined
    used = kept[1:]
    try:
        statistic = float(observed_minus_expected[used] @ np.linalg.solve(variance[np.ix_(used, used)],
                                                                          observed_minus_expected[used]))
    except np.linalg.LinAlgError:
        return undefined
    return {"chisq": statistic, "df": len(used), "p": chi2_sf(statistic, len(used))}


def linear_fit(x: Sequence[float], y: Sequence[float]) -> dict:
    """Ordinary least squares with the slope's standard error and what the 95 % band of the mean needs."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    count, mean_x = len(x), x.mean()
    spread = ((x - mean_x) ** 2).sum()
    slope = ((x - mean_x) * (y - y.mean())).sum() / spread
    intercept = y.mean() - slope * mean_x
    residual = math.sqrt(((y - intercept - slope * x) ** 2).sum() / (count - 2))
    return {"slope": float(slope), "intercept": float(intercept), "slope_se": residual / math.sqrt(spread),
            "residual": residual, "count": count, "mean_x": float(mean_x), "spread": float(spread),
            "t": t_quantile(0.975, count - 2)}


def fit_band(fit: dict, xs: Sequence[float]) -> tuple[list[float], list[float], list[float]]:
    """Fitted values and the 95 % confidence band of the mean at `xs`."""
    centre = [fit["intercept"] + fit["slope"] * x for x in xs]
    half = [fit["t"] * fit["residual"] * math.sqrt(1 / fit["count"] + (x - fit["mean_x"]) ** 2 / fit["spread"])
            for x in xs]
    pairs = list(zip(centre, half, strict=True))
    return centre, [value - spread for value, spread in pairs], [value + spread for value, spread in pairs]


def pearson(x: Sequence[float], y: Sequence[float]) -> tuple[float, float]:
    """Correlation and its two-sided p (t test with n - 2 degrees of freedom)."""
    r = float(np.corrcoef(np.asarray(x, dtype=float), np.asarray(y, dtype=float))[0, 1])
    count = len(x)
    if abs(r) >= 1:
        return r, 0.0
    statistic = r * math.sqrt((count - 2) / (1 - r * r))
    return r, t_two_sided(statistic, count - 2)


PERFECT_FIT = 1e-12


def spearman(x: Sequence[float], y: Sequence[float]) -> tuple[float, float]:
    return pearson(ranks(x), ranks(y))


def egger(estimate: Sequence[float], se: Sequence[float]) -> float:
    """Egger's test for funnel asymmetry: p of the intercept when estimate / se is regressed on 1 / se. NaN
    (undefined) with fewer than three studies, one standard error for all, or a perfect fit."""
    se = np.asarray(se, dtype=float)
    if len(se) < 3 or len(np.unique(se)) < 2:
        return math.nan
    precision, standardised = 1 / se, np.asarray(estimate, dtype=float) / se
    fit = linear_fit(precision, standardised)
    intercept_se = fit["residual"] * math.sqrt(1 / fit["count"] + fit["mean_x"] ** 2 / fit["spread"])
    # A perfect fit leaves no residual to test against; float noise (1e-17) is none either.
    if fit["residual"] <= PERFECT_FIT * float(np.abs(standardised).max()):
        return math.nan
    return t_two_sided(fit["intercept"] / intercept_se, fit["count"] - 2)


def kruskal_test(samples: Sequence[Sequence[float]]) -> dict:
    """Kruskal–Wallis test over two or more samples, with the tie correction (as R's kruskal.test): H, degrees of
    freedom and p; H and p are NaN when every value ties."""
    sizes, df = [len(sample) for sample in samples], len(samples) - 1
    combined = ranks([value for sample in samples for value in sample])
    total, bounds = sum(sizes), np.cumsum([0, *sizes])
    statistic = 12 / (total * (total + 1)) * sum(combined[start:end].sum() ** 2 / (end - start)
                                                 for start, end in zip(bounds[:-1], bounds[1:], strict=True))
    statistic -= 3 * (total + 1)
    _, ties = np.unique(combined, return_counts=True)
    correction = 1 - (ties ** 3 - ties).sum() / (total ** 3 - total)
    if correction == 0:
        return {"statistic": math.nan, "df": df, "p": math.nan}
    statistic = float(statistic / correction)
    return {"statistic": statistic, "df": df, "p": chi2_sf(statistic, df)}


def kruskal(samples: Sequence[Sequence[float]]) -> float:
    """The Kruskal–Wallis p; NaN when every value ties."""
    return kruskal_test(samples)["p"]


def chi_square_test(counts: Sequence[Sequence[float]]) -> dict:
    """Pearson χ² test of independence on a table of counts, without continuity correction: χ², degrees of freedom
    and p."""
    observed = np.asarray(counts, dtype=float)
    expected = np.outer(observed.sum(axis=1), observed.sum(axis=0)) / observed.sum()
    used = expected > 0
    statistic = float(((observed[used] - expected[used]) ** 2 / expected[used]).sum())
    df = (observed.shape[0] - 1) * (observed.shape[1] - 1)
    return {"statistic": statistic, "df": df, "p": chi2_sf(statistic, df)}


FISHER_TOLERANCE = 1 + 1e-7  # as R's fisher.test: tables as likely as the observed one, within float noise
SPARSE_EXPECTED = 5


def fisher_exact(table: np.ndarray) -> float:
    """Two-sided Fisher's exact p for a 2 × 2 table: the probability of every table with the same margins that is
    no more likely than the observed one (as R's fisher.test)."""
    (first, second), (third, _) = table.astype(int)
    row, column, total = first + second, first + third, int(table.sum())

    def chance(count: int) -> float:
        return math.exp(math.lgamma(row + 1) + math.lgamma(total - row + 1) + math.lgamma(column + 1)
                        + math.lgamma(total - column + 1) - math.lgamma(total + 1) - math.lgamma(count + 1)
                        - math.lgamma(row - count + 1) - math.lgamma(column - count + 1)
                        - math.lgamma(total - row - column + count + 1))
    observed = chance(first)
    tables = range(max(0, column - (total - row)), min(row, column) + 1)
    return min(1.0, sum(chance(count) for count in tables if chance(count) <= observed * FISHER_TOLERANCE))


def contingency_test(counts: Sequence[Sequence[float]]) -> dict | None:
    """The test for a table of counts, after dropping categories and groups without any count: Fisher's exact test
    for a 2 × 2 table with an expected count below 5, where χ² is unreliable, Pearson's χ² otherwise. None when
    fewer than two categories or groups remain."""
    observed = np.asarray(counts, dtype=float)
    observed = observed[observed.sum(axis=1) > 0][:, observed.sum(axis=0) > 0] if observed.size else observed
    if observed.ndim != 2 or min(observed.shape) < 2:
        return None
    expected = np.outer(observed.sum(axis=1), observed.sum(axis=0)) / observed.sum()
    if observed.shape == (2, 2) and (expected < SPARSE_EXPECTED).any():
        return {"method": "Fisher's exact test", "statistic": math.nan, "df": None, "p": fisher_exact(observed)}
    return {"method": "Chi-squared", **chi_square_test(observed)}


def sparse_cells(counts: Sequence[Sequence[float]]) -> tuple[int, int]:
    """The cells of a table of counts whose expected count is below 5, and all its cells, after dropping categories
    and groups without any count."""
    observed = np.asarray(counts, dtype=float)
    observed = observed[observed.sum(axis=1) > 0][:, observed.sum(axis=0) > 0]
    expected = np.outer(observed.sum(axis=1), observed.sum(axis=0)) / observed.sum()
    return int((expected < SPARSE_EXPECTED).sum()), int(expected.size)


def chi_square(counts: Sequence[Sequence[float]]) -> float:
    return chi_square_test(counts)["p"]
