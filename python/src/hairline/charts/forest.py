"""Forest plot: a results table with intervals, weighted squares and a pooled diamond."""

from __future__ import annotations

import math
import numbers
import warnings
from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from hairline.charts.common import check_columns, humanise, lowered, titled
from hairline.charts.forest_alt import forest_description
from hairline.charts.forest_geometry import forest_drawing, log_breaks
from hairline.charts.options import check_numbers
from hairline.drawing import fit_height
from hairline.figure import HairlineFigure, figure
from hairline.marks import lone_color
from hairline.numbers import auto_digits, capped_places, format_interval, format_number, format_p, format_percent, word
from hairline.settings import current_settings
from hairline.stats.pooling import pool, tau2_digits
from hairline.ticks import TARGET, axis_limits, nice_breaks
from hairline.tokens import load_tokens

EXACT = 1e-12


def decimals(values: Sequence[float]) -> int:
    """The fewest decimals that show every value exactly (axis breaks: 0.2, 0.0005), up to study.max_digits, or two
    significant digits of the smallest value too small to show within it (1e-9)."""
    smallest = min((abs(value) for value in values if value), default=0.0)
    most = capped_places(load_tokens()["study"]["max_digits"], smallest)
    return next((digits for digits in range(most + 1)
                 if all(abs(round(value, digits) - value) <= EXACT * min(1.0, abs(value)) for value in values)), most)


def default_digits(data: pd.DataFrame, columns: Sequence[str]) -> int:
    """Two decimals, or more where the estimates and limits are small or close together (0.0004 [0.0003; 0.0005])."""
    return max(2, auto_digits(data[list(columns)].to_numpy(dtype=float).ravel()))


def forest_axis(lows: list[float], highs: list[float], ratio: bool, locale: str, null: float | None,
                target: int | None = None) -> dict:
    """Breaks covering every interval and the null line: 1-2-5 on a log scale for ratios (each label with its own
    decimals: 0.2, 0.5, 1, 2), nice breaks with shared decimals otherwise. `target` caps the ticks (`forest.max_ticks`
    on a log scale, `TARGET` otherwise); `rebuild` gives the axis again with fewer, for a plot too narrow for its
    labels (see fitted_axis())."""
    target = target or (load_tokens()["forest"]["max_ticks"] if ratio else TARGET)
    anchors = [] if null is None else [null]
    low, high = min(lows + anchors), max(highs + anchors)
    if low == high:  # every value alike: an axis around it, a factor of two for ratios
        low, high = (low / 2, high * 2) if ratio else (low - (abs(low) or 1), high + (abs(high) or 1))
    breaks = log_breaks(low, high, target) if ratio else nice_breaks(low, high, target)
    limits = (breaks[0], breaks[-1]) if ratio else axis_limits(low, high, breaks)
    shared = decimals(breaks)
    labels = [format_number(value, decimals([value]) if ratio else shared, locale) for value in breaks]
    return {"breaks": breaks, "labels": labels, "low": limits[0], "high": limits[1], "target": target,
            "rebuild": lambda fewer: forest_axis(lows, highs, ratio, locale, null, fewer)}


def check_interval(name: str, estimate: float, low: float, high: float, ratio: bool) -> None:
    """Present, ordered limits around their estimate, above zero on a ratio scale."""
    values = (estimate, low, high)
    if not all(isinstance(value, numbers.Real) and math.isfinite(value) for value in values):
        raise ValueError(f"hairline: forest: {name!r} has estimate {estimate}, low {low} and high {high}; all three "
                         f"must be numbers")
    if low > high:
        raise ValueError(f"hairline: forest: {name!r} has a lower limit above its upper limit")
    if not low <= estimate <= high:
        raise ValueError(f"hairline: forest: {name!r} has its estimate {estimate:g} outside its interval "
                         f"[{low:g}; {high:g}]")
    if ratio and low <= 0:
        raise ValueError(f"hairline: forest: {name!r} has a limit of 0 or below on a ratio scale; "
                         "pass ratio=False for differences")


