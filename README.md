# hairline

**Clean, predictable figures for medical and data science, in Python and R.**

[![PyPI](https://img.shields.io/pypi/v/hairline?color=0a6ddd)](https://pypi.org/project/hairline/)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-0a6ddd)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-0a6ddd)](python/README.md)
[![R 4.3+](https://img.shields.io/badge/R-4.3%2B-0a6ddd)](r/README.md)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23456211.svg)](https://doi.org/10.5281/zenodo.23456211)

![ICU bed occupancy in small multiples, drawn with hairline](docs/images/hero.png)

hairline is a design system for scientific figures, as a pair of packages that draw the same figure in either
language: one frame for titles, legends, panels and captions, one type scale, colour-vision checked palettes,
and files ready for a journal, a report or a slide. You choose the data and the chart; hairline makes the
hundred small layout decisions, the same way every time.

- **One call per chart.** Twenty-eight chart types, from bar charts to Kaplan–Meier curves, forest plots, Sankey
  and PRISMA diagrams, lanes and staffing levels over the day, processes in swimlanes, heatmaps, 3D surfaces and
  tables for documents, each from a data frame and its column names.
- **Report-ready by default.** Facets with their own scale, incomplete periods drawn lighter, n per group,
  minimum n, clipped outliers and coarser colour groups are one argument each, and the caption says in the
  figure's locale what was left out or drawn differently.
- **The same figure in Python and R.** Both packages read one set of design tokens; a check runs every gallery
  figure in both languages and compares their layouts point by point.
- **Results, not only plots.** `study()` checks a data set once and returns a cohort description, group
  comparisons, effects, survival and change over time, each as a figure, a table, the key values and a
  sentence for the text.
- **Colours that hold.** Palettes checked for colour-blind readers, and a group keeps its colour in every chart.
- **Your institution's design.** One `_brand.yml` sets colours, fonts, text sizes and number format, in layers
  from institution to document and per export type.
- **Files ready to use.** PDF with embedded fonts, PNG and TIFF at 600 dpi, SVG with text as text, and
  interactive HTML with tooltips; files carry the figure's title and no timestamps.

![One question in four chart types, where patients go after the ICU: each destination keeps its colour and every figure has the same frame](docs/images/consistency.png)

Every chart puts its title, legend, panel names, numbers and caption in the same places, in the same type scale.
Names are set in ink and numbers recede; a key always starts at the left; an interval always reads
`0.62 [0.44; 0.88]`. Colours carry one meaning per session: a group keeps the colour it was first given, ordered
groups take the steps of one ramp (`colors="blues"`), and counts of people are shaded in greys so they never borrow
a group's colour.

The same holds for options: one question, one option, the same name in every chart that has the concept and in both
languages. `highlight`, `reference`, `key_title`, `x_title`, `min_n`, `sort`, `percent` and `facet` are built once
and shared, so `facet="site"` gives a scatter, a raincloud, a ridgeline or a bar chart a panel per site, and a
spread, dot plot or Likert chart a block of rows per site. The [options guide](docs/guide/options.md) shows which chart has which.

## Install

Python, from PyPI:

```bash
pip install hairline
```

R, from GitHub (the package is not on CRAN yet):

```r
pak::pak("schradern/hairline/r")
```

The development version of the Python package, with changes not yet released, installs from GitHub with
`pip install "hairline @ git+https://github.com/schradern/hairline#subdirectory=python"`.

Python 3.11 or later with matplotlib 3.11 or later; R 4.3 or later with ggplot2 4.0 or later. The bundled
font, Hairline Sans, needs no installation, except for PDFs from R on some computers:

| PDFs from | Font |
|---|---|
| Python | nothing to do |
| R on Linux, or on macOS with [XQuartz](https://www.xquartz.org) | nothing to do |
| R on macOS without XQuartz, or on Windows | run `hl_install_font()` once |

Restart R afterwards. If you skip this, `hl_save()` still writes the PDF, in a substitute font and with a warning
that says how to fix it. `?hl_install_font` says which files are copied where, and how to remove them.

## From data to a result

Describe a cohort once, with the role of each column; hairline checks the data and returns Table 1 with its
figure. Run from the repository root, both give the figure below.

```python
import pandas as pd
import hairline as hl

cohort = pd.read_csv("gallery/data/cohort.csv")
study = hl.study(cohort, group="arm", time="months", event="died", id="id",
                 variables=["age", "sex", "sofa", "lactate"], labels={"sofa": "SOFA score", "lactate": "Lactate"},
                 units={"age": "years", "sofa": "points", "lactate": "mmol/l", "months": "months"})
overview = study.describe()      # .table (Table 1), .figure, .values, .text, .numbers
hl.save(overview.figure, "cohort", formats=["pdf", "png"])
```

```r
library(hairline)

cohort <- read.csv("gallery/data/cohort.csv")
study <- hl_study(cohort, group = "arm", time = "months", event = "died", id = "id",
                  variables = c("age", "sex", "sofa", "lactate"), labels = c(sofa = "SOFA score", lactate = "Lactate"),
                  units = c(age = "years", sofa = "points", lactate = "mmol/l", months = "months"))
overview <- hl_describe(study)   # $table (Table 1), $figure, $values, $text, $numbers
hl_save(overview$figure, "cohort", formats = c("pdf", "png"), size = "double")
```

![Cohort overview: range, interquartile range and median of age, SOFA score and lactate by arm](docs/images/gallery/study_describe.png)

The same study gives `compare()`, `distribution()`, `effects()`, `survival()` and `over_time()` in Python,
and `hl_compare()`, `hl_distribution()`, `hl_effects()`, `hl_survival()` and `hl_over_time()` in R.

### The cohort at a glance

`profile()` describes one cohort, whatever its groups: a histogram for each number (its median as a line, median
and IQR above it), the share of each level for each category and, for a date column, patients per month. `by`
splits every tile into the same coloured groups, named once in the legend row; the table is Table 1 of the cohort.

```python
study = hl.study(pd.read_csv("gallery/data/surgery.csv"), id="id",
                 variables=["age", "height", "weight", "asa", "duration", "stay"],
                 labels={"asa": "ASA class", "duration": "Operating time", "stay": "Length of stay"},
                 units={"age": "years", "height": "cm", "weight": "kg", "duration": "minutes", "stay": "days"},
                 unit="patients")
cohort = study.profile(dates="surgery_date", by="sex")
cohort.save("figures/cohort")    # cohort.pdf, cohort.png and the table as cohort.csv
```

```r
study <- hl_study(read.csv("gallery/data/surgery.csv"), id = "id",
                  variables = c("age", "height", "weight", "asa", "duration", "stay"),
                  labels = c(asa = "ASA class", duration = "Operating time", stay = "Length of stay"),
                  units = c(age = "years", height = "cm", weight = "kg", duration = "minutes", stay = "days"),
                  unit = "patients")
cohort <- hl_profile(study, dates = "surgery_date", by = "sex")
hl_save(cohort, "figures/cohort")  # cohort.pdf, cohort.png and the table as cohort.csv
```

![The surgical cohort at a glance: age, height, weight, ASA class, operating time, length of stay and operations per month, split by sex](docs/images/gallery/study_profile_sex.png)

In a notebook (Jupyter, VS Code) a cell that ends with a figure shows it, once, at its own size, and one that ends
with a result shows its figure, sentence and table; figures made along the way stay hidden until shown. In R
Markdown and Quarto a chunk does the same: a figure keeps its own size whatever the document's `fig.width` says
(a chunk that sets one itself is followed), and its description becomes the alt text.

## Saving figures

One call writes every format you need, named after the figure and in a folder that is created if it is missing:

```python
hl.save(overview.figure, "figures/cohort", formats=["pdf", "png", "svg", "tiff", "html"])
```

```r
hl_save(overview$figure, "figures/cohort", formats = c("pdf", "png", "svg", "tiff", "html"), size = "double")
```

| Format | For | What you get |
|---|---|---|
| `pdf` | journals, print | vector graphics with the font embedded (in R, see [Install](#install)); text stays selectable |
| `png` | slides, Word, the web | 600 dpi by default (`dpi=`) |
| `tiff` | journals that ask for TIFF | 600 dpi, LZW-compressed |
| `svg` | editing, the web | vector graphics with text kept as text; a computer without the font shows a substitute |
| `html` | reports and web pages | an interactive figure in one self-contained file |

**Sizes.** `size=` picks a preset, and the text size follows it: `"single"` (85 mm, a journal's single
column), `"onehalf"` (120 mm), `"double"` (174 mm, two columns), `"a4"` (160 mm) and `"slide"` (254 × 143 mm,
larger text). `width_mm=` and `height_mm=` set the size exactly. In Python the size belongs to the figure
(`hl.figure(..., size="double")`, `hl.bars(..., size="double")`, or later `figure.resize(height_mm=90)`); in R
it is given when saving (`hl_save(plot, "name", size = "double")`), and a plot may bring its own
(`hl_timeseries()` saves at `"double"`, `hl_bars(size =)`). Charts whose height follows their content, such as
forest plots and Sankey diagrams, size themselves, and a plot with axes is never squeezed: in one narrow column
the figure grows until its panels keep 8 × the base size.

`save()` warns when texts overlap or run off the figure and names them. In a Python script that draws many figures,
`figure.close()` after saving frees each one's memory.

A figure saves itself too, `figure.save("figures/cohort")`, and a study result writes its table beside it
(`result.save(...)` in Python, `hl_save(result, ...)` in R).

**Every file** carries the figure's title and subtitle as its description and no timestamp;
`background="transparent"` leaves out the white surface.

### Interactive HTML

![Pointing into a Kaplan–Meier plot in the HTML export: a rule marks month 19 and a card gives the survival of both arms there](docs/images/interactive.png)

![The same export on a phone: occupancy of three units read at one date, a survival curve and a forest plot](docs/images/phone.png)

- **Point anywhere in a line chart:** a rule snaps to the nearest moment and a card gives every group's value there,
  also across small multiples on the same axis. A survival curve gives each arm's running estimate. On a phone,
  slide a finger along the chart.
- **Hover** a line, point, bar or segment: everything else fades and the card shows its values, written in the
  figure's number format; a bar's card compares the groups of its category. A group's summary marks (a raincloud's box, a ridge, a spread row) read the numbers
  written beside them, and a flow diagram's boxes their counts. Every chart has tooltips; only a table, exported
  as a real `<table>`, has none.
- **Pin:** a click holds the card in view, so its values can be selected and copied; a click beside the marks or
  Escape lets go.
- **Legend:** hovering or focusing an entry brings its series forward. **Keyboard:** Tab moves through the series,
  the arrow keys through a series' values, Enter pins one.
- **On a phone** a wide figure shows a layout of its own: the same chart drawn for a narrow page, with its key numbers
  under the names and text that needs no zooming. A chart that cannot be drawn narrower without losing something,
  such as a process with five stages, keeps its size and scrolls sideways; a map keeps its
  one layout, shown whole at the default size and scrolling when wider.
- **Download data (CSV):** the link under the figure writes the values its tooltips show, a row each, with the
  series and the axis titles as columns (a chart without axes, such as a Sankey or PRISMA diagram, writes each
  tooltip's text). Numbers come unrounded and ready to calculate with, shares as percentages; a German figure's file
  has decimal commas and is separated by semicolons.
  `download=False` on `save()` or a report's `write()` leaves the link out.
- **Patient data:** the file holds the values it draws. A chart with a point per person, such as a scatter or a
  raincloud, therefore holds each person's values, and `download=False` removes the link, not the values. For
  publication, choose an aggregated chart or a static format where that matters.
- **Turn a surface:** drag a 3D surface, or use the arrow keys, to see it from another angle; Home or a double
  click returns to the printed view, and the pointer reads the nearest grid point's values. Beside its heatmap,
  pointing at either marks the same grid point in both.
- **One file:** the figure as SVG with its font, script and styles inside. It works offline, opens in any
  browser, and its `<figure>` element can be placed in another HTML page or report as it is. The figure's title
  and subtitle are its accessible name for screen readers.

## Gallery

Every figure below comes from one short script in each language, on synthetic data; select a figure for its
Python script, and find the R script of the same name in [`gallery/r`](gallery/r). To start from the question
instead, see [which chart for which question](docs/guide/charts.md).

### Groups and distributions

<table>
<tr><td width="50%" valign="top"><a href="gallery/python/bars_admissions.py"><img src="docs/images/gallery/bars_admissions.png" alt="Bar chart"></a><br><sub>Bar chart</sub></td><td width="50%" valign="top"><a href="gallery/python/bars_stacked.py"><img src="docs/images/gallery/bars_stacked.png" alt="Stacked bars"></a><br><sub>Stacked bars</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/bars_percent.py"><img src="docs/images/gallery/bars_percent.png" alt="100 % stacked bars"></a><br><sub>100 % stacked bars</sub></td><td width="50%" valign="top"><a href="gallery/python/bars_facets.py"><img src="docs/images/gallery/bars_facets.png" alt="Facets with their own scale"></a><br><sub>Facets with their own scale</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/spread_doses.py"><img src="docs/images/gallery/spread_doses.png" alt="Spread rows on discrete levels"></a><br><sub>Spread rows on discrete levels</sub></td><td width="50%" valign="top"><a href="gallery/python/table_characteristics.py"><img src="docs/images/gallery/table_characteristics.png" alt="Table for documents"></a><br><sub>Table for documents</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/dotplot_rates.py"><img src="docs/images/gallery/dotplot_rates.png" alt="Dot plot with intervals"></a><br><sub>Dot plot with intervals</sub></td><td width="50%" valign="top"><a href="gallery/python/spread_occupancy.py"><img src="docs/images/gallery/spread_occupancy.png" alt="Spread rows"></a><br><sub>Spread rows</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/raincloud_stay.py"><img src="docs/images/gallery/raincloud_stay.png" alt="Raincloud"></a><br><sub>Raincloud</sub></td><td width="50%" valign="top"><a href="gallery/python/ridgeline_ages.py"><img src="docs/images/gallery/ridgeline_ages.png" alt="Ridgeline"></a><br><sub>Ridgeline</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/scatter_fit.py"><img src="docs/images/gallery/scatter_fit.png" alt="Scatter with fit"></a><br><sub>Scatter with fit</sub></td><td width="50%" valign="top"><a href="gallery/python/scatter_density.py"><img src="docs/images/gallery/scatter_density.png" alt="Scatter in hexagons"></a><br><sub>Scatter in hexagons</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/correlation_patients.py"><img src="docs/images/gallery/correlation_patients.png" alt="Correlation heatmap"></a><br><sub>Correlation heatmap</sub></td></tr>
</table>

### Surveys

<table>
<tr><td width="50%" valign="top"><a href="gallery/python/likert_visits.py"><img src="docs/images/gallery/likert_visits.png" alt="Diverging bars for ratings"></a><br><sub>Diverging bars for ratings</sub></td><td width="50%" valign="top"><a href="gallery/python/spread_importance.py"><img src="docs/images/gallery/spread_importance.png" alt="Spread rows in sections"></a><br><sub>Spread rows in sections</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/bars_sources.py"><img src="docs/images/gallery/bars_sources.png" alt="Multiple choice, share of respondents"></a><br><sub>Multiple choice, share of respondents</sub></td><td width="50%" valign="top"><a href="gallery/python/bars_answers.py"><img src="docs/images/gallery/bars_answers.png" alt="Answers named inside"></a><br><sub>Answers named inside</sub></td></tr>
</table>

### Options every chart shares

<table>
<tr><td width="50%" valign="top"><a href="gallery/python/scatter_sites.py"><img src="docs/images/gallery/scatter_sites.png" alt="Facets on a scatter"></a><br><sub>Facets on a scatter</sub></td><td width="50%" valign="top"><a href="gallery/python/spread_years.py"><img src="docs/images/gallery/spread_years.png" alt="Facets as blocks of rows"></a><br><sub>Facets as blocks of rows</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/ridgeline_sites.py"><img src="docs/images/gallery/ridgeline_sites.png" alt="Facets on a ridgeline"></a><br><sub>Facets on a ridgeline</sub></td></tr>
</table>

### Summaries

<table>
<tr><td width="50%" valign="top"><a href="gallery/python/raincloud_means.py"><img src="docs/images/gallery/raincloud_means.png" alt="Summary marks and numbers"></a><br><sub>Summary marks and numbers</sub></td><td width="50%" valign="top"><a href="gallery/python/dotplot_means.py"><img src="docs/images/gallery/dotplot_means.png" alt="Means with their 95% CI"></a><br><sub>Means with their 95% CI</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/spread_compare.py"><img src="docs/images/gallery/spread_compare.png" alt="Comparisons as numbers"></a><br><sub>Comparisons as numbers</sub></td><td width="50%" valign="top"><a href="gallery/python/spread_columns.py"><img src="docs/images/gallery/spread_columns.png" alt="Other measures as written columns"></a><br><sub>Other measures as written columns</sub></td></tr>
</table>

### Survival and evidence

<table>
<tr><td width="50%" valign="top"><a href="gallery/python/km_trial.py"><img src="docs/images/gallery/km_trial.png" alt="Kaplan–Meier"></a><br><sub>Kaplan–Meier</sub></td><td width="50%" valign="top"><a href="gallery/python/forest_meta.py"><img src="docs/images/gallery/forest_meta.png" alt="Forest plot"></a><br><sub>Forest plot</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/funnel_trials.py"><img src="docs/images/gallery/funnel_trials.png" alt="Funnel plot"></a><br><sub>Funnel plot</sub></td><td width="50%" valign="top"><a href="gallery/python/risk_of_bias_trials.py"><img src="docs/images/gallery/risk_of_bias_trials.png" alt="Risk of bias"></a><br><sub>Risk of bias</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/prisma_review.py"><img src="docs/images/gallery/prisma_review.png" alt="PRISMA flow"></a><br><sub>PRISMA flow</sub></td></tr>
</table>

### Parts, flows and overlaps

<table>
<tr><td width="50%" valign="top"><a href="gallery/python/donut_discharge.py"><img src="docs/images/gallery/donut_discharge.png" alt="Donut"></a><br><sub>Donut</sub></td><td width="50%" valign="top"><a href="gallery/python/donut_nested.py"><img src="docs/images/gallery/donut_nested.png" alt="Nested donut"></a><br><sub>Nested donut</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/partition_discharge.py"><img src="docs/images/gallery/partition_discharge.png" alt="Partition bars"></a><br><sub>Partition bars</sub></td><td width="50%" valign="top"><a href="gallery/python/sankey_budget.py"><img src="docs/images/gallery/sankey_budget.png" alt="Sankey"></a><br><sub>Sankey</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/arcs_pathways.py"><img src="docs/images/gallery/arcs_pathways.png" alt="Arc diagram"></a><br><sub>Arc diagram</sub></td><td width="50%" valign="top"><a href="gallery/python/chord_transfers.py"><img src="docs/images/gallery/chord_transfers.png" alt="Chord diagram"></a><br><sub>Chord diagram</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/venn_comorbidities.py"><img src="docs/images/gallery/venn_comorbidities.png" alt="Venn diagram"></a><br><sub>Venn diagram</sub></td><td width="50%" valign="top"><a href="gallery/python/waffle_discharge.py"><img src="docs/images/gallery/waffle_discharge.png" alt="Waffle chart"></a><br><sub>Waffle chart</sub></td></tr>
</table>

### Maps

<table>
<tr><td width="50%" valign="top"><a href="gallery/python/map_helicopter.py"><img src="docs/images/gallery/map_helicopter.png" alt="Map: reach rings and flight times"></a><br><sub>Map: reach rings and flight times</sub></td><td width="50%" valign="top"><a href="gallery/python/map_sites.py"><img src="docs/images/gallery/map_sites.png" alt="Map: charts on locations"></a><br><sub>Map: charts on locations</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/map_coverage.py"><img src="docs/images/gallery/map_coverage.png" alt="Map: coverage of several bases"></a><br><sub>Map: coverage of several bases</sub></td><td width="50%" valign="top"><a href="gallery/python/map_catchments.py"><img src="docs/images/gallery/map_catchments.png" alt="Map: catchment areas"></a><br><sub>Map: catchment areas</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/map_transfers.py"><img src="docs/images/gallery/map_transfers.png" alt="Map: numbers per place"></a><br><sub>Map: numbers per place</sub></td><td width="50%" valign="top"><a href="gallery/python/map_distances.py"><img src="docs/images/gallery/map_distances.png" alt="Map: distances as areas"></a><br><sub>Map: distances as areas</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/map_years.py"><img src="docs/images/gallery/map_years.png" alt="Map: numbers by year"></a><br><sub>Map: numbers by year</sub></td></tr>
</table>

Bundled Natural Earth boundaries of the German states (public domain) or your own GeoJSON; rings, great-circle routes (or your own road lines) and labels are drawn geodesically and identically in both languages. See the [map guide](docs/guide/map.md).

### Time, panels and studies

<table>
<tr><td width="50%" valign="top"><a href="gallery/python/occupancy_rows.py"><img src="docs/images/gallery/occupancy_rows.png" alt="Time series, two levels of detail"></a><br><sub>Time series, two levels of detail</sub></td><td width="50%" valign="top"><a href="gallery/python/grid_panels.py"><img src="docs/images/gallery/grid_panels.png" alt="Small multiples"></a><br><sub>Small multiples</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/study_describe.py"><img src="docs/images/gallery/study_describe.png" alt="Study: cohort overview"></a><br><sub>Study: cohort overview</sub></td><td width="50%" valign="top"><a href="gallery/python/unit_day.py"><img src="docs/images/gallery/unit_day.png" alt="Lanes and staffing over the day"></a><br><sub>Lanes and staffing over the day</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/swimlanes_day.py"><img src="docs/images/gallery/swimlanes_day.png" alt="Swimlanes for one day"></a><br><sub>Swimlanes for one day</sub></td><td width="50%" valign="top"><a href="gallery/python/brand_example.py"><img src="docs/images/gallery/brand_example.png" alt="Brand file"></a><br><sub>Brand file</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/study_profile.py"><img src="docs/images/gallery/study_profile.png" alt="Study: the cohort at a glance"></a><br><sub>Study: the cohort at a glance</sub></td><td width="50%" valign="top"><a href="gallery/python/study_profile_sex.py"><img src="docs/images/gallery/study_profile_sex.png" alt="Study: the cohort by sex"></a><br><sub>Study: the cohort by sex</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/surface_hours.py"><img src="docs/images/gallery/surface_hours.png" alt="3D surface beside its heatmap"></a><br><sub>3D surface beside its heatmap</sub></td><td width="50%" valign="top"><a href="gallery/python/heatmap_hours.py"><img src="docs/images/gallery/heatmap_hours.png" alt="Heatmap"></a><br><sub>Heatmap</sub></td></tr>
<tr><td width="50%" valign="top"><a href="gallery/python/heatmap_margins.py"><img src="docs/images/gallery/heatmap_margins.png" alt="Heatmap with marginal bars"></a><br><sub>Heatmap with marginal bars</sub></td><td width="50%" valign="top"><a href="gallery/python/process.py"><img src="docs/images/gallery/process.png" alt="Process in swimlanes"></a><br><sub>Process in swimlanes</sub></td></tr>
</table>

## The same figure in Python and R

![Kaplan–Meier and forest plots drawn by the Python and the R package, side by side](docs/images/parity.png)

`tools/parity.py` runs every gallery script in both languages and compares the frame positions, legends and
tooltips of each figure; they agree to within a point.

## Colours

Six categorical palettes, purpose sets for two groups, greyscale print and risk of bias, and ramps for
amounts. `palettes()` lists them, `swatches()` draws them, `use(palette="calm")` changes the default, and a
brand file can pin a colour to every unit or arm. The [colour guide](docs/guide/colours.md) explains which set
to use for which job.

<a href="docs/guide/colours.md"><img src="docs/guide/images/colour-sets.png" width="420" alt="Every colour set"></a>

## Brands

An institution's look lives in one `_brand.yml` file, in the [brand.yml](https://posit-dev.github.io/brand-yml/)
format. hairline takes its colours, fonts, text sizes and number format from
it and keeps its own layout rules, so a branded figure is still a clean hairline figure.

![A bar chart and Kaplan–Meier curves without a brand and with the example brand file](docs/images/brand.png)

```yaml
meta:
  name: Example University Hospital
color:
  palette:
    harbor: "#0b3d6e"
    poppy: "#f2545b"
    glacier: "#8cc8ff"
    fern: "#7fd8a0"
  foreground: harbor
  background: "#ffffff"
  primary: harbor
typography:
  fonts:
    - family: Hairline Sans
      source: system
  base:
    family: Hairline Sans
  headings:
    family: Hairline Sans
    weight: 600
defaults:
  hairline:
    categorical: [harbor, poppy, glacier, fern]
    adapt: readable
    base_size: 9
    sizes:
      title: 14
    locale: de
```

```python
hl.use(brand="brands/example/_brand.yml")              # or let hairline find _brand.yml itself
hl.use(brand=["brands/example/_brand.yml", "brands/example/units.yml"], output="docx")
print(hl.brand_report())                               # each colour as given and used, its layer, the checks
```

```r
hl_use(brand = "brands/example/_brand.yml")
hl_use(brand = c("brands/example/_brand.yml", "brands/example/units.yml"), output = "docx")
cat(hl_brand_report())
```

- **Found on its own.** Without `brand=`, hairline looks for `_brand.yml` in the working directory and its
  parents up to the project root and says once which brand it uses; `brand=False` turns the
  lookup off.
- **Colours.** `categorical` orders the palette's colours for groups. `adapt: readable` keeps each hue and
  nudges its lightness until the colours pass the colour-vision and contrast checks; `adapt: exact` uses them
  as given and warns. `colors:` pins a colour to a unit or arm, `groups:` gives a section's units tints of the
  section's colour.
- **Ramps.** `sequential:` and `diverging:` name the colours whose hues make the brand's own ramps,
  `brand-sequential` and `brand-diverging`; without them the brand's first one and two colours do. While the
  brand is active they are the default for heatmaps and continuous colour scales.
- **Fonts and text.** A font from the system or from a file next to the brand (`source: file`); a Google font
  needs installing first. `base_size` and `sizes` set the type scale, `locale: de` writes decimal commas, and
  `muted`, `faint`, `grid`, `axis` and `band` set the neutral greys.
- **Layers.** Files stack from institution to project to document, each overriding only the keys it sets, as
  [`brands/example/units.yml`](brands/example/units.yml) does over the institution's file; the brand report
  names the layer each colour came from.
- **Per export type.** `outputs:` holds overrides for `screen`, `pdf`, `html` or `docx`, such as a larger
  text size for Word; `use(output="docx")` or the document editor picks the one that applies.
- **In a document.** A document editor that runs code can pass the document's brand layers, export type
  and page width to hairline, so every figure in a Word, PDF or HTML export follows the same design.

## Documentation

- [Python package](python/README.md) and [R package](r/README.md): install, quick start, charts, files.
- [Which chart for which question](docs/guide/charts.md): every chart in both languages, with the columns it reads.
- [Colour guide](docs/guide/colours.md): the colour sets, choosing one, colours that follow names, brands.
- [Options guide](docs/guide/options.md): the options every chart shares (order, highlight, reference, facet, ...)
  and which chart has which.
- [Layout guide](docs/guide/layout.md): the rules that keep every chart free of overlaps, and `check_layout()`.
- [Summaries guide](docs/guide/summaries.md): `summary=` and `stats=`, one vocabulary of measures on every
  distribution chart.
- In R, every function has a help page with examples (`?hl_bars`), and `?hairline_colours` covers colour; in
  Python, `help(hl.bars)` and `help(hairline.palettes)`.

## How to cite

If hairline helped you make the figures in your work, please cite it:
[doi:10.5281/zenodo.23456211](https://doi.org/10.5281/zenodo.23456211) resolves to the latest version, and each
version has its own DOI on Zenodo (0.1.0: [doi:10.5281/zenodo.23456212](https://doi.org/10.5281/zenodo.23456212)). GitHub's "Cite this repository" button
reads [`CITATION.cff`](CITATION.cff); each package prints its reference:

```python
import hairline as hl

print(hl.citation())             # Schrader N (2026). hairline: ... Python package version 0.6.1.
print(hl.citation("bibtex"))
```

```r
citation("hairline")
```

```bibtex
@Manual{schrader2026hairline,
  title = {hairline: Clean, Predictable Figures for Medical and Data Science},
  author = {Nikolas Schrader},
  year = {2026},
  note = {Python package version 0.6.1},
  doi = {10.5281/zenodo.23456211},
}
```

Cite the package you used: in R, the note reads "R package version 0.6.1".

## Author

Nikolas Schrader (<hi@nikolasschrader.com>), ORCID
[0009-0001-4616-3804](https://orcid.org/0009-0001-4616-3804).

## Working on it

| Folder | Holds |
|---|---|
| `tokens/` | the shared design tokens, font, interactive assets and test fixtures |
| `python/`, `r/` | the two packages; `tools/sync_tokens.py` copies the tokens into each |
| `gallery/` | one script per figure in each language, on synthetic data from `gallery/data/make_data.py` |
| `brands/example/` | an example brand file |
| `docs/` | the guides and the README images |
| `tools/` | token sync, fixture builders, the font build, the parity check and the image builders |

```bash
python3 tools/sync_tokens.py
```

```bash
cd python && uv run --with lifelines pytest
```

```bash
cd r && Rscript -e 'devtools::test()'
```

```bash
cd python && uv run python ../tools/parity.py
```

`tools/parity.py` runs the gallery in both languages and compares every figure; install the R package first
(`R CMD INSTALL r`). `tools/readme_images.py` and `tools/guide_images.py` rebuild the images of this page and
the colour guide.

## Licence

MIT (see [LICENSE](LICENSE)). The bundled Hairline Sans font is a modified
[Public Sans](https://github.com/uswds/public-sans) under the SIL Open Font License 1.1
([tokens/fonts/OFL.txt](tokens/fonts/OFL.txt)).
