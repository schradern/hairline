# Which chart for which question

One row per question, with the chart in each language and the columns it reads. Every chart takes one tidy data
frame, one row per observation, unless the table says otherwise. `help(hl.bars)` in Python and `?hl_bars` in R show
an example to copy.

| You want to show | Python | R | Columns |
| --- | --- | --- | --- |
| How often, or how much, per category | `bars` | `hl_bars` | category, value (optional), group (optional) |
| Parts of one whole | `donut`, `waffle` | `hl_donut`, `hl_waffle` | label, value (optional) |
| Parts within parts | `partition`, `donut(levels=)` | `hl_partition`, `hl_donut(levels =)` | two or three labels, value (optional) |
| Answers on a rating scale | `likert` | `hl_likert` | question, answer |
| How values spread in a few groups | `raincloud` | `hl_raincloud` | group, value |
| How values spread in many groups | `spread` | `hl_spread` | group, value |
| How a distribution moves over ordered groups | `ridgeline` | `hl_ridgeline` | group, value |
| Estimates with intervals per unit | `dotplot` | `hl_dotplot` | label, estimate, low and high (optional) |
| How two measures go together | `scatter` | `hl_scatter` | x, y, group (optional) |
| How many measures go together | `correlation` | `hl_correlation` | the numeric columns |
| Development over time | `timeseries` | `hl_timeseries` | date, value, group (optional) |
| Time to an event | `kaplan_meier` | `hl_kaplan_meier` | time, event (1 or 0), group (optional) |
| Effects of several studies, pooled | `forest` | `hl_forest` | study, estimate, low, high |
| Small-study effects | `funnel` | `hl_funnel` | estimate, standard error |
| Risk of bias per domain | `risk_of_bias` | `hl_risk_of_bias` | study, one column per domain |
| Selection of studies or patients | `prisma` | `hl_prisma` | counts, as a mapping or named list |
| Flows through stages | `sankey` | `hl_sankey` | one column per stage, value (optional) |
| Moves between units | `chord`, `arcs` | `hl_chord`, `hl_arcs` | origin, destination, value (optional) |
| Steps of a process | `process` | `hl_process` | lane and step; source and target of each arrow |
| Overlap of up to three groups | `venn` | `hl_venn` | members per set, or one column per set |
| Who was where, by the hour | `swimlanes`, `lanes` | `hl_swimlanes`, `hl_lanes` | place, start, end |
| How many at once over the day | `levels` | `hl_levels` | start, end, group (optional) |
| A value over two measures | `heatmap`, `surface` | `hl_heatmap`, `hl_surface` | x, y, z |
| Places, distances and regions | `map` | `hl_map` | places with `lon` and `lat`, or regions |
| Numbers to look up | `table` | `hl_table` | the table itself |

Not sure yet? `hl.study(data, group="arm")` (`hl_study()` in R) describes the whole data set and picks a chart for
each column; see [From data to a result](../../README.md#from-data-to-a-result).
