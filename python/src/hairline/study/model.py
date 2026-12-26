"""A study: a dataset described once (which column plays which role), checked when it is created."""

from __future__ import annotations

import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from hairline.charts.common import check_digits, humanise
from hairline.numbers import is_whole, locale_symbols, word
from hairline.study.checks import Finding, findings_count, missing_values, numbers_as_text, numeric_findings, spellings
from hairline.study.columns import infer_type, is_missing, level_text, level_texts, levels, numbers
from hairline.study.result import Result
from hairline.study.rules import event_findings, group_findings, id_findings, time_findings
from hairline.study.summaries import counted_text, digits_for, unit_nouns
from hairline.tokens import load_tokens

ROLES = ("group", "time", "event", "id")


@dataclass
class Study:
    data: pd.DataFrame
    roles: dict[str, str]
    variables: list[str]
    labels: dict[str, str]
    types: dict[str, str]
    groups: list[str]
    unit: str
    checks: list[Finding] = field(default_factory=list)
    units: dict[str, str] = field(default_factory=dict)
    unit_one: str = ""
    unit_default: bool = False
    digits: dict[str, int] = field(default_factory=dict)

    @property
    def nouns(self) -> tuple[str, str]:
        """What a row is, singular and plural: 'patient', 'patients'."""
        return self.nouns_in(None)

    def nouns_in(self, locale: str | None) -> tuple[str, str]:
        """The nouns in the locale: the study's own unit as given, else the locale's ('Person', 'Personen')."""
        if not self.unit_default:
            return self.unit_one or unit_nouns(self.unit)[0], self.unit
        return word("study_unit_one", locale), word("study_unit_many", locale)

    @property
    def group(self) -> str | None:
        return self.roles.get("group")

    @property
    def group_key(self) -> str:
        """The column endpoints add for the group as text, named so it never collides with a column of the data."""
        name = "_group"
        while name in self.data.columns:
            name = f"_{name}"
        return name

    @property
    def overall(self) -> str:
        return self.overall_in(None)

    def overall_in(self, locale: str | None) -> str:
        """The label of all rows together: 'Overall' ('Gesamt' in de), unless a group already has that name."""
        name = word("study_overall", locale)
        while name in self.groups:
            name = f"{name} (all)"
        return name

    def label(self, column: str) -> str:
        return self.labels.get(column, humanise(column))

    def in_sentence(self, column: str, locale: str | None = None) -> str:
        """The label inside a sentence: "Arm type" reads "arm type"; "PFS" and "HbA1c" keep their capitals, and so
        does every label in a locale that capitalises nouns (de: "Geschlecht")."""
        label = self.label(column)
        first = label.split(" ")[0]
        lower = locale_symbols(locale)["lowercase_labels"]
        return label[0].lower() + label[1:] if lower and label and first[1:] == first[1:].lower() else label

    def measure(self, column: str) -> str | None:
        """The column's unit, e.g. "years" or "mmol/l"; none when the label already says it ("Months")."""
        unit = self.units.get(column)
        return None if unit and unit.lower() == self.label(column).lower() else unit

    def label_unit(self, column: str) -> str:
        """'Age (years)', or the bare label without a unit."""
        unit = self.measure(column)
        return f"{self.label(column)} ({unit})" if unit else self.label(column)

    def values_drawn(self, column: str) -> np.ndarray:
        """A variable's values in the rows the figures draw: those of the study's groups, or all without a group."""
        found = numbers(self.data[column])
        if not self.group:
            return found
        labels = level_texts(self.data[self.group]).where(self.data[self.group].notna(), None)
        grouped = numbers(self.data.loc[labels.isin(self.groups), column])
        return grouped if len(grouped) else found

    def digits_of(self, column: str) -> int:
        """The decimals of a variable's numbers, the same in tables, texts and figures: as given to study(), else by
        the size and spread of the values drawn."""
        return self.digits[column] if column in self.digits else digits_for(self.values_drawn(column))

    def writing(self, column: str, values: np.ndarray | None = None) -> dict:
        """How summary_text() writes a variable, from the values drawn (or `values`): its decimals, one more for the
        mean of whole numbers, and halves for their medians unless study() was given the decimals."""
        drawn = self.values_drawn(column) if values is None else values
        whole, given = is_whole(drawn), column in self.digits
        return {"digits": self.digits[column] if given else digits_for(drawn), "whole": whole,
                "halves": whole and not given}

    def kind(self, column: str, endpoint: str) -> str:
        """The variable's type; a role column (follow-up time) is typed from its values."""
        if column not in self.data.columns:
            raise ValueError(f"hairline: {endpoint}: '{column}' is not a column of the study; columns: "
                             f"{', '.join(map(str, self.data.columns))}")
        return self.types.get(column) or infer_type(self.data[column])

    def require(self, columns: Sequence[str | None], endpoint: str) -> None:
        """Refuse an endpoint while its columns have errors; name each one."""
        errors = [finding for finding in self.checks if finding.level == "error" and finding.column in columns]
        if errors:
            raise ValueError(f"hairline: {endpoint}: fix these first:\n" + "\n".join(f"- {item}" for item in errors))

    def require_one_row(self, endpoint: str) -> None:
        """Refuse to count repeated rows of one id as separate patients, in every row (counts, events and values
        all count rows); name the id and the most rows per id."""
        name = self.roles.get("id")
        if name not in self.data.columns:
            return
        ids = level_texts(self.data[name][~is_missing(self.data[name])])
        counts = ids.value_counts()
        if len(counts) and counts.iloc[0] > 1:
            raise ValueError(f"hairline: {endpoint}: id {counts.index[0]} has {counts.iloc[0]} rows in '{name}', and "
                             f"each would count as one of the {self.unit}; summarise to one row per id first (for "
                             "example each patient's first value), or follow repeated measurements with "
                             "over_time()")

    def __str__(self) -> str:
        roles = ", ".join(f"{role} = {column}" for role, column in self.roles.items())
        lines = [f"Study of {counted_text(len(self.data), self.nouns_in('en'))}: {roles or 'no roles'}; "
                 f"{counted_text(len(self.variables), ('variable', 'variables'))}"]
        return "\n".join(lines + [f"- {finding}" for finding in self.checks] or ["- no problems found"])

    def describe(self, stats: Sequence[str] = ("median_iqr",), size: str = "double") -> Result:
        from hairline.study.describe import describe
        return describe(self, stats, size)

    def profile(self, dates: str | Sequence[str] = (), by: str | None = None, size: str = "double") -> Result:
        from hairline.study.profile import profile
        return profile(self, dates, by, size)

    def distribution(self, variable: str, stats: Sequence[str] = ("median_iqr",), size: str = "double") -> Result:
        from hairline.study.compare import distribution
        return distribution(self, variable, stats, size)

    def compare(self, variable: str, size: str = "double") -> Result:
        from hairline.study.compare import compare
        return compare(self, variable, size)

    def survival(self, fit=None, size: str = "double") -> Result:
        from hairline.study.outcomes import survival
        return survival(self, fit, size)

    def over_time(self, date: str, value: str, window: int = 7, size: str = "double") -> Result:
        from hairline.study.trends import over_time
        return over_time(self, date, value, window, size)

    def effects(self, model_or_table, measure: str | None = None, size: str = "double", **options) -> Result:
        """Effects from a model or a table; options: study_column, estimate, low, high, exponentiate, digits."""
        from hairline.study.outcomes import effects
        return effects(self, model_or_table, measure, size, **options)


