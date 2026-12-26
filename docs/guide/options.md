# Options every chart shares

Some questions come up in every chart: which groups to show and in what order, what to compare against, what to
point at, how to split the data into panels. hairline answers each of them with one option, under one name, that
works the same way in every chart that has the concept, in Python and in R. Each option is built once in each
package (`charts/options.py`, `chart_options.R`), so a chart that offers it cannot drift from the others.

| Option | `bars` | `spread` | `dotplot` | `raincloud` | `ridgeline` | `scatter` | `timeseries` | `kaplan_meier` | `likert` | `lanes` | `levels` | `arcs` | `surface` | `heatmap` |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| `order` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |  |  |
| `sort` | ● | ● | ● | ● | ● |  |  |  | ● |  |  |  |  |  |
| `colors` | ● | ● |  | ● | ● | ● | ● | ● |  | ● | ● |  | ● | ● |
| `highlight` | ● | ● | ● | ● | ● | ● | ● | ● |  |  |  |  |  |  |
| `key_title` | ● | ● |  | ● | ● | ● | ● | ● | ● | ● | ● | ● |  |  |
| `x_title` | ● | ● | ● | ● | ● | ● | ● | ● | ● |  |  |  | ● | ● |
| `y_title` | ● |  |  | ● |  | ● | ● |  |  |  |  |  | ● | ● |
| `reference` | ● | ● | ● | ● | ● | ● | ● | ● |  |  |  |  |  |  |
| `reference_legend` | ● | ● | ● | ● | ● | ● | ● | ● |  |  |  |  |  |  |
| `percent` | ● | ● | ● | ● | ● | ● | ● |  |  |  |  |  | ● | ● |
| `show_n` | ● | ● | ● | ● | ● |  |  |  | ● |  |  |  |  |  |
| `min_n` | ● | ● | ● | ● | ● | ● |  |  | ● |  |  |  |  |  |
| `clip` |  | ● |  | ● | ● | ● | ● |  |  |  |  |  |  |  |
| `facet` | ● | ● | ● | ● | ● | ● |  |  | ● |  |  |  |  |  |
| `panel_columns` | ● |  |  | ● | ● | ● |  |  |  |  |  |  |  |  |

