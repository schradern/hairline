"""Checks a study runs when it is created; they report, they never change the data."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from hairline.numbers import format_number, format_percent
from hairline.study.columns import NUMBER, is_missing, is_text, level_texts, row_numbers
from hairline.tokens import load_tokens


@dataclass(frozen=True)
class Finding:
    """One problem: `level` is "error" (the endpoint cannot run) or "warning" (the result is still computed)."""

    level: str
    column: str
    problem: str
    rows: tuple[int, ...]
    fix: str

    def __str__(self) -> str:
        rows = f" (rows {', '.join(map(str, self.rows))})" if self.rows else ""
        return f"{self.level}: {self.column}: {self.problem}{rows}. Fix: {self.fix}."


def count_text(count: int) -> str:
    return format_number(count, 0)


ROWS = ("row", "rows")


def counted_text(count: int, nouns: tuple[str, str]) -> str:
    """'1 patient', '40 patients'."""
    return f"{format_number(count, 0)} {nouns[0] if count == 1 else nouns[1]}"


def findings_count(checks: list[Finding]) -> str:
    """'1 error, 5 warnings', without a kind that has none."""
    errors = sum(finding.level == "error" for finding in checks)
    kinds = ((errors, ("error", "errors")), (len(checks) - errors, ("warning", "warnings")))
    return ", ".join(counted_text(count, nouns) for count, nouns in kinds if count)


def missing_values(data: pd.DataFrame, column: str, limit: int) -> list[Finding]:
    mask = is_missing(data[column])
    if not mask.any():
        return []
    problem = f"{count_text(int(mask.sum()))} missing ({format_percent(mask.mean(), 1)})"
    return [Finding("warning", column, problem, tuple(row_numbers(mask, limit)),
                    "endpoints leave these rows out for this column")]


def spellings(data: pd.DataFrame, column: str, limit: int) -> list[Finding]:
    """Values that differ only in case or surrounding spaces."""
    series = data[column]
    if not is_text(series):
        return []
    values = level_texts(series[~is_missing(series)])
    variants: dict[str, list[str]] = {}
    # Distinct values in order of first appearance give the same variants as every value in turn.
    for value in pd.unique(values.to_numpy(dtype=object)):
        spelled = variants.setdefault(value.strip().lower(), [])
        if value not in spelled:
            spelled.append(value)
    clashes = [spelled for spelled in variants.values() if len(spelled) > 1]
    if not clashes:
        return []
    listed = "; ".join(" / ".join(f"'{value}'" for value in spelled) for spelled in clashes)
    first = {key: spelled[0] for key, spelled in variants.items()}
    texts = level_texts(series)
    differs = {value: value != first.get(value.strip().lower(), value)
               for value in pd.unique(texts.to_numpy(dtype=object))}
    mask = ~is_missing(series) & texts.map(differs)
    return [Finding("warning", column, f"spellings that differ only in case or spaces: {listed}",
                    tuple(row_numbers(mask.astype(bool), limit)), "recode to one spelling before the study")]


def numbers_as_text(data: pd.DataFrame, column: str) -> list[Finding]:
    series, share = data[column], load_tokens()["study"]["numeric_text_share"]
    values = series[~is_missing(series)].map(str)
    if not is_text(series) or values.empty:
        return []
    matched = {value: bool(NUMBER.match(value)) for value in pd.unique(values.to_numpy(dtype=object))}
    numeric = values.map(matched).mean()
    if numeric < share:
        return []
    return [Finding("warning", column, f"stored as text, but {format_percent(numeric, 0)} of the values are numbers",
                    (), "convert the column to numbers, or declare it categorical")]


def numeric_findings(data: pd.DataFrame, column: str, limit: int) -> list[Finding]:
    """A numeric variable holds numbers: text that is no number ("<5") or an infinite value cannot be summarised."""
    series = data[column].reset_index(drop=True)
    present = series[~is_missing(series)]
    values = pd.to_numeric(present, errors="coerce")
    findings = []
    for bad, problems, fix in ((values.isna(), ("is not a number", "are not numbers"),
                                "correct them, or declare the column categorical"),
                               (np.isinf(values), ("is infinite", "are infinite"),
                                "correct them, or leave these rows out")):
        if bad.any():
            mask = pd.Series(False, index=series.index)
            mask[present.index[bad.to_numpy()]] = True
            shown = ", ".join(f"'{value}'" for value in dict.fromkeys(present[bad.to_numpy()].tolist()))
            count = int(bad.sum())
            problem = problems[0] if count == 1 else problems[1]
            findings.append(Finding("error", column, f"{counted_text(count, ('value', 'values'))} {problem} ({shown})",
                                    tuple(row_numbers(mask, limit)), fix))
    return findings
