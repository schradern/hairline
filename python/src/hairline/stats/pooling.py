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
ITERATIONS = 100
CONVERGED = 1e-10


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


def reml_tau2(effects: np.ndarray, variances: np.ndarray) -> float:
    """The between-study variance by restricted maximum likelihood: Fisher scoring from the DerSimonian–Laird
    value, never below zero, each step halved until the likelihood grows; a maximum at zero is taken as soon as the
    steps head for it."""
    weights = 1 / variances
    centre = (weights * effects).sum() / weights.sum()
    q = (weights * (effects - centre) ** 2).sum()
    tau2 = max(0.0, (q - (len(effects) - 1)) / (weights.sum() - (weights ** 2).sum() / weights.sum()))
    likelihood = reml_likelihood(tau2, effects, variances)
    for _ in range(ITERATIONS):
        weights = 1 / (variances + tau2)
        total = weights.sum()
        centre = (weights * effects).sum() / total
        score = 0.5 * ((weights ** 2 * (effects - centre) ** 2).sum() - total + (weights ** 2).sum() / total)
        information = 0.5 * (weights ** 2).sum() - (weights ** 3).sum() / total + \
            0.5 * ((weights ** 2).sum() / total) ** 2
        candidate = max(0.0, tau2 + score / information)
        found = reml_likelihood(candidate, effects, variances)
        if score < 0 and reml_likelihood(0.0, effects, variances) >= found:
            # Heading for zero, and zero is no worse: the maximum is on the boundary, which the steps would only
            # approach.
            return 0.0
        while found < likelihood and abs(candidate - tau2) > CONVERGED * max(1.0, tau2):
            candidate = (candidate + tau2) / 2
            found = reml_likelihood(candidate, effects, variances)
        step, tau2 = candidate - tau2, (candidate if found >= likelihood else tau2)
        likelihood = max(likelihood, found)
        if abs(step) < CONVERGED * max(1.0, tau2):
            break
    return tau2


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
            "tau2": tau2, "q": q, "df": df, "p": chi2_sf(q, df), "i2": max(0.0, (q - df) / q) if q > 0 else 0.0,
            "weights": (weights / weights.sum()).tolist(), "method": method}


def tau2_digits(tau2: float) -> int:
    """Decimals that show tau² with two significant digits (at least two, at most six); 0 for none at all."""
    if tau2 <= 0:
        return 0
    return min(6, max(2, math.ceil(-math.log10(tau2)) + 1))
