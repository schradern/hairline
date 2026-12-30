"""Gallery overview sheets: every chart type on one page per language, and Python next to R for each chart.

Run after the gallery scripts (tools/parity.py runs them); writes gallery/out/overview_<language>.{png,pdf} and
gallery/out/overview_parity.png.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import matplotlib.image as mpimg

import hairline as hl

REPO = Path(__file__).resolve().parents[1]
CHARTS = [("bars_admissions", "Bar chart"), ("bars_stacked", "Stacked bars"), ("bars_percent", "100 % stacked bars"),
          ("dotplot_rates", "Dot plot with intervals"),
          ("scatter_fit", "Scatter with fit"), ("scatter_density", "Scatter in hexagons"),
          ("correlation_patients", "Correlation heatmap"),
          ("raincloud_stay", "Raincloud"), ("spread_occupancy", "Spread rows"),
          ("ridgeline_ages", "Ridgeline"), ("km_trial", "Kaplan–Meier"),
          ("forest_meta", "Forest plot"),
          ("funnel_trials", "Funnel plot"), ("risk_of_bias_trials", "Risk of bias"), ("prisma_review", "PRISMA flow"),
          ("donut_discharge", "Donut"), ("donut_nested", "Nested donut"), ("partition_discharge", "Partition bars"),
          ("waffle_discharge", "Waffle chart"),
          ("sankey_budget", "Sankey"), ("arcs_pathways", "Arc diagram"),
          ("chord_transfers", "Chord diagram"), ("venn_comorbidities", "Venn diagram"),
          ("map_helicopter", "Map: reach rings and flight times"), ("map_sites", "Map: charts on locations"),
          ("map_transfers", "Map: numbers per place"), ("map_distances", "Map: distances as areas"),
          ("map_years", "Map: numbers by year"),
          ("map_coverage", "Map: coverage of several bases"), ("map_catchments", "Map: catchment areas"),
          ("study_describe", "Study: cohort overview"), ("study_profile", "Study: the cohort at a glance"),
          ("study_profile_sex", "Study: the cohort by sex"),
          ("bars_facets", "Facets with their own scale"), ("spread_doses", "Spread rows, discrete doses"),
          ("table_characteristics", "Table for documents"), ("unit_day", "Lanes and levels over the day"),
          ("swimlanes_day", "Swimlanes for one day"),
          ("likert_visits", "Diverging bars for ratings"), ("spread_importance", "Spread rows in sections"),
          ("bars_sources", "Multiple choice, share of respondents"), ("bars_answers", "Answers named inside"),
          ("scatter_sites", "Facets on a scatter"), ("spread_years", "Facets as blocks of rows"),
          ("ridgeline_sites", "Facets on a ridgeline"),
          ("raincloud_means", "Summary marks and numbers"), ("dotplot_means", "Means with their 95% CI"),
          ("spread_compare", "Comparisons as numbers"), ("spread_columns", "Other measures as written columns"),
          ("surface_hours", "3D surface beside its heatmap"),
          ("heatmap_hours", "Heatmap"),
          ("heatmap_margins", "Heatmap with marginal bars"),
          ("process", "Process in swimlanes"),
          ("occupancy_rows", "Time series, two levels of detail"), ("grid_panels", "Small multiples"),
          ("theme_scatter", "Scatter with the theme"), ("brand_example", "Brand file"),
          ("colour_sets", "Colour sets")]
LANGUAGES = {"python": "Python", "r": "R"}
SHEET_WIDTH_MM = 420
OVERVIEW_DPI = 200


def missing_images(gallery: Path) -> list[str]:
    return [f"{language}/{name}.png" for language in LANGUAGES for name, _ in CHARTS
            if not (gallery / "out" / language / f"{name}.png").exists()]


def tile(figure: hl.HairlineFigure, index: int, path: Path, title: str) -> None:
    image = mpimg.imread(path)
    figure.axes[index].imshow(image, interpolation="lanczos")
    figure.axes[index].set_aspect("auto")
    figure.bare(index, aspect=image.shape[0] / image.shape[1])
    figure.panel_header(index, title)


def sheet(tiles: list[tuple[Path, str]], columns: int, title: str, subtitle: str, output: Path) -> None:
    rows = math.ceil(len(tiles) / columns)
    tile_width = (SHEET_WIDTH_MM - 30) / columns
    figure = hl.figure(title, subtitle=subtitle, caption="Synthetic data throughout; each tile is a gallery PNG.",
                       width_mm=SHEET_WIDTH_MM, height_mm=rows * (tile_width * 0.74 + 12) + 45, panels=len(tiles),
                       layout="compose", columns=columns)
    for index, (path, label) in enumerate(tiles):
        tile(figure, index, path, label)
    hl.save(figure, output, formats=("png", "pdf"), dpi=OVERVIEW_DPI)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gallery", type=Path, default=REPO / "gallery", help="gallery folder with out/<language>")
    gallery = parser.parse_args().gallery
    missing = missing_images(gallery)
    if missing:
        sys.stderr.write("".join(f"hairline overview: {gallery / 'out' / path} is missing; run the gallery first\n"
                                 for path in missing))
        return 1
    hl.use(brand=False)
    out = gallery / "out"
    for language, label in LANGUAGES.items():
        sheet([(out / language / f"{name}.png", title) for name, title in CHARTS], 3, "hairline chart gallery",
              f"Every chart type, drawn by the {label} package", out / f"overview_{language}")
    pairs = [(out / language / f"{name}.png", f"{title} · {label}") for name, title in CHARTS
             for language, label in LANGUAGES.items()]
    sheet(pairs, 2, "hairline in Python and R", "The same gallery script in both languages, side by side",
          out / "overview_parity")
    return 0


if __name__ == "__main__":
    sys.exit(main())