def check_rows(data: pd.DataFrame, names: tuple[str, str, str, str], weight: str | None, ratio: bool) -> None:
    study, estimate, low, high = names
    if not len(data):
        raise ValueError("hairline: forest: no rows to draw")
    for _, row in data.iterrows():
        check_interval(str(row[study]), row[estimate], row[low], row[high], ratio)
    if weight:
        weights = data[weight].astype(float)
        if not (np.isfinite(weights) & (weights >= 0)).all() or not weights.sum() > 0:
            raise ValueError(f"hairline: forest: '{weight}' must hold weights of 0 or more that add up to more than "
                             f"0; got {', '.join(f'{value:g}' for value in weights)}")


def pooled_by_model(data: pd.DataFrame, names: tuple[str, str, str, str], weight: str | None, method: str,
                    ratio: bool) -> tuple[pd.DataFrame, str, dict, str]:
    """The pooled row hairline computes (`pooled="fixed"` or `"random"`), the data with the model's weights unless
    `weight` gives the study's own, and the heterogeneity for the caption."""
    study, estimate, low, high = names
    check_columns(data, list(names))
    check_rows(data, names, weight, ratio)
    found = pool(data[estimate], data[low], data[high], method, ratio)
    locale = current_settings().locale
    if weight is None:
        data, weight = data.assign(_weight=found["weights"]), "_weight"
    pooled = {"estimate": found["estimate"], "low": found["low"], "high": found["high"],
              "label": word(f"pooled_{method}", locale)}
    fields = {"i2": format_percent(found["i2"], 0, locale), "p": format_p(found["p"], locale),
              "tau2": format_number(found["tau2"], tau2_digits(found["tau2"]), locale)}
    return data, weight, pooled, word(f"heterogeneity_{method}", locale, **fields)


def checked_pooled(pooled: Mapping, ratio: bool) -> Mapping:
    missing = [key for key in ("estimate", "low", "high") if key not in pooled]
    if missing:
        raise ValueError(f"hairline: forest: pooled needs estimate, low and high; missing {', '.join(missing)}")
    check_interval(str(pooled.get("label") or word("pooled")), pooled["estimate"], pooled["low"], pooled["high"], ratio)
    return pooled


def effect_text(estimate: float, low: float, high: float, interval: bool, digits: int, locale: str) -> str:
    return format_interval(estimate, low, high, digits, locale) if interval else format_number(estimate, digits, locale)


def forest_rows(data: pd.DataFrame, names: tuple[str, str, str, str], weight: str | None,
                columns: Mapping[str, str], digits: int, locale: str, interval: bool = True) -> list[dict]:
    study, estimate, low, high = names
    total = float(data[weight].sum()) if weight else None
    places = weight_places(data[weight] / total) if weight else 0
    return [{"study": str(row[study]), "estimate": float(row[estimate]), "low": float(row[low]),
             "high": float(row[high]), "weight": float(row[weight]) if weight else None,
             "cells": [str(row[column]) for column in columns.values()],
             "effect_text": effect_text(row[estimate], row[low], row[high], interval, digits, locale),
             "weight_text": format_percent(row[weight] / total, places, locale) if weight else None}
            for _, row in data.iterrows()]


WEIGHT_PLACES = 1


def weight_places(shares: pd.Series) -> int:
    """Weights in whole percent when every one is whole at one decimal (31 %, not 31.0 %); one decimal otherwise.
    Same in R."""
    percents = shares.to_numpy(dtype=float) * 100
    return 0 if all(abs(percent - round(percent)) < 0.5 * 10 ** -WEIGHT_PLACES for percent in percents) \
        else WEIGHT_PLACES