An empty cell is a chart without the concept: a Likert row has no single value to draw a reference at, a dot plot
has one series and so no legend, and the dot plot takes its n from a column (`n=`) instead of counting rows.
A surface's and a heatmap's `z_title` names the colour key (and the surface's height), so they need no
`key_title`.

## What each option does

| Option | Meaning |
|---|---|
| `order` | The groups in this order; groups left out are not drawn. |
| `sort` | Groups by a statistic, highest first: `"median"`, `"mean"` or `"n"` on distributions, `"value"` on bars, `"balance"` (agreement less disagreement) on Likert. Ties keep the given order. |
| `colors` | Colours for this chart only, `{"Unit B": "#e79d01"}`, or a ramp name, `"oranges"`, for ordered groups (light to dark in the chart's order). |
| `highlight` | Groups kept in their colour; every other group is drawn in the context grey, its legend swatch too. A group keeps the colour it has without the highlight. |
| `key_title` | A title at the start of the legend row, naming what the groups are. |
| `x_title`, `y_title` | Axis titles: under the plot on the right, above the plot on the left. |
| `reference` | Dashed lines on the value axis: a value, several, or labelled ones, `{"Target": 0.9}` (`c(Target = 0.9)` in R). Labels sit at the line's end, or above the rows on charts drawn as rows. |
| `reference_legend` | The labelled reference's name in the legend row, as a dashed entry, instead of at its line: `reference={"Target": 0.9}, reference_legend=True`. One labelled reference at most, since two dashed entries look alike. |
| `percent` | Shares (0 to 1) drawn and labelled as percent; references are shares too (0.10 is 10%). A warning says when the data look like percentages already. |
| `digits` | Decimals of the key numbers, tooltips included, on dot plot, spread, raincloud, ridgeline and time series. Without it the values decide: whole numbers stay whole, values close together keep a decimal (12.7), widely spread ones from 10 up have none (62); the mean of whole numbers takes one more. A dot plot of estimates you give, without `summary`, writes two. A study sets them once per variable: `study(..., digits={"haemoglobin": 1})`. |
| `show_n` | Each group's n: after its name, under it on raincloud, among the key numbers on Likert, in the panel header with `facet`. Where it is on by default (raincloud, Likert, the dot plot's `n=` column), `show_n=False` leaves it out. Spread and ridgeline leave it out by default and say so in a warning until hairline 0.7, from which they write it too; bars, whose labels are the counts, keep it off. |
| `min_n` | Groups with fewer values (rows) are left out; the caption names them. |
| `clip` | Implausible values hidden: `0.99` hides those above the 99th percentile, `(low, high)` those outside; the caption says how many, and the statistics use every value unless `clip_stats`. |
| `facet` | One panel per value of a column. Charts with axes (bars, scatter, raincloud, ridgeline) draw panels side by side on shared axes, each with its own key numbers; charts drawn as rows (spread, dot plot, Likert) draw a block of rows per value under its name, on one axis. A group keeps its colour in every panel. |
| `panel_columns` | Panels per row with `facet` (two by default). It was `columns`, which other charts use for data columns (a spread's extra numbers, a correlation's variables, a Venn diagram's sets); `columns` still works until hairline 0.7, with a warning. |

## Examples

```python
hl.scatter(patients, "SOFA score", "Lactate (mmol/l)", by="group", facet="site",
           order=["Low risk", "Medium risk", "High risk"], colors="oranges", key_title="Risk",
           reference={"Upper normal": 2})
hl.spread(occupancy, "ward", "occupied", facet="year", highlight=["Unit B"], reference={"Planned": 10},
          x_title="Occupied beds at 00:00", show_n=True)
hl.dotplot(rates, "unit", "mortality", "low", "high", percent=True, reference={"Benchmark": 0.10},
           highlight="Burns", min_n=30, n="patients")
```

```r
hl_scatter(patients, "SOFA score", "Lactate (mmol/l)", by = "group", facet = "site",
           order = c("Low risk", "Medium risk", "High risk"), colors = "oranges", key_title = "Risk",
           reference = c(`Upper normal` = 2))
hl_spread(occupancy, "ward", "occupied", facet = "year", highlight = "Unit B", reference = c(Planned = 10),
          x_title = "Occupied beds at 00:00", show_n = TRUE)
hl_dotplot(rates, "unit", "mortality", "low", "high", percent = TRUE, reference = c(Benchmark = 0.10),
           highlight = "Burns", min_n = 30, n = "patients")
```

## Axis limits, log axes and your own ticks

Charts drawn on axes choose their range and ticks from the data. To set them yourself, use the plotting library's
own calls on the finished figure; hairline keeps what you set and lays out the rest:

```python
figure = hl.scatter(patients, "sofa", "lactate")
figure.ax.set_ylim(0, 10)                          # the range; .set_yscale("log") for a log axis
figure.ax.set_xticks([0, 12, 24], ["none", "half", "all"])
figure.save("lactate")
```

```r
plot <- hl_scatter(patients, "sofa", "lactate") + scale_y_hairline(limits = c(0, 10))
plot <- plot + scale_x_hairline(breaks = c(0, 12, 24), labels = c("none", "half", "all"))
hl_save(plot, "lactate")
```

`figure.legend([])` in Python and `+ hl_legend(list())` or `+ theme(legend.position = "none")` in R leave the legend
out.

In R, `?chart_option_params` documents the shared options once; every chart's help page inherits them.

## Names that changed

Until hairline 0.7 the old names keep working and warn once (in R, once per session) with the new one:

| Old | New | Charts |
|---|---|---|
| `columns` (panels per row) | `panel_columns` | bars, scatter, raincloud, ridgeline |
| `axis_title` | `x_title`, as on every other chart | spread, Likert |
| `show_n` off without a word | `show_n` on by default from 0.7 | spread, ridgeline |

`colors` stays as it is: every chart takes a mapping of names to colours, and a ramp's name where the groups are
ordered or the chart draws a scale (heatmap, surface).

