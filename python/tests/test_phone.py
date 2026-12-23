"""The phone layout of the HTML export (phone.py): when a figure has one, and that it leaves the figure alone."""

import json
import warnings

import numpy as np
import pandas as pd
import pytest

import hairline as hl
from hairline.export import interactive_figure
from hairline.interactive import figure_targets, own_ids
from hairline.phone import phone_size_mm, size_mm


def curve(size: str = "double", **options) -> hl.HairlineFigure:
    hl.use(brand=False)
    figure = hl.figure("Two arms", size=size, **options)
    figure.ax.plot([0, 1, 2], [1, 3, 2], label="North")
    figure.ax.plot([0, 1, 2], [2, 1, 3], label="South")
    figure.legend()
    return figure


def crowded_bars() -> hl.HairlineFigure:
    hl.use(brand=False)
    names = ["Pneumonia", "Sepsis", "Stroke", "Trauma", "Cardiac arrest", "Pancreatitis"]
    frame = pd.DataFrame({"diagnosis": np.repeat(names, 2), "sex": ["F", "M"] * 6, "n": range(1, 13)})
    return hl.bars(frame, "diagnosis", "n", by="sex", size="double")


def targets_of(html: str) -> dict:
    return json.loads(html.split('class="hairline-targets">')[1].split("</script>")[0])


def test_a_wide_figure_gets_the_narrowest_clean_width_and_keeps_its_height():
    width, height = phone_size_mm(curve())
    assert width == pytest.approx(90, abs=0.5) and height == pytest.approx(size_mm(curve())[1], abs=0.5)


def test_a_figure_that_would_lose_key_numbers_takes_the_wider_step():
    figure = curve()
    figure.panel_header(0, "Survival", stats=[("Median", "6.3 vs 9.3"), ("HR", "0.62 [0.44; 0.88]"),
                                              ("Log-rank p", "0.007")])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert phone_size_mm(figure)[0] == pytest.approx(108, abs=0.5)


@pytest.mark.parametrize("make", [
    lambda: curve("single"),
    crowded_bars,
    lambda: hl.map(center=(10.0, 50.0), rings=[50], size="double"),
    lambda: hl.table(pd.DataFrame({"a": ["x"], "b": [1]}), "One row"),
], ids=["narrow already", "names do not fit", "a map", "a table"])
def test_figures_without_a_phone_layout(make):
    assert phone_size_mm(make()) is None


def test_the_export_leaves_the_figure_as_it_was():
    figure = curve()
    before = figure_targets(figure)
    size = tuple(figure.figure.get_size_inches())
    html = interactive_figure(figure)
    assert tuple(figure.figure.get_size_inches()) == size and figure_targets(figure) == before
    assert html.count('<div class="hairline-view') == 2


def test_both_layouts_say_the_same():
    targets = targets_of(interactive_figure(curve()))
    phone = targets["phone"]
    assert phone["width"] < targets["width"] and "csv" not in phone and "csv" in targets
    for full, narrow in zip(targets["series"], phone["series"], strict=True):
        assert [tip["text"] for tip in full["tips"]] == [tip["text"] for tip in narrow["tips"]]


def test_a_very_large_figure_carries_one_layout():
    hl.use(brand=False)
    figure = hl.figure("Many points", size="double")
    points = np.random.default_rng(1).normal(size=(30_000, 2))
    figure.ax.scatter(points[:, 0], points[:, 1], label="All")
    assert "phone" not in targets_of(interactive_figure(figure))


def test_the_phone_layout_has_ids_of_its_own():
    svg = """<clipPath id="a"/><g clip-path="url(#a)"/><use xlink:href="#b"/><rect id='c'/>"""
    assert own_ids(svg) == ("""<clipPath id="phone-a"/><g clip-path="url(#phone-a)"/>"""
                            """<use xlink:href="#phone-b"/><rect id='phone-c'/>""")
