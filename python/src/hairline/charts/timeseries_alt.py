"""The description of a time series for its alt text: where each series' line starts, ends and is highest. The line
is the one the chart emphasises, the rolling mean (or with `summary=` the centre), not the raw values under it.
Mirrored in R's timeseries_alt.R."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from hairline.alt_text import described
from hairline.charts.timeseries_summary import summary_series
from hairline.interactive import number_texts
from hairline.numbers import locale_symbols, snap_noise, word
from hairline.ticks import are_years
from hairline.tokens import load_tokens


def rolling_line(rows: pd.DataFrame, x: str, y: str, window: int) -> pd.DataFrame:
    """The trailing mean as `x` and `value`, one point per x: rows that share one are averaged first, so the line does
    not depend on their order."""
    means = rows.groupby(x, sort=True)[y].mean()
    smooth = means.rolling(int(window), min_periods=1).mean()
    return pd.DataFrame({"x": means.index, "value": smooth.to_numpy(dtype=float)})


def series_line(rows: pd.DataFrame, x: str, y: str, window: int, marks: tuple[str, str | None] | None) -> pd.DataFrame:
    """The drawn line of one series as `x` and `value`, in order of x, without its missing points."""
    if marks:
        found = summary_series(rows, x, y, *marks)
        line = pd.DataFrame({"x": found[x].to_numpy(), "value": found["centre"].to_numpy(dtype=float)})
    else:
        line = rolling_line(rows, x, y, window)
    return line[line["x"].notna() & np.isfinite(line["value"])].reset_index(drop=True)


def moment_texts(values: pd.Series, locale: str) -> list[str]:
    """X values as the tooltips write them: dates in the locale (2025-01-31, 31.01.2025), with the clock time when
    any point has one (and its seconds when any has those); numbers by the shared digits rule."""
    if not pd.api.types.is_datetime64_any_dtype(values):
        if are_years(values):
            return [str(round(value)) for value in values]
        return number_texts(values.to_numpy(dtype=float), False, locale=locale)
    moments = values.dt.round("s")
    seconds = bool((moments.dt.second != 0).any())
    timed = seconds or bool(((moments.dt.hour != 0) | (moments.dt.minute != 0)).any())
    day = locale_symbols(locale)["date_format"]
    shape = f"{day} %H:%M:%S" if seconds else f"{day} %H:%M" if timed else day
    return list(moments.dt.strftime(shape))


def course(name: str, xs: list[str], values: list[str], line: pd.DataFrame, locale: str) -> str:
    """One series: from its first value to its last, and where it is highest (the earliest, on a tie): at its start,
    its end, or a point between, named."""
    suffix = "" if name else "_alone"
    if len(line) == 1:
        return word(f"line_point{suffix}", locale, name=name, value=values[0], when=xs[0])
    peak = int(np.argmax([snap_noise(value) for value in line["value"]]))
    highest = word("peak_start", locale) if peak == 0 else word("peak_end", locale) if peak == len(line) - 1 else \
        word("peak_at", locale, peak=values[peak], when=xs[peak])
    return word(f"line_course{suffix}", locale, name=name, first=values[0], start=xs[0], last=values[-1],
                end=xs[-1], highest=highest)


def timeseries_description(lines: Sequence[tuple[str, pd.DataFrame]], percent: bool, locale: str,
                           digits: int | None = None) -> str:
    """'Line chart. ICU: from 41 (2025-01-01) to 52 (2025-12-01), highest 55 (2025-08-01). …' for the first
    `alt_text.max_series` series with points, then how many more; the values share `digits` or one digits rule."""
    shown = [(name, line) for name, line in lines if len(line)]
    if not shown:
        return described("kind_lines", "", locale)
    every = pd.concat([line for _, line in shown], ignore_index=True)
    xs, values = moment_texts(every["x"], locale), number_texts(every["value"].to_numpy(), percent, digits, locale)
    most, sentences, start = load_tokens()["alt_text"]["max_series"], [], 0
    for name, line in shown:
        end = start + len(line)
        if len(sentences) < most:
            sentences.append(course(name, xs[start:end], values[start:end], line, locale))
        start = end
    left = len(shown) - len(sentences)
    if left:
        sentences.append(word("more_series_one", locale) if left == 1 else word("more_series_many", locale, n=left))
    return described("kind_lines", " ".join(sentences), locale)
