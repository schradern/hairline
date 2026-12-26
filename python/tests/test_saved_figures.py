"""Saving: warnings about what a file would get wrong, and files that hold what was asked for."""

import numpy as np
import pandas as pd
from drawn import caught, drawn_texts
from matplotlib.ticker import FuncFormatter, MultipleLocator
from PIL import Image

import hairline as hl

COUNTS = pd.DataFrame({"ward": ["A", "B", "C"], "n": [3, 5, 9]})
POINTS = pd.DataFrame({"x": [0.0, 1, 2, 3], "y": [10.0, 30, 20, 90]})


def test_save_names_texts_that_collide(tmp_path):
    figure = hl.figure("Collide")
    figure.ax.plot([0, 1], [0, 1])
    figure.ax.text(0.5, 0.5, "First text")
    figure.ax.text(0.5, 0.5, "Second text")
    _, warned = caught(lambda: hl.save(figure, tmp_path / "collide", formats=["png"], dpi=72))
    assert len(warned) == 1 and "in collide.png, 'First text' and 'Second text' overlap" in warned[0]
    assert caught(lambda: hl.save(hl.bars(COUNTS, "ward", "n"), tmp_path / "clean", formats=["png"], dpi=72))[1] == []


def test_a_figure_saves_the_same_before_and_after_a_vector_file(tmp_path):
    figure = hl.bars(COUNTS, "ward", "n")
    hl.save(figure, tmp_path / "first", formats=["png"], dpi=72)
    hl.save(figure, tmp_path / "vector", formats=["svg", "pdf"])
    hl.save(figure, tmp_path / "second", formats=["png"], dpi=72)
    first, second = (np.asarray(Image.open(tmp_path / f"{name}.png")) for name in ("first", "second"))
    assert (first == second).all()


def test_tiff_is_opaque_unless_the_figure_is_transparent(tmp_path):
    figure = hl.bars(COUNTS, "ward", "n")
    hl.save(figure, tmp_path / "opaque", formats=["tiff"], dpi=72)
    hl.save(figure, tmp_path / "clear", formats=["tiff"], dpi=72, background="transparent")
    assert [Image.open(tmp_path / f"{name}.tiff").mode for name in ("opaque", "clear")] == ["RGB", "RGBA"]


def test_a_study_result_saves_like_a_figure(tmp_path):
    data = pd.DataFrame({"arm": ["Iron"] * 6 + ["Placebo"] * 6, "days": range(12)})
    study = caught(lambda: hl.study(data, group="arm"))[0]
    paths = hl.save(study.describe(), tmp_path / "table", formats=["png"], dpi=72)
    assert [path.name for path in paths] == ["table.png", "table.csv"] and all(path.exists() for path in paths)


def test_close_frees_the_figure():
    import matplotlib.pyplot as plt
    before = len(plt.get_fignums())
    figure = hl.bars(COUNTS, "ward", "n")
    figure.close()
    assert len(plt.get_fignums()) == before


def test_letters_mark_panels_without_a_header():
    figure = hl.figure("Two panels", panels=2, panel_letters=True)
    for axes in figure.axes:
        axes.plot([0, 1], [0, 1])
    assert {"A", "B"} <= set(drawn_texts(figure))


def test_ticks_set_by_the_reader_are_kept(tmp_path):
    figure = hl.scatter(POINTS, "x", "y")
    figure.axes[0].set_xticks([0, 1.5, 3], ["pre", "mid", "post"])
    figure.axes[0].yaxis.set_major_locator(MultipleLocator(25))
    figure.axes[0].yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.0f} mg"))
    for _ in range(2):
        hl.save(figure, tmp_path / "ticks", formats=["png"], dpi=72)
        texts = drawn_texts(figure)
        assert {"pre", "mid", "post", "25 mg", "50 mg"} <= set(texts)


def test_the_download_holds_the_plotted_numbers_unrounded(tmp_path):
    data = pd.DataFrame({"ward": ["A", "B"], "change": [-12.54321, 1200.25]})
    page = hl.save(hl.bars(data, "ward", "change"), tmp_path / "raw.html")[0].read_text(encoding="utf-8")
    assert "-12.54321" in page and "1200.25" in page


def test_a_report_keeps_one_text_size_and_no_doubled_titles():
    report = hl.report("Quality")
    report.add(hl.bars(COUNTS, "ward", "n", title="Stays"))
    report.add(hl.bars(COUNTS, "ward", "n", title="Stays", size="single"), "One column.")
    report.add(hl.table(COUNTS, "Counts"))
    page, text = report.html(), report.markdown()
    assert "<figcaption><b>Figure 1.</b></figcaption>" in page and "<b>Figure 2.</b> One column." in page
    assert page.count("max-width:") >= 2 and "<b>Table 1.</b> Counts" in page
    assert "![Figure 1. Stays. Bar chart. Highest: C (9); lowest: A (3).]" in text


def test_a_colour_key_wraps_instead_of_running_off():
    names = [f"Reason number {index} with a long name" for index in range(1, 7)]
    data = pd.DataFrame({"ward": ["A", "B"] * 6, "reason": np.repeat(names, 2), "n": range(1, 13)})
    figure = hl.bars(data, "ward", "n", by="reason", stacked=True)
    assert hl.check_layout(figure) == [] and set(names) <= set(drawn_texts(figure))


def test_long_arm_names_leave_the_curve_its_room():
    names = {"Standard care with usual physiotherapy": 0, "Early mobilisation protocol, twice daily": 1}
    data = pd.DataFrame({"months": list(range(1, 11)) * 2, "died": [1, 0] * 10,
                         "arm": np.repeat(list(names), 10)})
    figure = hl.kaplan_meier(data, "months", "died", by="arm", size="single")
    figure.figure.canvas.draw()
    assert hl.check_layout(figure) == [] and figure.plot_boxes[0].width > 0.6 * figure.figure.get_figwidth() * 72


def test_forest_over_many_powers_of_ten_thins_its_ticks():
    trials = pd.DataFrame({"study": list("abc"), "estimate": [0.45, 0.0123, 12.5], "low": [0.2, 0.0004, 1.2],
                           "high": [1.02, 0.4, 130.0]})
    figure = hl.forest(trials, pooled="random")
    assert hl.check_layout(figure) == []


def test_many_small_segments_move_to_a_key():
    data = pd.DataFrame({"route": ["Home", "Rehabilitation facility", "Nursing home", "Other hospital", "Died",
                                   "Left against medical advice", "Unknown"], "n": [800, 120, 90, 60, 30, 3, 1]})
    for size in ("single", "double"):
        figure = hl.donut(data, "route", "n", size=size)
        texts = " ".join(drawn_texts(figure))
        assert hl.check_layout(figure) == [] and all(route in texts for route in data["route"])