KINDS = ("numeric", "categorical")


def check_kinds(kinds: Mapping[str, str]) -> None:
    """Variables are numeric or categorical; dates are followed over time, not summarised in a table."""
    for name, kind in kinds.items():
        if kind == "date":
            raise ValueError(f"hairline: study: '{name}' holds dates, which tables do not summarise; leave it out of "
                             f"variables and follow a measure over it with over_time()")
        if kind not in KINDS:
            raise ValueError(f"hairline: study: type {kind!r} for '{name}' is not one of {', '.join(KINDS)}")


def checked_study_digits(data: pd.DataFrame, digits: Mapping[str, int] | None) -> dict[str, int]:
    """Decimals by variable: columns of the data, each with a whole number."""
    if digits is not None and not isinstance(digits, Mapping):
        raise ValueError("hairline: study: digits names each variable's decimals ({'haemoglobin': 1}); "
                         f"got {digits!r}")
    for name, places in (digits or {}).items():
        if name not in data.columns:
            raise ValueError(f"hairline: study: digits names '{name}', which is not in the data; columns: "
                             f"{', '.join(map(str, data.columns))}")
        check_digits(places, "study")
    return dict(digits or {})


def check_order(order: Sequence[str] | None) -> None:
    """Each group once in `order`; a repeated name would analyse the same rows twice."""
    for name in dict.fromkeys(order or ()):
        count = list(order).count(name)
        if count > 1:
            times = "twice" if count == 2 else f"{count} times"
            raise ValueError(f"hairline: study: order names '{name}' {times}; name each group once")


