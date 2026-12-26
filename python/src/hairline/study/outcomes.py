"""survival() and effects(): events over follow-up, and estimates from a model or a results table."""

from __future__ import annotations

import math
import warnings
from typing import TYPE_CHECKING

import pandas as pd

from hairline.charts.common import titled
from hairline.charts.forest import forest, model_table, ratio_model
from hairline.charts.kaplan_meier import estimates_from, kaplan_meier
from hairline.numbers import format_interval, format_number, format_p, word
from hairline.stats.survival import km_median, median_digits
from hairline.stats.tests import logrank, logrank_from_tables
from hairline.study.columns import is_missing, level_text, level_texts
from hairline.study.describe import counted_rows, group_role
from hairline.study.result import Result, figure_for
from hairline.study.summaries import left_out_text, listed
from hairline.tokens import load_tokens

if TYPE_CHECKING:
    from hairline.study.model import Study

def follow_up_rows(study: Study) -> pd.DataFrame:
    time, event = study.roles["time"], study.roles["event"]
    data = study.data.assign(**{time: study.data[time].astype(float), event: study.data[event].astype(int)})
    if not study.group:
        return data.assign(**{study.group_key: study.overall})
    data = data[~is_missing(data[study.group])]
    return data.assign(**{study.group_key: level_texts(data[study.group])})


def survival_rows(estimates: list, overall: str) -> tuple[list[list[str]], dict]:
    """Per group n, events and the median (NaN when not reached), and the table rows formatted from them."""
    digits = median_digits([table for _, table, _ in estimates])
    found = {}
    for name, table, total in estimates:
        median = km_median(table)
        found[name or overall] = {"n": int(total), "events": int(table["events"].sum()),
                                  "median": math.nan if median is None else float(median)}
    rows = [[name, format_number(group["n"], 0), format_number(group["events"], 0),
             word("km_unreached") if math.isnan(group["median"]) else format_number(group["median"], digits)]
            for name, group in found.items()]
    return rows, found


def survival_estimates(study: Study, data: pd.DataFrame | None, fit) -> tuple[list, list[str]]:
    """Kaplan–Meier tables per group from the rows, or from a fit in the study's group order; and the group names."""
    if fit is None:
        names = [name for name in (study.groups or [study.overall]) if (data[study.group_key] == name).any()]
        return estimates_from(data, study.roles["time"], study.roles["event"], study.group_key, names), names
    estimates = estimates_from(fit, None, None, None, None)
    if study.groups and {name for name, _, _ in estimates} <= set(study.groups):
        estimates.sort(key=lambda item: study.groups.index(item[0]))
    return estimates, [name or study.overall for name, _, _ in estimates]


def survival(study: Study, fit=None, size: str = "double") -> Result:
    """Kaplan–Meier by group from the study's time and event, or from a fit already made (a lifelines
    KaplanMeierFitter or a mapping of group to one). The log-rank test always compares the curves drawn: a fit's own
    groups, left out where the fit is weighted or people enter late."""
    roles = study.roles
    if fit is None and ("time" not in roles or "event" not in roles):
        raise ValueError("hairline: survival needs time and event; set time= and event= in study(), or pass fit=")
    has_data = "time" in roles and "event" in roles
    if has_data:
        study.require([roles["time"], roles["event"], study.group], "survival")
        study.require_one_row("survival")
    data = follow_up_rows(study) if has_data else None
    estimates, names = survival_estimates(study, data, fit)
    rows, groups = survival_rows(estimates, study.overall)
    grouped = len(estimates) > 1
    # A fit may hold other groups or other people than the study: what describes the study's rows is said only of them.
    own = fit is None or set(names) <= set(study.groups or [study.overall])
    complete = has_data and own and sum(total for _, _, total in estimates) == (
        len(data) if fit is not None else data[study.group_key].isin(names).sum())
    if fit is not None:
        test = named_test(logrank_from_tables([table for _, table, _ in estimates])) if grouped else None
    else:
        test = logrank_test(data[data[study.group_key].isin(names)], roles, study.group_key) \
            if grouped and study.group else None
    p = None if test is None or math.isnan(test["p"]) else format_p(test["p"])
    values = {"groups": {row[0]: row[3] for row in rows}, **({"test": word("km_log_rank"), "p": p} if p else {})}
    time_label = study.label_unit(roles["time"]) if "time" in roles else word("km_time")
    by = study.group_key if fit is None and study.group else None
    figure = figure_for("survival", names, "groups", lambda: kaplan_meier(
        fit if fit is not None else data, roles.get("time"), roles.get("event"), by=by,
        order=names if fit is None else None,
        title=titled("by", value=titled("survival"), group=study.in_sentence(study.group))
        if grouped and study.group and own else titled("survival"), x_title=time_label, size=size, test=False,
        stats=[(word("km_log_rank"), p)] if p else ()))
    # Time and event cannot be missing: the study's checks block survival() then.
    found = {**({"rows": counted_rows(study, group_role(study))} if complete else {}), "groups": groups,
             **({"test": test} if test else {})}
    text = survival_text(study, rows, grouped, p) + (left_out_text(found["rows"], study.nouns) if complete else "")
    columns = [word("study_group"), "n", word("study_events"), word("median")]
    return Result(figure, pd.DataFrame(rows, columns=columns), values, text, found)


def logrank_test(data: pd.DataFrame, roles: dict, key: str) -> dict:
    """The log-rank test over the groups shown (in column `key`); p is NaN when no event makes it undefined."""
    return named_test(logrank(data[roles["time"]], data[roles["event"]], data[key]))


