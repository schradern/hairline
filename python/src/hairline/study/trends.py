"""over_time(): one measure over calendar time by group, as small multiples with a trailing mean."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd

from hairline.charts.common import titled
from hairline.charts.timeseries import iso_datetimes, timeseries
from hairline.numbers import format_number, word
from hairline.study.columns import is_missing, is_text, numbers
from hairline.study.compare import present_rows, require_values
from hairline.study.describe import counted_rows, group_role, subsets
from hairline.study.result import Result, figure_for
from hairline.study.summaries import (
    left_out_text,
    listed,
    mean_text,
    stat_label,
    summary_numbers,
    summary_text,
)

if TYPE_CHECKING:
    from hairline.study.model import Study


def dated_rows(study: Study, date: str, value: str) -> pd.DataFrame:
    """Rows with the date and the value present; ISO date text becomes dates, anything else is refused."""
    if date not in study.data.columns:
        raise ValueError(f"hairline: over_time: date column '{date}' is not in the data; columns: "
                         f"{', '.join(map(str, study.data.columns))}")
    data = present_rows(study, value)
    data = data[~is_missing(data[date])]
    if is_text(data[date]):
        parsed = iso_datetimes(data[date])
        if parsed.isna().any():
            bad = data[date][parsed.isna()].iloc[0]
            raise ValueError(f"hairline: over_time: '{date}' has {bad!r}, which is not an ISO date (2025-01-31)")
        data = data.assign(**{date: parsed})
    return data.assign(**{value: data[value].astype(float)})


def over_time(study: Study, date: str, value: str, window: int = 7, size: str = "double") -> Result:
    """Per group the raw values and a trailing mean over `window` observations; the table gives n, mean and
    median (IQR) over the whole period."""
    study.require([study.group, value], "over_time")
    if study.types.get(value) != "numeric":
        raise ValueError(f"hairline: over_time: '{value}' is not numeric")
    data, label = dated_rows(study, date, value), study.label_unit(value)
    sizes = {name: len(rows) for name, rows in (subsets(study)[:-1] if study.group else subsets(study))}
    key = study.group_key
    # The decimals come from the rows drawn: dated, and in the study's groups.
    writing = study.writing(value, numbers(data[data[key].isin(list(sizes))][value]))
    found = {name: summary_numbers(numbers(data[data[key] == name][value]), ("mean_sd", "median_iqr"),
                                   size - int((data[key] == name).sum()))
             for name, size in sizes.items()}
    names = [name for name in sizes if found[name]["n"]]
    require_values(names, value, "over_time")
    rows = [[name, format_number(found[name]["n"], 0), summary_text(found[name], "mean_sd", **writing),
             summary_text(found[name], "median_iqr", **writing)] for name in names]

    def draw():
        drawn = timeseries(data.sort_values(date), x=date, y=value, by=key if study.group else None, order=names,
                           window=window, title=titled("over_time", value=study.label(value)),
                           digits=study.digits.get(value), size=size)
        if study.measure(value):
            drawn.y_title(study.measure(value))
        return drawn
    figure = figure_for("over_time", names, "groups", draw)
    means = [mean_text(found[name]["mean"], writing["digits"], writing["whole"]) for name in names]
    parts = listed([f"{name} {mean}" for name, mean in zip(names, means, strict=True)])
    counted = counted_rows(study, {"variable": value, **group_role(study), "date": date})
    text = word("over_time_mean", label=label, parts=parts) + \
        left_out_text(counted, (word("study_row_one"), word("study_row_many")))
    columns = [word("study_group"), "n", stat_label("mean_sd"), stat_label("median_iqr")]
    return Result(figure, pd.DataFrame(rows, columns=columns),
                  dict(zip(names, means, strict=True)), text, {"rows": counted, "groups": found})
