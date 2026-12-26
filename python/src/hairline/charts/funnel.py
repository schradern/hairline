"""Funnel plot: effect against standard error, pseudo 95 % limits, Egger's test."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from hairline.charts.common import check_columns, check_numeric, humanise, lowered, titled
from hairline.charts.forest import decimals
from hairline.charts.forest_geometry import RATIO_PLACES, log_breaks
from hairline.charts.funnel_geometry import funnel_drawing
from hairline.charts.review_alt import funnel_description
from hairline.figure import HairlineFigure, figure
from hairline.marks import lone_color
from hairline.numbers import format_number, format_p, word
from hairline.settings import current_settings
from hairline.stats.tests import egger
from hairline.ticks import nice_breaks
from hairline.tokens import load_tokens


def check_ratio_reach(low: float, high: float, largest: float) -> None:
    """A ratio axis covers the funnel's limits; beyond ratios of 10^±10 the standard errors cannot be on the log
    scale of a plausible study (a model with separation gives such errors)."""
    reach = RATIO_PLACES * math.log(10)
    if low < -reach or high > reach:
        raise ValueError(f"hairline: funnel: a standard error of {largest:g} puts the funnel's limits beyond ratios "
                         f"of 1e-{RATIO_PLACES} and 1e{RATIO_PLACES}; standard errors of ratios are on the log scale "
                         "(check that study, e.g. a model with separation)")


def funnel_axes(effects: np.ndarray, errors: np.ndarray, pooled: float, ratio: bool, locale: str) -> tuple[dict, dict]:
    reach = load_tokens()["funnel"]["z"] * float(errors.max())
    low = min(float(effects.min()), pooled - reach, 0.0)
    high = max(float(effects.max()), pooled + reach, 0.0)
    if ratio:
        check_ratio_reach(low, high, float(errors.max()))
        breaks = log_breaks(math.exp(low), math.exp(high), load_tokens()["forest"]["max_ticks"])
        labels = [format_number(value, decimals([value]), locale) for value in breaks]
        x_axis = {"breaks": breaks, "labels": labels, "low": breaks[0], "high": breaks[-1]}
    else:
        breaks = nice_breaks(low, high)
        labels = [format_number(value, decimals(breaks), locale) for value in breaks]
        x_axis = {"breaks": breaks, "labels": labels, "low": min(low, breaks[0]), "high": max(high, breaks[-1])}
    y_breaks = nice_breaks(0.0, float(errors.max()))
    y_axis = {"breaks": y_breaks, "labels": [format_number(value, decimals(y_breaks), locale) for value in y_breaks],
              "high": max(y_breaks[-1], float(errors.max()))}
    return x_axis, y_axis


def check_funnel_inputs(estimates: np.ndarray, errors: np.ndarray, estimate: str, se: str, ratio: bool) -> None:
    """Standard errors above zero and present estimates (above zero for ratios): pooling weighs by 1 / SE²."""
    if not len(errors):
        raise ValueError("hairline: funnel: no rows to draw")
    bad = np.flatnonzero(~np.isfinite(errors) | ~(errors > 0))
    if len(bad):
        raise ValueError(f"hairline: funnel: '{se}' is {errors[bad[0]]:g} in row {bad[0] + 1}; standard errors must "
                         f"be above zero")
    bad = np.flatnonzero(~np.isfinite(estimates) | ((estimates <= 0) if ratio else False))
    if len(bad):
        need = "ratios above zero (or ratio=False for differences)" if ratio else "numbers"
        raise ValueError(f"hairline: funnel: '{estimate}' is {estimates[bad[0]]:g} in row {bad[0] + 1}; estimates "
                         f"must be {need}")


def funnel_spec(data: pd.DataFrame, estimate: str, se: str, *, ratio: bool = True, pooled: float | None = None,
                x_title: str | None = None) -> dict:
    """Points on the analysis scale (log for ratios), the pooled estimate (inverse-variance unless given) and axes."""
    check_columns(data, [estimate, se])
    check_numeric(data, [estimate, se], "funnel")
    check_funnel_inputs(data[estimate].to_numpy(dtype=float), data[se].to_numpy(dtype=float), estimate, se, ratio)
    if pooled is not None and not math.isfinite(pooled):
        raise ValueError(f"hairline: funnel: pooled {pooled} is not a number to centre the funnel on")
    if pooled is not None and ratio and not pooled > 0:
        raise ValueError(f"hairline: funnel: pooled {pooled} is not a ratio above zero; pass ratio=False for "
                         f"differences")
    effects = np.log(data[estimate].to_numpy(dtype=float)) if ratio else data[estimate].to_numpy(dtype=float)
    errors = data[se].to_numpy(dtype=float)
    weights = 1 / errors ** 2
    centre = float((weights * effects).sum() / weights.sum()) if pooled is None else (
        math.log(pooled) if ratio else pooled)
    x_axis, y_axis = funnel_axes(effects, errors, centre, ratio, current_settings().locale)
    return {"points": list(zip(effects.tolist(), errors.tolist(), strict=True)), "pooled": centre, "ratio": ratio,
            "null": 0.0, "x_axis": x_axis, "y_axis": y_axis, "x_title": x_title or humanise(estimate),
            "y_title": word("funnel_error"), "color": lone_color(),
            "egger": egger(effects, errors)}


def funnel(data: pd.DataFrame, estimate: str, se: str, *, title: str | None = None, subtitle: str | None = None,
           caption: str | None = None, ratio: bool = True, pooled: float | None = None, x_title: str | None = None,
           size: str = "onehalf") -> HairlineFigure:
    """Funnel plot with the pooled estimate and Egger's test for small-study effects as key numbers.

    Example::

        trials = pd.DataFrame({"estimate": [0.82, 0.95, 0.70], "se": [0.16, 0.10, 0.31]})
        hl.funnel(trials, "estimate", "se")
    """
    spec = funnel_spec(data, estimate, se, ratio=ratio, pooled=pooled, x_title=x_title)
    locale = current_settings().locale
    result = figure(title or titled("funnel", estimate=lowered(spec["x_title"])), subtitle=subtitle, caption=caption,
                    size=size)
    result.draw(0, lambda box, measure, style: funnel_drawing(spec, box, measure, style))
    value = math.exp(spec["pooled"]) if ratio else spec["pooled"]
    estimate, egger_text = format_number(value, 2, locale), format_p(spec["egger"], locale)
    result.panel_header(0, word("pooled"), stats=[(word("estimate"), estimate), ("Egger", egger_text)])
    result.description = funnel_description(len(spec["points"]), estimate, egger_text, locale)
    return result