def named_test(found: dict) -> dict:
    return {"method": "Log-rank", "statistic": found["chisq"], "df": int(found["df"]), "p": found["p"]}


def survival_text(study: Study, rows: list, grouped: bool, test: str | None) -> str:
    time = study.roles.get("time")
    measured = study.in_sentence(time) if time else word("survival_time")
    unit = f" ({study.measure(time)})" if time and study.measure(time) else ""
    medians = listed([f"{row[0]} {row[3]}" for row in rows]) if grouped else rows[0][3]
    return word("survival_median", measured=measured, unit=unit, medians=medians) + \
        (word("survival_test", p=test) if test else ".")


def effect_rows(model_or_table, columns: tuple[str, str, str, str], exponentiate: bool | None) -> pd.DataFrame:
    """Term, estimate, low and high from a fitted model or a table with those columns."""
    if hasattr(model_or_table, "params") and hasattr(model_or_table, "conf_int"):
        return model_table(model_or_table, ratio_model(model_or_table) if exponentiate is None else exponentiate)
    missing = [name for name in columns if name not in model_or_table.columns]
    if missing:
        raise ValueError(f"hairline: effects: missing columns {', '.join(missing)}; columns: "
                         f"{', '.join(map(str, model_or_table.columns))}")
    return model_or_table[list(columns)].set_axis(["term", "estimate", "low", "high"], axis=1)


def model_references(model) -> dict[str, str]:
    """Reference levels of treatment-coded factors, from a formula model's design info (patsy) where it has one:
    the level whose contrast row is all zeros."""
    info = getattr(getattr(getattr(model, "model", None), "data", None), "design_info", None)
    references: dict[str, str] = {}
    for subterms in getattr(info, "term_codings", {}).values():
        for factor, contrast in ((factor, contrast) for subterm in subterms
                                 for factor, contrast in subterm.contrast_matrices.items()):
            categories = info.factor_infos[factor].categories
            zero = [category for category, row in zip(categories, contrast.matrix, strict=True) if not any(row)]
            if len(zero) == 1:
                references[factor.name()] = level_text(zero[0])
    return references


def ratio_measure(measure: str | None) -> bool:
    """Whether a measure's name says ratio: "OR", "aHR", "adjusted odds ratio", in any case."""
    if not measure:
        return False
    rules, name = load_tokens()["study"], " ".join(str(measure).lower().split())
    for qualifier in rules["measure_qualifiers"]:
        name = name.removeprefix(f"{qualifier} ")
    known = rules["ratio_measures"]
    return name in known or (name[:1] in rules["measure_prefixes"] and name[1:] in known)


def effect_scale(modelled: bool, exponentiated: bool, measure: str | None, ratio: bool | None,
                 estimates: list[dict]) -> bool:
    """Whether the estimates are ratios: as `ratio` says, else by the model or the measure's name. A table whose
    limits are all above zero could be either, so without a name that settles it the choice is said aloud."""
    if ratio is not None:
        return bool(ratio)
    if exponentiated or ratio_measure(measure):
        return True
    if not modelled and all(item["low"] > 0 for item in estimates):
        named = f"measure {measure!r} does not say" if measure else "no measure says"
        warnings.warn(f"hairline: effects: every interval lies above 0 and {named} whether these are ratios; "
                      f"drawn as differences around 0. Pass ratio=True for ratios (OR, HR, RR) or ratio=False to "
                      f"keep this", stacklevel=3)
    return False


def effects(study: Study, model_or_table, measure: str | None = None, size: str = "double", *,
            study_column: str = "study", estimate: str = "estimate", low: str = "low", high: str = "high",
            exponentiate: bool | None = None, digits: int = 2, ratio: bool | None = None, **options) -> Result:
    """Estimates with 95 % intervals per term from a fitted model or a table; term names that are study columns
    take their labels. `ratio` says whether the estimates are ratios, drawn on a log axis around 1; by default the
    model or the name in `measure` decides ("OR", "aHR", "adjusted odds ratio"). `options` go to forest()."""
    rows = effect_rows(model_or_table, (study_column, estimate, low, high), exponentiate).reset_index(drop=True)
    prefix = f"{measure} " if measure else ""
    terms = [study.label(term) if term in study.data.columns else str(term) for term in rows["term"]]
    repeated = next((term for term in dict.fromkeys(terms) if terms.count(term) > 1), None)
    if repeated is not None:
        raise ValueError(f"hairline: effects: the term '{repeated}' is named in more than one row; give each row "
                         "its own label")
    estimates = [{"estimate": float(row.estimate), "low": float(row.low), "high": float(row.high)}
                 for row in rows.itertuples()]
    texts = [prefix + format_interval(item["estimate"], item["low"], item["high"], digits) for item in estimates]
    table = pd.DataFrame({word("study_term"): terms, word("interval", name=word("estimate")): texts})
    modelled = hasattr(model_or_table, "params")
    exponentiated = (ratio_model(model_or_table) if exponentiate is None else exponentiate) if modelled \
        else bool(exponentiate)
    ratio = effect_scale(modelled, exponentiated, measure, ratio, estimates)
    figure = forest(rows.assign(term=terms), "term", "estimate", "low", "high", ratio=ratio, size=size,
                    digits=digits, **options)
    text = "; ".join(f"{term} {value}" for term, value in zip(terms, texts, strict=True)) + "."
    found = {"scale": "ratio" if ratio else "difference",
             "reference": model_references(model_or_table) if modelled else {},
             "terms": dict(zip(terms, estimates, strict=True))}
    return Result(figure, table, dict(zip(terms, texts, strict=True)), text, found)
