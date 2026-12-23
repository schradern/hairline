"""Shared helpers for the Python gallery scripts."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

import hairline as hl
from hairline.export import figure_alt
from hairline.interactive import figure_targets
from hairline.phone import phone_size_mm

GALLERY = Path(__file__).resolve().parents[1]
OUT = GALLERY / "out" / "python"
FRAME_KEYS = ["left", "right", "title_baselines", "subtitle_baselines", "legend_row_centers", "panels",
              "panel_header_baselines", "panel_header_lines", "y_title_left", "y_title_baseline", "x_title_baseline",
              "caption_baselines", "plot_boxes", "drawing_texts", "table_baselines",
              "table_value_xs", "header_run_xs", "x_title_row_baselines"]


def data(name: str) -> pd.DataFrame:
    return pd.read_csv(GALLERY / "data" / f"{name}.csv")


def finish(figure: hl.HairlineFigure, name: str) -> None:
    """Save PDF + PNG and the frame report used by the parity check."""
    formats = ("pdf", "png", "html") if os.environ.get("HAIRLINE_GALLERY_HTML") else ("pdf", "png")
    hl.save(figure, OUT / name, formats=formats)
    targets = {**figure_targets(figure), "alt": figure_alt(figure), "phone_mm": phone_size_mm(figure)}
    (OUT / f"{name}.targets.json").write_text(json.dumps(targets, indent=1, ensure_ascii=False))
    (OUT / f"{name}.audit.json").write_text(json.dumps(hl.check_layout(figure), indent=1, ensure_ascii=False))
    report = figure.layout_report()
    (OUT / f"{name}.layout.json").write_text(json.dumps({key: report.get(key) for key in FRAME_KEYS}, indent=1))