def forest_spec(data: pd.DataFrame, study: str, estimate: str, low: str, high: str, *, weight: str | None = None,
                columns: Mapping[str, str] | None = None, pooled: Mapping | None = None, ratio: bool = True,
                favours: Sequence[str] | None = None, color: str, study_heading: str | None = None,
                effect_heading: str | None = None, weight_heading: str | None = None, digits: int | None = None,
                marker: str = "square", interval: bool = True, null: float | None | str = "auto",
                references: Sequence[tuple[float, str | None]] = (), axis_title: str | None = None,
                numbers: str = "auto") -> dict:
    """Everything the geometry needs, with numbers already formatted for the active locale."""
    columns = dict(columns or {})
    check_columns(data, [study, estimate, low, high, weight, *columns.values()])
    check_rows(data, (study, estimate, low, high), weight, ratio)
    if favours is not None and len(favours) != 2:
        raise ValueError(f"hairline: forest: favours takes two labels (left, right); got {len(favours)}")
    pooled = None if pooled is None else checked_pooled(pooled, ratio)
    digits = default_digits(data, [estimate, low, high]) if digits is None else digits
    locale = current_settings().locale
    effect_heading = effect_heading or word("interval", locale, name=word("effect", locale))
    study_heading = study_heading or word("forest_study", locale)
    weight_heading = weight_heading or word("forest_weight", locale)
    rows = forest_rows(data, (study, estimate, low, high), weight, columns, digits, locale, interval)
    pooled_spec = None if pooled is None else {
        "label": pooled.get("label") or word("pooled", locale), "estimate": pooled["estimate"], "low": pooled["low"],
        "high": pooled["high"], "effect_text": format_interval(pooled["estimate"], pooled["low"], pooled["high"],
                                                                digits, locale)}
    extra = [pooled_spec] if pooled_spec else []
    null = (1 if ratio else 0) if null == "auto" else null
    lines = [value for value, _ in references]
    axis = forest_axis([row["low"] for row in rows + extra] + lines, [row["high"] for row in rows + extra] + lines,
                       ratio, locale, null)
    optional = {"references": [list(line) for line in references]} if references else {}
    optional.update({"axis_title": axis_title} if axis_title else {})
    optional["numbers"] = check_numbers(numbers, "forest")
    optional["description"] = forest_description({"rows": rows, "pooled": pooled_spec}, digits, locale)
    return {**optional, "rows": rows, "columns": list(columns), "pooled": pooled_spec, "ratio": ratio, "null": null,
            "favours": list(favours) if favours else None, "axis": axis, "color": color, "study_heading": study_heading,
            "effect_heading": effect_heading, "weight_heading": weight_heading if weight else None, "marker": marker}


def model_terms(model, count: int) -> list[str]:
    """Term names: the params' index, else the model's exog_names, else x1, x2, ... as statsmodels numbers them."""
    index = getattr(model.params, "index", None)
    names = list(index) if index is not None else getattr(getattr(model, "model", None), "exog_names", None)
    return [str(name) for name in names] if names is not None and len(names) == count else \
        [f"x{number}" for number in range(1, count + 1)]


def model_table(model, exponentiate: bool) -> pd.DataFrame:
    """Terms, estimates and 95 % intervals of a fitted model (statsmodels-like: params and conf_int()), whether it
    was fitted from pandas objects (named terms) or arrays (names from the model's exog_names)."""
    estimates, limits = np.asarray(model.params, dtype=float), np.asarray(model.conf_int(), dtype=float)
    table = pd.DataFrame({"term": model_terms(model, len(estimates)), "estimate": estimates,
                          "low": limits[:, 0], "high": limits[:, 1]})
    table = table[~table["term"].str.lower().isin(["intercept", "const", "(intercept)"])]
    aliased = table[table[["estimate", "low", "high"]].isna().any(axis=1)]
    if len(aliased):
        warnings.warn(f"hairline: terms without an estimate (aliased with others) are left out: "
                      f"{', '.join(aliased['term'])}", UserWarning, stacklevel=3)
        table = table.drop(aliased.index)
    if not len(table):
        raise ValueError("hairline: the model has no terms with an estimate besides the intercept")
    if exponentiate:
        table[["estimate", "low", "high"]] = np.exp(table[["estimate", "low", "high"]])
    return table


