"""Reading study columns the same way in both languages: missing values, numbers stored as text, level names."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from hairline.numbers import word

NUMBER = re.compile(r"^\s*[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?\s*$")


def is_blank(value: object) -> bool:
    return isinstance(value, str) and not value.strip()


def is_missing(series: pd.Series) -> pd.Series:
    """Missing: NA/NaN/None, or text that is empty after stripping spaces. Only text can be blank, so numbers and
    dates are read by their NA alone, and text once per distinct value."""
    missing = series.isna()
    if isinstance(series.dtype, pd.CategoricalDtype):
        blank = [name for name in series.cat.categories if is_blank(name)]
        return missing | series.isin(blank) if blank else missing
    if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
        return missing
    texts = per_value(series, is_blank)
    return missing | (texts.astype(bool) if texts is not None else series.map(is_blank).astype(bool))


# Columns of one kind of value, which hashing keeps apart exactly as level_text() writes them apart.
ONE_KIND = ("string", "boolean", "integer", "floating", "mixed-integer-float", "empty", "datetime", "date")


def per_value(series: pd.Series, function) -> pd.Series | None:
    """`function` of every non-missing value, called once per distinct value; None where hashing could merge values
    the function tells apart (True beside 1 hash alike but read 'Yes' and '1') or cannot hash them. Missing values
    get None."""
    if pd.api.types.infer_dtype(series, skipna=True) not in ONE_KIND:
        return None
    try:
        codes, uniques = pd.factorize(series, use_na_sentinel=True)
    except TypeError:
        return None
    results = np.empty(len(uniques) + 1, dtype=object)
    results[:-1] = [function(value) for value in uniques]
    return pd.Series(results[codes], index=series.index, dtype=object)


def level_text(value: object) -> str:
    """A category as text: booleans as Yes/No; floats with 15 significant digits (17 from 1e15, where whole numbers
    such as ids need them to stay apart), never in scientific notation, whole ones without '.0' and -0 as 0 (as in
    R)."""
    if isinstance(value, (bool, np.bool_)):
        return word("yes") if value else word("no")
    if isinstance(value, (float, np.floating)) and np.isfinite(value):
        digits = 17 if abs(value) >= 1e15 else 15
        return np.format_float_positional(float(value) + 0.0, precision=digits, unique=False, fractional=False,
                                          trim="-")
    return str(value)


def level_texts(series: pd.Series) -> pd.Series:
    """level_text() of every value, as `series.map(level_text)` gives it, computed once per distinct value."""
    if isinstance(series.dtype, pd.CategoricalDtype):
        return series.map(level_text)
    texts = per_value(series, level_text)
    if texts is None:
        return series.map(level_text)
    missing = series.isna().to_numpy()
    if missing.any():
        texts[missing] = series[missing].map(level_text)
    return texts


def levels(series: pd.Series, ordered: bool = True) -> list[str]:
    """Non-missing categories: a categorical column's own order; otherwise sorted (as numbers when all are
    numbers, else by code point, as R's radix sort); with `ordered=False`, order of first appearance."""
    present = list(dict.fromkeys(level_texts(series[~is_missing(series)])))
    if isinstance(series.dtype, pd.CategoricalDtype):
        return [name for name in map(level_text, series.cat.categories) if name in present]
    if not ordered:
        return present
    if all(NUMBER.match(name) for name in present):
        return sorted(present, key=float)
    return sorted(present)


def is_text(series: pd.Series) -> bool:
    return not pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def infer_type(series: pd.Series) -> str:
    """Date for dates and times; numeric when stored as numbers with more than two distinct values; otherwise
    categorical."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return "date"
    if is_text(series) or pd.api.types.is_bool_dtype(series):
        return "categorical"
    return "numeric" if series[~is_missing(series)].nunique() > 2 else "categorical"


def numbers(series: pd.Series) -> np.ndarray:
    """Non-missing values as floats."""
    return series[~is_missing(series)].astype(float).to_numpy()


def row_numbers(mask: pd.Series, limit: int) -> list[int]:
    """1-based positions of the first `limit` rows where `mask` holds."""
    return [int(position) + 1 for position in np.flatnonzero(mask.to_numpy())[:limit]]
