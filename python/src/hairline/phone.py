"""The figure laid out again for a phone, carried by the HTML export beside the full one: the same chart at a width
where its text keeps a readable size, instead of the whole figure shrunk."""

from __future__ import annotations

import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING

from hairline.errors import HairlineLayoutError
from hairline.figure import MM_PER_INCH
from hairline.tokens import load_tokens

if TYPE_CHECKING:
    from hairline.figure import HairlineFigure


def size_mm(owner: HairlineFigure) -> tuple[float, float]:
    width, height = owner.figure.get_size_inches()
    return float(width) * MM_PER_INCH, float(height) * MM_PER_INCH


@contextmanager
def size_kept(owner: HairlineFigure) -> Iterator[None]:
    """Lets the figure be resized inside; afterwards it has its exact size and layout back."""
    before = tuple(owner.figure.get_size_inches())
    try:
        yield
    finally:
        # Without forwarding, which would round the size to the canvas's whole pixels.
        owner.figure.set_size_inches(before, forward=False)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            owner.figure.get_layout_engine().execute(owner.figure)


def layout_problems(owner: HairlineFigure) -> tuple[int, set[str]]:
    """How many texts collide or leave the figure at its present size, and what it warns of (key numbers dropped)."""
    from hairline.layout.audit import check_layout
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        findings = len(check_layout(owner))
    return findings, {str(item.message) for item in caught}


def phone_size_mm(owner: HairlineFigure) -> tuple[float, float] | None:
    """The narrowest of the phone widths (`phone.widths_mm`, per pt of the base size) at which the figure lays out as
    cleanly as it does now, with its height there; None for a figure that is narrow already, places its labels for
    its own size (a map) or fits none of them."""
    base = owner.settings.base_size
    widths = [step * base for step in load_tokens()["phone"]["widths_mm"]]
    if owner.keeps_layout or owner.table_data is not None or size_mm(owner)[0] <= widths[-1]:
        return None
    findings, warned = layout_problems(owner)
    with size_kept(owner):
        for width in widths:
            try:
                owner.resize(width_mm=width)
                found, new = layout_problems(owner)
            except HairlineLayoutError:
                continue
            if found <= findings and new <= warned:
                return size_mm(owner)
    return None