def ratio_model(model) -> bool:
    """Log-odds and log-rate models (logistic, Poisson, Cox) are read as ratios, as R does for glm and coxph."""
    inner = getattr(model, "model", None)
    link = type(getattr(getattr(inner, "family", None), "link", None)).__name__.lower()
    names = {type(inner).__name__, type(model).__name__}
    return link in ("logit", "log") or bool(names & {"Logit", "Poisson", "NegativeBinomial", "PHReg"})


OPTIONS = ("study_heading", "effect_heading", "weight_heading", "axis_title", "digits", "marker", "interval", "null",
           "references", "numbers")


def check_options(options: Mapping) -> None:
    unknown = [name for name in options if name not in OPTIONS]
    if unknown:
        raise TypeError(f"hairline: forest: unknown argument {unknown[0]!r}; besides those in its signature it "
                        f"takes {', '.join(OPTIONS)}")


def forest(data, study: str = "study", estimate: str = "estimate", low: str = "low", high: str = "high", *,
           weight: str | None = None, columns: Mapping[str, str] | None = None, pooled: Mapping | str | None = None,
           ratio: bool = True, favours: Sequence[str] | None = None, heterogeneity: str | None = None,
           title: str | None = None, subtitle: str | None = None, caption: str | None = None,
           exponentiate: bool | None = None, size: str = "onehalf", **options) -> HairlineFigure:
    """Forest plot from a results table or a fitted model (its terms, without the intercept). For a model,
    `exponentiate` (default: on for logistic, Poisson and Cox models) turns log odds or log hazards into ratios.
    `options`: the headings `study_heading`, `effect_heading`, `weight_heading` and `axis_title`; `digits`; `marker`
    ("square" or "dot"); `null`, the line of no effect; `references`, further (value, label) lines; and `numbers`:
    on a figure too narrow for the columns beside the intervals (one column of a two-column page), they sit on a
    line under each study; "right" keeps them beside the intervals, "below" always under each study.

    `pooled` is the pooled row: a mapping (estimate, low, high, label) computed elsewhere, or "fixed" or "random"
    for hairline to pool the studies by inverse variance from their 95 % intervals (log scale for ratios; random
    effects with tau² by REML, as metafor's rma()). Then the squares take the model's weights unless `weight` is
    given, and the caption starts with the heterogeneity (I², tau², the p of Cochran's Q) unless `heterogeneity`
    is.

    Example::

        trials = pd.DataFrame({"study": ["Trial 1", "Trial 2"], "estimate": [0.82, 0.95], "low": [0.60, 0.78],
                               "high": [1.12, 1.16]})
        hl.forest(trials, pooled="random", effect_heading="Hazard ratio")
    """
    check_options(options)
    if hasattr(data, "params") and hasattr(data, "conf_int"):
        exponentiate = ratio_model(data) if exponentiate is None else exponentiate
        data, study, estimate, low, high = model_table(data, exponentiate), "term", "estimate", "low", "high"
        ratio = exponentiate
    elif not {study, estimate, low, high} <= set(getattr(data, "columns", [])):
        raise ValueError(f"hairline: forest needs the study, estimate, low and high columns ({study}, {estimate}, "
                         f"{low}, {high}); columns: {', '.join(map(str, getattr(data, 'columns', [])))}")
    title = title or titled("effects", study=lowered(humanise(study)))
    if isinstance(pooled, str):
        data, weight, pooled, found = pooled_by_model(data, (study, estimate, low, high), weight, pooled, ratio)
        heterogeneity = found if heterogeneity is None else heterogeneity
    spec = forest_spec(data, study, estimate, low, high, weight=weight, columns=columns, pooled=pooled, ratio=ratio,
                       favours=favours, color=lone_color(), **options)
    note = ". ".join(part.rstrip(".") for part in (heterogeneity, caption) if part)
    result = figure(title, subtitle=subtitle, caption=note + "." if note else None, size=size)
    result.description = spec["description"]
    result.draw(0, lambda box, measure, style: forest_drawing(spec, box, measure, style))
    return fit_height(result)
