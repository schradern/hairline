"""Pooling the studies of a forest plot by inverse variance: a fixed effect, or random effects with tau² by REML
(as metafor's rma() estimates it by default). Each study's standard error comes from its 95 % interval, on the log
scale for ratios. Heterogeneity is Cochran's Q with its p and Higgins' I² = (Q - df) / Q."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from hairline.stats.distributions import chi2_sf

METHODS = ("fixed", "random")
Z_975 = 1.959963984540054
# The grid tau² is searched on: up to this many times the largest variance at hand, over this many powers of ten.
GRID_REACH = 10.0
GRID_DECADES = 10
GRID_STEPS = 200
HALVINGS = 60


def study_scale(estimates: Sequence[float], lows: Sequence[float], highs: Sequence[float],
                ratio: bool) -> tuple[np.ndarray, np.ndarray]:
    """Each study's effect and variance on the scale the pooling works on (log for ratios)."""
    to_scale = np.log if ratio else np.asarray
    effects = np.asarray(to_scale(np.asarray(estimates, dtype=float)), dtype=float)
    spread = (np.asarray(to_scale(np.asarray(highs, dtype=float)), dtype=float)
              - np.asarray(to_scale(np.asarray(lows, dtype=float)), dtype=float)) / (2 * Z_975)
    return effects, spread ** 2


def reml_likelihood(tau2: float, effects: np.ndarray, variances: np.ndarray) -> float:
    """The restricted log-likelihood of tau², without its constant."""
    weights = 1 / (variances + tau2)
    centre = (weights * effects).sum() / weights.sum()
    return float(-0.5 * (np.log(variances + tau2).sum() + math.log(weights.sum())
                         + (weights * (effects - centre) ** 2).sum()))


def reml_score(tau2: float, effects: np.ndarray, variances: np.ndarray) -> float:
    """The slope of the restricted log-likelihood at tau²."""
    weights = 1 / (variances + tau2)
    total = weights.sum()
    centre = (weights * effects).sum() / total
    return float(0.5 * ((weights ** 2 * (effects - centre) ** 2).sum() - total + (weights ** 2).sum() / total))


def reml_tau2(effects: np.ndarray, variances: np.ndarray) -> float:
    """The between-study variance by restricted maximum likelihood, never below zero. The likelihood can have a
    second, lower peak at zero, so it is read on a grid from zero to well past any plausible value, and the peak
    beside the best point is found by halving the interval in which its slope changes sign."""
    top = GRID_REACH * max(float(np.var(effects, ddof=1)), float(variances.max()))
    grid = [0.0, *(top * 10.0 ** (-GRID_DECADES * (1 - step / (GRID_STEPS - 1))) for step in range(GRID_STEPS))]
    heights = [reml_likelihood(point, effects, variances) for point in grid]
    best = int(np.argmax(heights))
    rising = reml_score(grid[best], effects, variances) > 0
    low, high = (grid[best], grid[min(best + 1, GRID_STEPS)]) if rising else (grid[max(best - 1, 0)], grid[best])
    for _ in range(HALVINGS):
        middle = (low + high) / 2
        if reml_score(middle, effects, variances) > 0:
            low = middle
        else:
            high = middle
    found = (low + high) / 2
    return found if reml_likelihood(found, effects, variances) > heights[0] else 0.0


def pool(estimates: Sequence[float], lows: Sequence[float], highs: Sequence[float], method: str,
         ratio: bool) -> dict:
    """The pooled estimate and 95 % interval (back on the ratio scale for ratios), tau² (0 for a fixed effect),
    Q with its degrees of freedom and p, I², and each study's share of the weight."""
    if method not in METHODS:
        raise ValueError(f"hairline: forest: pooled {method!r} must be 'fixed', 'random' or a mapping of estimate, "
                         f"low and high")
    effects, variances = study_scale(estimates, lows, highs, ratio)
    if len(effects) < 2:
        raise ValueError("hairline: forest: pooling needs at least two studies")
    if not (variances > 0).all():
        raise ValueError("hairline: forest: pooling needs an interval of some width for every study; one has "
                         "its low and high limits equal")
    fixed = 1 / variances
    fixed_centre = (fixed * effects).sum() / fixed.sum()
    q, df = float((fixed * (effects - fixed_centre) ** 2).sum()), len(effects) - 1
    tau2 = reml_tau2(effects, variances) if method == "random" else 0.0
    weights = 1 / (variances + tau2)
    centre, error = (weights * effects).sum() / weights.sum(), math.sqrt(1 / weights.sum())
    back = math.exp if ratio else float
    return {"estimate": back(centre), "low": back(centre - Z_975 * error), "high": back(centre + Z_975 * error),
            "tau2": tau2, "q": q, "df": df, "p": chi2_sf(q, df),
            "i2": i_squared(fixed, tau2, q, df, method),
            "weights": (weights / weights.sum()).tolist(), "method": method}


def i_squared(fixed: np.ndarray, tau2: float, q: float, df: int, method: str) -> float:
    """The share of the variation that lies between the studies: (Q - df) / Q for a fixed effect, and for random
    effects tau² over itself plus the studies' typical variance, so it agrees with the tau² beside it (as metafor)."""
    if method == "random":
        typical = df * fixed.sum() / (fixed.sum() ** 2 - (fixed ** 2).sum())
        return tau2 / (tau2 + typical)
    return max(0.0, (q - df) / q) if q > 0 else 0.0


def tau2_digits(tau2: float) -> int:
    """Decimals that show tau² with two significant digits (at least two, at most six); 0 for none at all."""
    if tau2 <= 0:
        return 0
    return min(6, max(2, math.ceil(-math.log10(tau2)) + 1))
