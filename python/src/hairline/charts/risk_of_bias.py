"""Risk-of-bias summary: 100 % bars per domain with counts, an overall row, judgement colours."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

from hairline.charts.common import check_columns, check_labels, titled
from hairline.charts.review_alt import risk_of_bias_description
from hairline.charts.risk_of_bias_geometry import JUDGEMENTS, risk_of_bias_drawing
from hairline.drawing import fit_height
from hairline.figure import HairlineFigure, figure
from hairline.numbers import word
from hairline.settings import current_settings
from hairline.tokens import load_tokens

SYNONYMS = {"low": "low", "low risk": "low", "some": "some", "some concerns": "some", "unclear": "some",
            "moderate": "some", "high": "high", "high risk": "high", "serious": "high", "critical": "high"}


def judgement_of(value: object, study: object, domain: object) -> str:
    key = str(value).strip().lower()
    if key not in SYNONYMS:
        raise ValueError(f"hairline: risk of bias: judgement {value!r} for {study}, {domain} is not low, some concerns "
                         "or high")
    return SYNONYMS[key]


def long_table(data: pd.DataFrame, study: str, domain: str | None, judgement: str | None,
               domains: Sequence[str] | None) -> pd.DataFrame:
    if domains is None and domain is None and judgement is None:
        # A wide table by default: every column but the study's is a domain (a table of studies alone has none).
        check_columns(data, [study])
        domains = [column for column in data.columns if column != study] or None
    if domains is not None:
        check_columns(data, [study, *domains])
        check_labels(data, [study], "risk of bias")
        return data.melt(id_vars=[study], value_vars=list(domains), var_name="_domain", value_name="_judgement")
    if domain is None or judgement is None:
        raise ValueError("hairline: risk of bias: name the domain and judgement columns of a long table, or the "
                         "domain columns of a wide one with domains=[...]")
    check_columns(data, [study, domain, judgement])
    check_labels(data, [study, domain], "risk of bias")
    return data.rename(columns={domain: "_domain", judgement: "_judgement"})


def check_unique(table: pd.DataFrame, study: str) -> None:
    """One judgement per study and domain; a repeated pair would count that study twice in the domain."""
    repeated = table[table.duplicated([study, "_domain"], keep=False)]
    if len(repeated):
        first = repeated.iloc[0]
        times = int(((repeated[study] == first[study]) & (repeated["_domain"] == first["_domain"])).sum())
        raise ValueError(f"hairline: risk of bias: {first[study]} has {times} judgements for {first['_domain']}; "
                         f"give one per study and domain")


def risk_of_bias_spec(data: pd.DataFrame, study: str, domain: str | None = None, judgement: str | None = None, *,
                      domains: Sequence[str] | None = None, overall: str | bool | None = True) -> dict:
    """Counts of low, some concerns and high per domain; the overall row takes each study's worst judgement. `overall`
    names that row (True: 'Overall' in the locale); None or False leaves it out."""
    overall = word("study_overall") if overall is True else overall
    table = long_table(data, study, domain, judgement, domains)
    check_unique(table, study)
    table["_level"] = [judgement_of(value, row_study, row_domain) for value, row_study, row_domain in
                       zip(table["_judgement"], table[study], table["_domain"], strict=True)]
    names = list(dict.fromkeys(table["_domain"].astype(str)))
    counts = [[int(((table["_domain"].astype(str) == name) & (table["_level"] == level)).sum()) for level in JUDGEMENTS]
              for name in names]
    if overall:
        worst = table.groupby(study, sort=False)["_level"].agg(lambda levels: max(levels, key=JUDGEMENTS.index))
        names.append(overall)
        counts.append([int((worst == level).sum()) for level in JUDGEMENTS])
    return {"domains": names, "counts": counts, "overall": len(names) - 1 if overall else None,
            "colors": {level: load_tokens()["sets"]["judgement"][level] for level in JUDGEMENTS}}


def risk_of_bias(data: pd.DataFrame, study: str, domain: str | None = None, judgement: str | None = None, *,
                 domains: Sequence[str] | None = None, overall: str | bool | None = True, title: str | None = None,
                 subtitle: str | None = None, caption: str | None = None, size: str = "onehalf") -> HairlineFigure:
    """From a long table (study, domain, judgement) or a wide one (`domains` as columns; with neither given, every
    column but `study`).

    Example::

        trials = pd.DataFrame({"study": ["Trial 1", "Trial 2"], "Randomisation": ["Low", "Some concerns"],
                               "Reporting": ["Low", "High"]})
        hl.risk_of_bias(trials, "study", domains=["Randomisation", "Reporting"])
    """
    spec = risk_of_bias_spec(data, study, domain, judgement, domains=domains, overall=overall)
    result = figure(title or titled("risk_of_bias"), subtitle=subtitle, caption=caption, size=size)
    result.description = risk_of_bias_description(spec, current_settings().locale)
    result.draw(0, lambda box, measure, style: risk_of_bias_drawing(spec, box, measure, style))
    result.legend([("square", spec["colors"][level], word(f"rob_{level}")) for level in JUDGEMENTS])
    return fit_height(result)
