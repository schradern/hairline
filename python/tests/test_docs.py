"""The examples of the README, the colour guide and every chart's help run as printed."""

import inspect
import re
import shutil
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pytest

import hairline as hl

ROOT = Path(__file__).parents[2]
DOCUMENTS = ["README.md", "docs/guide/colours.md"]
CHARTS = [name for name in hl.__all__ if inspect.isfunction(getattr(hl, name))
          and "Example::" in (getattr(hl, name).__doc__ or "")]


@pytest.mark.parametrize("document", DOCUMENTS)
def test_the_examples_run_as_printed(document, tmp_path, monkeypatch):
    if not (ROOT / document).exists() or not (ROOT / "gallery" / "data").exists():
        pytest.skip("the documents and the gallery's data come with the repository, not with the package")
    for folder in ("gallery/data", "brands"):
        shutil.copytree(ROOT / folder, tmp_path / folder)
    monkeypatch.chdir(tmp_path)
    blocks = re.findall(r"```python\n(.*?)```", (ROOT / document).read_text(encoding="utf-8"), re.S)
    names: dict = {}
    for number, block in enumerate(blocks, 1):
        exec(compile(block, f"{document}, Python example {number}", "exec"), names)
    plt.close("all")


def test_every_chart_has_an_example():
    assert len(CHARTS) == 29


@pytest.mark.parametrize("chart", CHARTS)
def test_a_charts_example_draws(chart):
    code = textwrap.dedent(getattr(hl, chart).__doc__.split("Example::")[1].strip("\n"))
    *setup, call = re.split(rf"(?=^hl\.{chart}\()", code, flags=re.M)
    names = {"pd": pd, "hl": hl}
    exec("".join(setup), names)
    figure = eval(call.strip(), names)
    assert hl.check_layout(figure) == []
    figure.close()


def test_the_chart_guide_names_every_chart():
    guide = ROOT / "docs" / "guide" / "charts.md"
    if not guide.exists():
        pytest.skip("the guide comes with the repository, not with the package")
    text = guide.read_text(encoding="utf-8")
    assert [chart for chart in CHARTS if f"`{chart}`" not in text or f"`hl_{chart}`" not in text] == []
