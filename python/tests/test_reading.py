"""What the interactive figure says at a place (hairline-reading.js), run in node on the targets both packages write."""

import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

import hairline as hl
from hairline.interactive import figure_targets

READING_SCRIPT = Path(__file__).parents[1] / "src" / "hairline" / "data" / "interactive" / "hairline-reading.js"


def ask(figure, expression: str):
    """The value of a JavaScript `expression` over the figure's `data` and its `reader`."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = (f"const read = require({json.dumps(str(READING_SCRIPT))});"
              "const data = JSON.parse(require('fs').readFileSync(0, 'utf8')), reader = read(data);"
              f"console.log(JSON.stringify({expression}));")
    return json.loads(subprocess.run([node, "-e", script], input=json.dumps(figure_targets(figure)),
                                     capture_output=True, text=True, check=True).stdout)


def rows(card: dict) -> list[tuple[str, str]]:
    return [(row["name"], row["value"]) for row in card["rows"]]


def two_lines(drawstyle: str = "default") -> hl.HairlineFigure:
    hl.use(brand=False)
    figure = hl.figure("Two lines", size="onehalf")
    figure.ax.plot([0, 2, 4], [1, 3, 2], label="North", drawstyle=drawstyle)
    figure.ax.plot([0, 1, 4], [5, 6, 7], label="South", drawstyle=drawstyle)
    figure.legend()
    return figure


def at_x(series: int, tip: int) -> str:
    return f"reader.moment(0, [data.series[{series}].tips[{tip}].at[0], data.panels[0][1] + 5])"


def test_a_line_panel_reads_every_line_at_the_nearest_moment():
    card = ask(two_lines(), at_x(0, 0))
    assert card["head"] == "0" and rows(card) == [("South", "5"), ("North", "1")]
    assert len(card["dots"]) == 2 and len(card["rules"]) == 1


def test_a_plain_line_is_silent_between_its_points_and_a_steps_line_keeps_its_value():
    assert rows(ask(two_lines(), at_x(0, 1))) == [("North", "3")]
    assert rows(ask(two_lines("steps-post"), at_x(0, 1))) == [("South", "6"), ("North", "3")]


def test_a_steps_line_says_nothing_after_its_end():
    hl.use(brand=False)
    figure = hl.figure("Ends early", size="onehalf")
    figure.ax.plot([0, 1, 2], [3, 2, 1], label="Short", drawstyle="steps-post")
    figure.ax.plot([0, 2, 5], [6, 5, 4], label="Long", drawstyle="steps-post")
    figure.legend()
    assert rows(ask(figure, at_x(1, 2))) == [("Long", "4")]


def test_pointing_at_one_line_keeps_the_others_quiet():
    card = ask(two_lines("steps-post"), "reader.moment(0, data.series[0].tips[1].at, data.series[0])")
    assert [row["quiet"] for row in card["rows"]] == [True, False]
    assert card["text"] == "North: 2, 3"


def test_panels_on_one_axis_answer_for_the_same_moment():
    hl.use(brand=False)
    days = pd.date_range("2025-01-01", periods=30)
    frame = pd.DataFrame([{"day": day, "unit": unit, "share": 0.5 + 0.01 * index} for unit in ("A", "B", "C")
                          for index, day in enumerate(days)])
    figure = hl.timeseries(frame, "day", "share", by="unit")
    card = ask(figure, "reader.tip(data.series[1], data.series[1].tips[10])")
    assert card["head"] == "2025-01-11"
    assert [row["name"] for row in card["rows"]] == ["A", "B", "C"] and len(card["rules"]) == 3


def test_a_crowded_panel_lists_the_lines_nearest_the_pointer():
    hl.use(brand=False)
    figure = hl.figure("Twelve lines", size="onehalf")
    for level in range(12):
        figure.ax.plot([0, 1], [level, level], label=f"Line {level}", color=f"#{level * 20:02x}4060")
    card = ask(figure, "reader.moment(0, data.series[11].tips[0].at)")
    assert [row["name"] for row in card["rows"]] == [f"Line {level}" for level in range(11, 3, -1)]


def test_bars_compare_the_groups_of_their_category():
    hl.use(brand=False)
    frame = pd.DataFrame({"unit": ["X", "X", "Y", "Y"], "sex": ["F", "M", "F", "M"], "n": [3, 4, 5, 6]})
    card = ask(hl.bars(frame, "unit", "n", by="sex"), "reader.tip(data.series[0], data.series[0].tips[1])")
    assert card["head"] == "Y" and rows(card) == [("F", "5"), ("M", "6")]
    assert [row["quiet"] for row in card["rows"]] == [False, True]


@pytest.mark.parametrize(("text", "head", "found", "body"), [
    ("Surgical: Median 4.2, IQR 2.6\u20136.4, n 64", "Surgical",
     [("Median", "4.2"), ("IQR", "2.6\u20136.4"), ("n", "64")], None),
    ("Surgical: Age (years) 61 (53\u201373), 95% CI 4.1\u20135.6", "Surgical",
     [("Age (years)", "61 (53\u201373)"), ("95% CI", "4.1\u20135.6")], None),
    ("Surgical: \u0394 Reference, p \u2013", None, [("Surgical", "\u0394 Reference, p \u2013")], None),
    ("Surgical: 0,62 [0,44; 0,88]", None, [("Surgical", "0,62 [0,44; 0,88]")], None),
    ("Hour 6, Week 1: 60%", None, [("Hour 6, Week 1", "60%")], None),
    ("Order test\nPhysician", None, [], "Order test\nPhysician"),
    ("2 points", None, [], "2 points"),
])
def test_a_written_tip_becomes_names_and_values(text, head, found, body):
    card = ask(two_lines(), f"reader.tip({{name: 'Surgical', color: '#000000', marks: [], tips: []}}, "
                            f"{{at: [0, 0], text: {json.dumps(text)}}})")
    assert (card.get("head"), rows(card), card.get("body")) == (head, found, body)