def unit_findings(roles: dict[str, str], variables: list[str], types: dict[str, str],
                  units: Mapping[str, str]) -> list[Finding]:
    """Numeric variables (and follow-up time) need a unit, so mixed tables and panels say what they measure."""
    measured = [*([roles["time"]] if "time" in roles else []), *(name for name in variables
                                                              if types.get(name) == "numeric")]
    missing = [str(name) for name in measured if not units.get(name)]
    if not missing:
        return []
    return [Finding("warning", ", ".join(missing), "numeric columns without a unit", (),
                    "give each a unit, for example years or mmol/l, so tables and panels name it")]


def run_checks(data: pd.DataFrame, roles: dict[str, str], variables: list[str], groups: list[str],
               kinds: Mapping[str, str]) -> list[Finding]:
    limit, columns = load_tokens()["study"]["example_rows"], set(data.columns)
    named = [*roles.items(), *(("variable", name) for name in variables)]
    choices = f"use one of: {', '.join(map(str, data.columns))}"
    findings = [Finding("error", name, f"not in the data (role: {role})", (), choices)
                for role, name in named if name not in columns]
    checks = {"time": time_findings, "event": event_findings}
    for role in ("time", "event"):
        if roles.get(role) in columns:
            findings += checks[role](data, roles[role], limit)
    if roles.get("group") in columns:
        findings += group_findings(data, roles["group"], groups, limit)
    if roles.get("id") in columns:
        findings += id_findings(data, roles["id"], limit)
    for name in (name for name in variables if name in columns):
        findings += missing_values(data, name, limit) + spellings(data, name, limit) + numbers_as_text(data, name)
        findings += numeric_findings(data, name, limit) if kinds.get(name) == "numeric" else []
    return findings


def study(data: pd.DataFrame, group: str | None = None, time: str | None = None, event: str | None = None,
          id: str | None = None, variables: Sequence[str] | None = None, *, labels: Mapping[str, str] | None = None,
          types: Mapping[str, str] | None = None, order: Sequence[str] | None = None,
          unit: str | Sequence[str] | None = None, units: Mapping[str, str] | None = None,
          digits: Mapping[str, int] | None = None) -> Study:
    """Describe a dataset once: the comparison `group`, follow-up `time` and `event`, the `id` (describe, compare
    and distribution refuse a variable with more than one row per id), the `variables` to characterise (default:
    every other column) and their `units` ({"age": "years"}). `unit` is what a row is in the texts: a plural noun
    ("patients"; one reads "1 patient") or a singular and plural pair (("mouse", "mice")). `digits` sets a variable's
    decimals ({"haemoglobin": 1}) in every table, text and figure of the study; otherwise its values' size and spread
    decide.
    Checks run now; print the study to read them."""
    if not isinstance(data, pd.DataFrame):
        raise ValueError(f"hairline: study: data must be a pandas DataFrame; got {type(data).__name__}")
    if not len(data):
        raise ValueError("hairline: study: the data has no rows")
    twice = data.columns[data.columns.duplicated()]
    if len(twice):
        raise ValueError(f"hairline: study: the data has two columns named '{twice[0]}'; rename one")
    # Rows are counted by position from here on; a repeated or shuffled index would pair the wrong ones.
    data = data.reset_index(drop=True)
    roles = {role: column for role, column in zip(ROLES, (group, time, event, id), strict=True) if column is not None}
    used = set(roles.values())
    names = list(variables) if variables is not None else [column for column in data.columns if column not in used
                                                           and infer_type(data[column]) != "date"]
    kinds = {name: (types or {}).get(name) or infer_type(data[name]) for name in names if name in data.columns}
    check_kinds(kinds)
    repeated = next((name for name in names if names.count(name) > 1), None)
    if repeated is not None:
        raise ValueError(f"hairline: study: variables names '{repeated}' twice; name each variable once")
    if order is not None and group is None:
        raise ValueError("hairline: study: order lists groups, but no group column is given; pass group= or leave "
                         "out order")
    order = [level_text(name) for name in order] if order is not None else None
    check_order(order)
    groups = list(order) if order else (levels(data[group], ordered=False) if group in data.columns else [])
    checks = run_checks(data, roles, names, groups, kinds) + unit_findings(roles, names, kinds, units or {})
    one, many = unit_nouns(load_tokens()["study"]["unit"] if unit is None else unit)
    result = Study(data, roles, names, dict(labels or {}), kinds, groups, many, checks, dict(units or {}), one,
                   unit is None, checked_study_digits(data, digits))
    if checks:
        warnings.warn(f"hairline: study: {findings_count(checks)}; print the study to read "
                      f"{'it' if len(checks) == 1 else 'them'}", stacklevel=2)
    return result
