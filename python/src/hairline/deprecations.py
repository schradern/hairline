"""Arguments on their way out: each still works until hairline 0.7, with a FutureWarning (shown to everyone, unlike a
DeprecationWarning) that names the way to write it now."""

from __future__ import annotations

import warnings

REMOVED_IN = "0.7"
# The user's call: warn() is called by renamed() or default_show_n(), which a chart function calls.
CALLER = 4


def warn(chart: str, message: str) -> None:
    warnings.warn(f"hairline: {chart}: {message}", FutureWarning, stacklevel=CALLER)


def renamed(chart: str, old: str, new: str, old_value: object, new_value: object) -> object:
    """The value of an argument that has a new name: the new one, else the old one with a warning. Both at once is
    an error, as they would disagree."""
    if old_value is None:
        return new_value
    if new_value is not None:
        raise ValueError(f"hairline: {chart}: give {new}= alone; {old}= is its old name")
    warn(chart, f"{old}= is now {new}=; {old}= stops working in hairline {REMOVED_IN}")
    return old_value


def default_show_n(chart: str, show_n: bool | None) -> bool:
    """`show_n` as given; not given, the current default (no n) with a warning that it changes."""
    if show_n is not None:
        return bool(show_n)
    warn(chart, f"from hairline {REMOVED_IN} it writes each group's n by default, as raincloud and dot plot do; "
                f"pass show_n=False to keep this figure as it is, or show_n=True")
    return False
