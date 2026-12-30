# Changelog

## Unreleased

New on maps:

* `routes=` also takes your own lines, such as roads from a routing engine (GeoJSON, GeoDataFrame), with their
  length in `km` and travel time in `minutes`; they are drawn smoothed.
* `fill_rings=True` colours the distances of `rings`, darker the nearer.
* `kind="stacked"` shows values split by `group`, such as years, as one column per place, its height the total.
* `cities=` adds towns for orientation, small and in grey, where there is room.
* `credit=` names the source of what you supply (`"osm"` for OpenStreetMap, or any text) in the caption. An attribution
  stated in the GeoJSON is credited by itself, and a source nobody names gives a warning.
* `show_distances=` says whether labels state the distances of routes.
* `colors=` also takes one colour, or a ramp's name for distances and driving times.

Changes to existing maps:

* Circles are about half as wide, dots and lines finer, and a label has its number on the name's line ("Fulda  61").
  A place with 0 is a grey dot, explained in the caption.
* Beside numbers, routes are paler and their distances move to the tooltips. A place with both has one label; it used
  to have two.
* Driving-time areas are paler, so that names on them stay readable, and boundaries run over them.
* With a brand, driving times take its sequential ramp instead of hairline's blues, and the land a light tint of its
  first colour (or the brand file's `band`).
* `value` without `points` is an error; it used to be ignored.
* A map reaches further north where bars would stand out of its top edge.
* Groups follow the order of a categorical, the same at every place, and rows of one place and group add up.
* Negative values in a donut are an error; they used to be drawn wrongly.

## 0.6.1

Corrections, on results first: several figures showed a number, an interval or a label that the data did not
support, and now either show the right one or stop with a message. Each change that can alter a figure you already
have is listed under "Changes to existing figures".

### Changes to existing figures

* Values that lie close together keep one decimal: haemoglobin medians of 12.7 and 13.3 used to read 13 both, beside
  p = 0.006. This holds on every chart and table for values with decimals from 10 up whose interquartile range is below
  10 (haemoglobin, BMI, sodium); wider ones (age, operating time), whole numbers, percentages and a map's route
  distances read as before, except that whole percentages below 10 drop an empty decimal (7%, not 7.0%).
  `digits=0` gives whole numbers back on dot plot, spread, raincloud, ridgeline, time series and table, tooltips and
  alt text included, and `digits={"haemoglobin": 0}` in a study.
* A difference takes more decimals where rounding would hide it: "0.6 [0.1; 1.2]" instead of "1 [0; 1]". `digits`,
  where you set it, is kept.
* The numbers of one figure agree in their decimals: tooltips with the labels on bars, sankey and chord diagrams,
  totals above facets, heatmap margins, a map's alt text, the panels of a time series, and bar facets with
  `scales="shared"`. The tooltip of a percent bar may be finer than its label (96.3% beside 96%), but reads 0% or
  100% only for none or all. A study's tables and figures agree when `order` leaves a group out.
* On a dot plot with `facet=` each row carries its own n, where every block used to repeat one block's, and
  `min_n=` leaves out each row that is too small and names it with its block ("East · B").
* The caption of `clip=` states a limit that is true: as you gave it ("above 7.5", not "above 8"), or, from a
  quantile, with the decimals it needs; in percent on percent charts; and it counts only the groups drawn.
* A time series writes its threshold as given ("≥ 12.5", not "≥ 13"), and a map its rings and reach.
* A small flow no longer reads 0 at its node or in an arc diagram, a total that cancels out reads 0 rather than
  rounding noise, and an arc diagram's key rounds half of its largest link up.
* The alt text of bars names a counted combination without rows as 0, as the chart draws it, and tells apart values
  below 0.000000001.
* Two groups that each hold a single repeated value no longer get a p value from rounding noise in a comparison of
  means.
* Forest plots: `pooled="random"` estimates tau² by restricted maximum likelihood (REML), as metafor's `rma()` does,
  instead of a formula that differed from it; estimate, interval, weights and tau² change slightly. I² for random
  effects comes from that tau² and agrees with it. A fixed effect is unchanged.
* `study.effects()` recognises ratios under their longer names ("aOR", "adjusted hazard ratio") and draws them on a log
  axis around 1 instead of as differences around 0. A table whose intervals all lie above 0 without such a name warns;
  `ratio=True` or `ratio=False` settles it.
* Percent bars, dot plots and tables read given values as shares from 0 to 1. Bars stop at a value above 1 (90 for
  90%); the other charts, where more than 100% can be real, warn when most values are far above 1. Percent
  references on a dot plot are shares too (`reference=0.1`); a number above 1 still works until 0.7, with a warning.
* Stacked percent bars stop at a missing part, whose place the others used to fill, and warn when given shares do not
  add up to 1.
* Missing values are named in the caption instead of disappearing into a total: a category, part, flow or place that
  adds up only some of its rows, and a group without any value on the distribution charts.
* A single proportion of 0/1 data gets a Wilson interval, which stays within 0 and 100%.
* A rolling mean on numbers runs over the last x values rather than the last rows, and is called "Rolling mean
  (7 values)". Dates, hours and years get ticks of their own kind (2021, not 2,021), and text on the x axis of a
  time series stops with the way to turn it into dates.
* Small parts read "<1%", and parts just short of the whole ">99%", where they used to read 0% and 100%.
* `kaplan_meier()` names the level of its bands when a fit holds another than 95%, and always in the alt text.
* `dotplot()` with `compare=` and `facet=` draws; it used to stop with an error, as did a time series whose every
  value is the same as its threshold.
* p values above a raincloud's brackets name their test and that they are not adjusted.
* `heatmap()` and `surface()` write axis numbers with the decimals their step needs, and a small grid by its own values;
  the two numbers at a surface's corner no longer overlap.
* Donuts with many small segments take a key when their leader lines would tangle; `labels="outside"` keeps the
  lines, which no longer cross. Forest plots over many powers of ten label every second or third; long arm names
  stand above their numbers at risk instead of taking the curve's room.
* Labels in bars at `size="single"` have the size of all other labels.

### Clearer calls and messages

* Misspelled group names in `order=`, `colors=` and `highlight=` stop or warn and name the groups there are, on every
  chart. A single colour (`colors="#0a6ddd"`) colours a chart without groups.
* Data in the wrong shape says how to reshape it: a list of columns, a Series, a table with names in its index, numbers
  stored as text with decimal commas.
* `save()` warns when texts overlap or run off the figure, and when limits cut off values.
* `digits=` sets the decimals of `raincloud()`, `ridgeline()`, `timeseries()` and a study's tables.
* Ticks, tick labels, limits and scales you set on the axes yourself are kept, and `figure.close()` frees a figure
  in a script that draws many. `panel_letters=True` letters panels without a header too.
* `prisma()` checks reports and included studies separately, as PRISMA 2020 counts them.
* Map labels try finer places before they give up, and a label without a free place is named in a warning.
* The CSV download holds the plotted values unrounded, with the locale's decimal mark, and "(%)" in the heading of
  shares.
* Reports no longer repeat each figure's title below it, show all figures at one text size, and give Markdown images
  the figure's description as alt text. TIFF files without transparency are written as RGB.

### Documentation

* [Which chart for which question](../docs/guide/charts.md) lists every chart with the columns it reads.
* `help(hl.bars)` and every other chart's help end with an example to copy; `dir(hl)` lists the public names only.
* The README and colour guide examples run as printed.
* The survival, forest and raincloud examples of the gallery show results computed from their data; they used to carry
  numbers typed by hand that did not match it.

## 0.6.0

Regional maps, an HTML export that reads a whole chart at once and has a layout of its own for phones, a CSV
download under each figure, pooled forest plots, and faster work on large data; with fixes from an audit of both
packages. Three argument names line up across the charts; the old ones keep working until 0.7, with a warning.
Existing calls keep their output, except where noted below (saving to a name that ends in a format, and small-sample
p values).

### Maps

`hl.map()` draws regional maps for medical questions, identical to R's `hl_map()`
([guide](../docs/guide/map.md)):

* Boundaries: the bundled Natural Earth German states (public domain, about 70 KB; the caption credits
  "Boundaries: Natural Earth."), your own GeoJSON file or dict, or a GeoDataFrame (any object with
  `__geo_interface__`; other file types are read with geopandas when it is installed). Drawing never needs the
  network.
* Reach rings around a base (`center=`, `rings=[25, 50, 100]`), drawn geodesically and labelled on a halo; with
  `speed=` (km/h) each ring and route adds its straight-line flight time ("50 km · 14 min").
* Flight routes (`routes=`): great-circle lines from the base to each destination, labelled with distance and time.
* Several bases (`bases=`): with `reach=` (km) and no `by=`, the land any base reaches in one colour (coverage, gaps
  in grey); with `by=` a colour per group or per base (`by="name"`), each place going to its nearest base
  (catchment areas, competition), cut to the reach or to the regions holding a base. Opaque tints, so areas never
  mix and match their legend.
* Grouped regions (`region_group=`): boundary features coloured by a property, e.g. each district's hospital from a
  road-based routing analysis done outside hairline; the guide shows how with OSRM.
* Driving times: isochrone polygons you supply (`isochrones=`, one feature per time with a `minutes` property),
  nested and shaded light to dark. hairline itself never calls a routing service.
* Charts on locations (`points=`): proportional circles (`value=`), small bars or small donuts per group
  (`group=`, `kind="bars"` or `"donut"`), each labelled with its name, count and change (`previous=`, "+12%").
  Labels never overlap: each tries eight places around its mark, then leader lines further out, and keeps clear of
  rings and routes where it can; a label no place keeps off them takes the place crossing the fewest, on a
  halo, so the line breaks behind it.
* Azimuthal equidistant projection around the base (or the map's middle): distances from the base are true. A
  scale bar appears when no ring gives the distances.
* Tooltips for rings, routes, isochrones and every mark in the HTML export; alt text names the largest location
  and the rings.

### A layout for phones in the HTML export

* On a screen narrower than 520 px a wide figure shows a second layout, drawn by hairline at 90 mm (108 mm where
  90 would drop a key number or let labels meet): the text stays readable where the whole figure used to shrink.
  Tooltips, highlighting and pinning work in both, and `save()` leaves the figure itself as it was.
* A chart that cannot be drawn narrower (many names side by side, a process with several stages) keeps readable
  text and scrolls sideways, with a faded edge where there is more. Maps keep their one layout: whole at
  the default size, scrolling when wider.
* The file holds both layouts, so it grows by the second drawing; a figure whose SVG is over 2 MB carries the full
  one only. Print always uses the full layout.

### Reading values in the HTML export

* Pointing anywhere in a line chart reads it: a rule snaps to the nearest moment, each line gets a point, and a card
  gives every group's value there. Before, a thin line had to be hit and showed its own value only. Survival curves
  and other steps give their running value; a line that has ended says nothing. Small multiples on the same axis
  answer together. On a touch screen a finger slides along the chart while the page still scrolls.
* The tooltip is a card: names and values in columns, with the group's colour. A bar's card compares the groups of
  its category, a point's names its axes, a summary mark's lists its numbers. Beside the rule it no longer covers
  the values it reads.
* The card's text and the download link keep a readable size on a phone, where they shrank or grew with the figure.
  A page's figure is at most 1120 px wide, and a report fits a phone's screen.
* The card and the highlight fade in and out, unless the reader's system asks for reduced motion.

### Faster on large data

The same figures, files and texts, in a fraction of the time on large data (measured on an Apple M4 Pro):

* `study()` and its results check a column once per distinct value instead of once per row: `describe()` of a
  million rows takes 1.6 s, was 3.9 s.
* Charts find their groups with pandas: bars counted from a million raw rows take 0.6 s, were 1.05 s.
* A drawn chart's long runs of cells are one collection: a 150 × 150 heatmap draws and saves in 2.1 s, was 6.4 s,
  pixel for pixel the same.
* The HTML export transforms each series' positions at once and writes each distinct value once: 100,000 points
  in 1.5 s, were 2.4 s.

### Deprecations

Each old form still works until hairline 0.7 and gives a `FutureWarning` that names the new one.

* `columns=` for the panels per row is now `panel_columns=` on `bars`, `scatter`, `raincloud` and `ridgeline`:
  other charts take `columns=` for data columns (a spread's extra numbers, a correlation's variables, a Venn
  diagram's sets). Giving both is an error.
* `axis_title=` is now `x_title=` on `spread` and `likert`, as on every other chart.
* `spread` and `ridgeline` will write each group's n by default from 0.7, as raincloud, Likert and the dot plot do.
  Until then a call without `show_n=` leaves it out and says so; `show_n=False` keeps today's figure. A spread
  whose `stats` hold `"n"` looks the same either way and does not warn. Bars keep it off: their labels are the
  counts.
* `colors=` stays: every chart takes a mapping of names to colours, and a ramp's name where the groups are ordered
  or the chart draws a scale.

### Fixes

* `ridgeline()` and `raincloud()` hand out colours in the groups' own order (as given, or as the data has
  them), not in the order a sort draws them: a diagnosis keeps its colour however its ridges are sorted, in every
  figure of the same data.
* `correlation()` keeps cells that hold their values: in a short panel (a single column) the cells shrank to the
  panel's height, and the values ran into each other. The figure now grows to the cells instead.
* `forest()` writes the weights in whole percent when every one is whole at one decimal: 31 %, not 31.0 %.
* `process()`: a labelled flow between two lanes of a stage keeps its label off the lane rule; the upper lane
  makes room for it.
* Sankey: a middle column's label takes the place around its node that covers the least of the links (above or
  below it, centred or ending at either edge), and keeps its surface halo only where a link runs behind the text.
  The halo cut white notches into the links beside the label.
* Donut and chord: a label pushed past its segment's height (labels spread apart near the top or bottom) keeps its
  leader off the ring: the leader runs out at the segment's height and turns beyond the ring. It crossed the
  neighbouring segment.
* `profile()`: a histogram's count axis ends at the round tick above its tallest bar; it stopped 5 % above it, so a
  bar of 73 rose past ticks of 0 to 60.
* `spread(discrete=True)` counts its axis in whole steps: a rating from 1 to 10 no longer reads 0.0, 2.5, 5.0.
* An HTML report takes its language from its first figure, for its `lang` and its default title ("Bericht"); it
  took the session's, so a German report written in an English session was marked English.
* `save()` without `formats=` writes the format the name ends in: `save(figure, "fig.png")` writes
  `fig.png` alone, no longer a PDF beside it. A name without a format still writes PDF and PNG; `formats=`
  given always wins.
* `dotplot` leaves out rows without an estimate or limit and names them in the caption ("Not shown (no
  value): B, C."), where one such row stopped the chart; `order=` and `highlight=` may still name them.
* The Wilcoxon rank-sum test is exact for two groups of fewer than 50 values each, with or without ties, and so
  is the Hodges–Lehmann interval, as `wilcox.test()` computes them in R 4.6; a larger group keeps
  the normal approximation with tie and continuity correction. **p values of small samples change**: 3 against 4
  fully separated values read p = 0.057 (was 0.052), 2 against 2 p = 0.33 (was 0.25). This reaches `study.compare()`,
  `compare=` on spread, dot plot, raincloud and ridgeline, and raincloud's `comparisons=`.
* `bars(facet=)`: a panel may lack a category the others have. Years and other numbered categories are
  ordered over all panels, so a group without 2023 was refused for an `order` nobody gave ("order names '2023',
  which is not a group"); a given `order` may now name a category one panel lacks, and one that leaves a panel
  empty says so.
* `bars` takes nullable columns (`Float64`, `Int64`): `pd.NA` is a missing value like NaN, no longer a `TypeError`.
* Empty data is named instead of crashed on: `likert` without a rating, `lanes`, `levels` and `swimlanes`
  without a row read "no values to draw"; `swimlanes` names a row without a name.
* Errors name the chart that was called: a dot plot's rows no longer report as "forest", a waffle's or
  partition's as "donut"; "a arcs diagram" reads "arcs draws flows between different groups".
* A misspelt colour in `colors=` is named with its group, and `timeseries(partial=)` names a key that is not
  an x value, instead of an error from the drawing library.
* HTML export: a label holding `<!--<script` no longer swallows the page's script (no tooltip worked, without an
  error); the targets are written with `<` escaped.
* HTML export: points under a "Linear fit" header are named by the figure's title in their tooltip, not
  "Linear fit: 2.6, 1.9".
* p-values of the t tests keep their far tail (Welch, Pearson, Egger): 2 × (1 − cdf) returned exactly 0 below
  1e-16.
* `funnel(pooled=)` refuses a value that is not finite on the difference scale too.
* `study()` refuses data that is not a DataFrame or has two columns of one name, and counts rows by position, so
  `profile(dates=)` works under a repeated index.
* `profile(by=)`: "1 with no arm is in Overall only", no longer "without a arm".
* `save(background=)`: a colour reaches the plot areas too, which stayed rectangles of the old surface inside the
  tinted margins. In the HTML export the page, the veil over the other series and the tooltip take that background.
* Whole numbers from 1e15 (ids stored as numbers) stay apart as group labels and ids; they shared 15 digits.
* Egger's test is undefined on a fit that is perfect but for float noise.

### Pooling in forest plots

* `forest(pooled="fixed")` and `pooled="random"` pool the studies by inverse variance from their 95 %
  intervals (log scale for ratios), the random-effects tau² by REML as `metafor::rma()` estimates it, and agree
  with it to 1e-8. The squares take the model's weights unless `weight=` is given, and the caption starts with
  the heterogeneity in the locale ("Heterogeneity: I² = 31%, τ² = 0.025, p = 0.22": Higgins' I² and the p of
  Cochran's Q) unless `heterogeneity=` is. A pooled row computed elsewhere is still given as before.

### Easier calls

* `study.compare()` warns when more than a fifth of a table's expected counts are below 5 (Cochran's rule), where the
  chi-squared test it reports is unreliable; a 2 × 2 table already took Fisher's exact test.
* An unknown `size=` names `.resize(width_mm, height_mm)`, the way to a figure of one's own measures.
* `venn(table)` takes every column as a set and `risk_of_bias(table, "study")` every other column as a domain;
  `columns=` and `domains=` still pick them.

### Tooltips for keyboard, touch and screen readers

* The arrow keys step through a focused series value by value, Home and End jump to its ends, Escape puts the tip
  away; before, the keyboard reached the first value only. A focused series shows a focus ring.
* The tip is announced to screen readers as it changes, stays inside the figure at its edges and stays up after a
  finger lifts, until the next touch elsewhere.
* **Download data (CSV)** under every HTML figure with tooltips: the values its tooltips show, a row per tooltip
  with its series and the axis titles as column names (bars: the category and the value), in the figure's number
  format and locale (semicolons where the comma is the decimal mark). A chart without axes writes each tooltip's
  text. The file is named after the title; a cell a spreadsheet would run as a formula is quoted. The link is left
  out in print.
  `save(..., download=False)` and `report.write(path, download=False)` leave it out, for a page that should show
  the figure alone.
* A click on a series or a legend entry holds it in view, with the value clicked: the tip can then be read,
  selected and copied. The next click on it, a click beside the marks or Escape lets go; Enter and the space bar
  do the same from the keyboard.
* The legend's entries take the keyboard's focus and highlight their series; the drawing's own texts (every tick
  label) are left out of the accessibility tree, which reads the figure's description and the series' values; a
  table's column headings are marked as such.
* Moving along one series moves its tip without drawing the series again (a scatter of thousands of points drew
  them on every pointer move).

## 0.5.0

Everything hairline writes itself follows the session's locale: a German session reads German titles,
labels, study tables and test names. The English texts are unchanged; existing calls keep working.

### Every text in the session's locale

A German session (`hl.use(locale="de")`) now reads German in everything hairline writes itself, not only in the
numbers, month names and alt text:

* Default titles join names in the locale ("Liegedauer nach Station und Arm", "Wert im Zeitverlauf",
  "Überleben nach Arm"); the count of rows without `value=` is "Anzahl"; a folded slice is "Übrige".
* Chart labels: Kaplan–Meier ("Zeit", "Median", "Log-Rank", "nicht erreicht", "Anzahl unter Risiko"), forest
  ("Studie", "Gewicht", "Gepoolt"), funnel ("Standardfehler", "Schätzer"), scatter ("Lineare Anpassung",
  "Steigung"), time series ("Rohwerte", "Gleitender Mittelwert (7)", "Mittelwert des Zeitraums"), risk of bias
  ("Geringes Risiko", "Einige Bedenken", "Hohes Risiko", "Gesamt") and every PRISMA box and phase.
* Study results: `describe`, `distribution`, `compare`, `survival`, `effects`, `over_time` and `profile` write their
  titles, table headings, sentences and test names in the locale ("Merkmal", "Gruppe", "Ereignisse",
  "Wilcoxon-Rangsummentest", "1 ohne Wert wurde ausgelassen"); `True`/`False` read "Ja"/"Nein"; the default unit
  is "Personen"; labels keep their capitals inside a German sentence. `print(study)` and every error and warning
  stay English.
* Export: the HTML page and report name their language (`<html lang="de">`); tooltips and alt text write dates as
  "31.01.2025" and join two values with a semicolon where the comma is the decimal mark; an undefined test reads
  "p nicht definiert".
* `kaplan_meier(x_title=, endpoint=)`, `forest(study_heading=, weight_heading=)` and `timeseries(raw_label=)` default
  to `None` (the locale's word); `risk_of_bias(overall=True)` names the overall row in the locale.

The English texts are unchanged.

### Fixes

* `profile`: one row without a group reads "1 without a sex is in Overall only", no longer "are".

## 0.4.0

New charts beyond 0.3.0: waffle, scatter in hexagons, heatmap with marginal bars, process in swimlanes and
3D surfaces. Figures describe their data in alt text, link across a report and carry tooltips on every chart
in the HTML export. Existing calls keep working.

### Process in swimlanes

* `process` draws a procedure in swimlanes: one lane per role, steps left to right in stages (`stage=`, or one
  stage after the latest step handing on), flows from step to step with rounded corners, labelled where they leave
  (`label=`). `status=` outlines a step or flow in the accent when it is new ("highlight") and dashes it when
  it is absent or open ("tentative"); `note=` numbers a step on its corner and lists the note below the lanes;
  `section=` stacks versions of the process (before, after) on the same lanes and stages. A flow never crosses
  another step: one that would is an error naming both steps. In the HTML export each step names its lane and
  note. New gallery figure `process`.

### Heatmap with marginal bars

* `heatmap(margins="mean")` puts each column's mean of `z` in a grey bar above the grid and each row's in a bar to
  its right, the largest of each written at its end; `margins="sum"` draws their sums, for counts. The bars add to
  the figure's height rather than shrink the cells. In the HTML export a row's bar lights up with its cells and
  each bar names its value ("Week 3: Mean 72%"). New gallery figure `heatmap_margins`.

### Scatter in hexagons

* `scatter(density=True)` counts the points in hexagons instead of drawing them, each coloured by its count in the
  bins of the ramp `colors` and keyed in the legend row ("Points per hexagon"), with the linear fit and its numbers
  on top: for clouds too dense to read point by point. A number (`density=30`) sets the hexagons across the x
  range; facets share one lattice and one colour scale. In the HTML export each hexagon names its count. Its alt
  text adds the most points one hexagon holds ("Scatter plot with hexagonal bins. Linear fit: n = 2,400, r = 0.86,
  slope 0.49. Most points in one hexagon: 117."). New gallery figure `scatter_density`.

### Waffle chart

* `waffle` shows shares of a whole as 100 cells, one per percent, filled row by row from the top left, with each
  slice's name and share in a key beside the grid. It takes the data of a one-ring `donut` (`label`, `value`,
  `colors`, `order`; more than seven slices fold into "Other"). Cells round by the largest remainder, so they add
  up to 100; in a narrow figure the grid gives way to the key. Its alt text names the largest and smallest slice
  ("Waffle chart. Largest: Home (55%); smallest: Died (3%)."). New gallery figure `waffle_discharge`.

### Figures that describe their data

* A chart writes what its data shows into its alt text, in the figure's locale: the kind of chart and what stands
  out. `bars` name the highest and lowest bar as their labels write them ("Bar chart. Highest: Ward (30); lowest:
  ICU (12)."; ties named together, a stack by its total); `heatmap` and `surface` name the grid point where the
  value is highest and lowest ("3D surface. Highest at Hour 12, Week 3 (85%); …"); `timeseries` says where each
  series' line starts, ends and is highest ("Line chart. ICU: from 41 (2025-01-01) to 52 (2025-12-01), highest 55
  (2025-08-01)."), the line being the rolling mean (or the `summary=` centre) and not the raw values under it, four
  series at most and then how many more; `spread`, `raincloud` and `ridgeline` name the groups whose centre is
  highest and lowest ("Interval plot. Highest median: ER (5.4); lowest: ICU (2.4)."), the centre they draw (the
  mean where `summary=` centres on it) written as their numbers write it. A facet's rows are named as the captions
  name them ("2025 · ICU"). `kaplan_meier` gives each group's median as its panel header writes it, or where the
  curve stays above half the share still without the event at its last time, and the log-rank p where it shows one
  ("Kaplan–Meier curve. Median: ICU 9.0; Ward not reached (64% at 24). Log-rank: p = 0.038."); `forest` gives
  the pooled estimate with its interval, then the highest and lowest estimate ("Forest plot. Pooled: 0.82 [0.70;
  0.96]. Highest: Lee 2021 (1.20); lowest: Smith 2019 (0.55)."); `dotplot` names its highest and lowest row in
  its digits ("Dot plot. Highest: Medical (13.00%); lowest: Cardiac (6.00%)."), with `summary=` the centre it
  draws; `scatter` gives each panel's linear fit as its header writes it ("Scatter plot. Linear fit: n = 144,
  r = 0.64, slope 0.23."), or with `fit=None` how many points it draws; `donut` gives the total its centre writes
  and the largest and smallest slice of the inner ring ("Donut chart. Total: 700 patients. Largest: Home (59%);
  smallest: Died (3%)."); `likert` names the items with the highest and lowest share on the high side of the split
  ("Likert chart. Highest share at 4–5: Staffing (75%); lowest: Food (15%)."); `sankey` gives its total and the
  largest flow at each step ("Sankey diagram. Total: 270. Largest flow per step: ER → ICU (100); ICU → Home
  (130)."); `chord` the largest exchange and the groups with the highest and lowest total; `venn` each set's size
  and how many are in all of them ("Venn diagram. Sets: Diabetes (120), Obesity (90). In both: 40.");
  `correlation` names the pairs with the highest and lowest correlation; `funnel` gives its studies, the pooled
  estimate and Egger's test as its header writes them ("Funnel plot. 14 studies; pooled estimate 0.80, Egger's test
  p = 0.018."); `prisma` the records at each stage ("PRISMA flow diagram. 1,325 records identified, 1,020
  screened, 110 reports assessed, 18 studies included."); `risk_of_bias` the overall row and the domains most
  often judged high ("Risk-of-bias summary. Overall: 2 low, 7 some concerns, 3 high. Most often high:
  Randomisation (2)."); `arcs` the largest link ("Arc diagram. Largest link: Ward → Rehabilitation (61).");
  `swimlanes` how many intervals in how many rows, from the earliest start to the latest end, and the longest
  interval as its tooltip names it (not when drawn `into=` another figure); `partition` names the largest and
  smallest part of its top level as `donut` does; `lanes` gives its rows and its highest cell as the cell's tooltip
  writes it ("Lane chart. 6 rows; highest at Bed 3, 10:00–10:30 (95%)."); `table` its rows and columns and the
  columns' names, the HTML table carrying the cells. Every chart but the palette swatches describes its data.
* The alt text (title, subtitle and description) is the description of every saved file (PDF Subject, PNG and TIFF
  description, SVG `<desc>`), the HTML figure's label for screen readers and the host manifest's `alt`.
* `figure.description` holds the sentence; set it to write your own, or to `None` to leave it out.

### Figures linked across a report

* `report().write("….html")` draws its figures as interactive SVG, as `save(formats="html")` does, instead of PNG
  images: tooltips, highlighting and turnable surfaces work in the report too. The fonts, styles and scripts are
  embedded once for the page, not once per figure. Markdown keeps PNG images at `dpi`.
* Figures on one page answer each other: pointing at a group (or its legend entry) in one figure highlights the
  group of the same name and colour in every other, the rest fading as in the figure itself. hairline keeps a
  group's colour across charts, so name and colour together are the same group. This holds in a report and on any
  page that holds several figures from `save(formats="html")`.

### 3D surfaces

* `surface(data, x, y, z)`: one value over two numeric axes (time of day by week, dose by age) as a 3D surface
  from a fixed viewpoint (`elevation=`, `azimuth=`), its height binned into the steps of a ramp (`colors=`) and
  keyed in the legend row; `gradient=True` blends each cell's colour along the ramp instead, the key showing the
  ramp at each tick. Drawn as flat vector shapes, so PDF and SVG stay sharp; ticks sit on the edges nearest
  the reader, titles clear of them. A pair without a row leaves a gap in the surface.
* In the HTML export the reader turns the surface by dragging or with the arrow keys (Home or a double click
  returns to the printed view), and the pointer reads the nearest grid point. The file stays one offline page.
* `heatmap(data, x, y, z)`: the same grid as one cell per pair, in the same bands or gradient and key; a row
  highlights as one series in HTML. `surface(heatmap=True)` draws it beside the surface (the double size by
  default): the surface shows the shape, the heatmap the values, and in HTML pointing at either marks the same grid
  point in both.

### The cohort at a glance, and notebooks that show and save

* `study().profile(dates=, by=)`: one tile per variable. A histogram for each number on round bins (5 years, 5 kg,
  1 day), its median as an ink line, "Median (IQR)" in the header; the share of each level for each category; and
  for each column of `dates` (dates or ISO date text) patients per month, quarter or year. Missing values are named
  beside the variable ("9 missing"). The table is Table 1 of the whole cohort, whatever its groups.
* `by=` splits every tile into the same groups, in the session's colours, named once in the legend row; rows
  without a group are a grey "Missing". The table gets a column per group before Overall.
* Tooltips name the bin, level or period, and the group.
* In a notebook kernel (Jupyter, VS Code) a figure shows itself when a cell ends with it, once, at its own size and
  at twice the screen resolution; a study result shows its figure, sentence and table. Figures made along the way
  (`result = study.profile()`) no longer show on their own. Paperings, scripts and terminal IPython keep pyplot's
  behaviour.
* `figure.save(name, formats=)` saves a figure as `hl.save()` does; `result.save(name)` writes the figure and the
  table as `name.csv`.
* A figure prints as one line (`<hairline figure 'Bars', 120 x 84 mm, 1 panel>`) instead of every field.

### Other measures beside spread rows

* `spread(columns=)` writes other measures of each group beside its numbers, not drawn: a column, several, or
  `{column: label}`. Each shows the centre and interval named in `stats` (`stats=("mean", "iqr")` writes
  "61.4 (53–73)"); the caption says which. A group without values writes "–".
* With written columns, every number column beside the plot (Median, IQR, n, the written ones, Δ and p) is named
  once under its values, on the axis title's line, and the rows hold values alone. Without them nothing changes;
  under each row, on a narrow figure, every number keeps its label.

### A brand short of chart colours says how to add them

* When a chart has more groups than the brand has slots, the error now says where slots come from: the brand's
  `defaults.hairline.categorical`, or failing that `color.primary`, `secondary` and `tertiary`. Colours named under
  `color.palette` are not slots until listed there, so a brand that names five colours but sets only `primary` has
  one slot. The advice to fold categories into "Other" stays for hairline's own palettes, where it fits.
* "1 slot", not "1 slots".

### Tooltips on every chart

* `raincloud`: each group's box reads its n, every measure of `summary=` and `stats=`, and with `compare=` its Δ
  [95 % CI] and p, as the numbers under the groups; each point reads its value ("Surgical: 12.3"). Hovering a group
  keeps its density, marks and points in colour, in every `facet` panel; values cut by `clip` and groups below
  `min_n` have no tooltip.
* `ridgeline`: each ridge reads its n, its centres and the `stats=` and `compare=` numbers beside it, at its median
  line (or its peak); hovering it keeps it in colour, in every panel.
* `study().describe()`: each overview row reads its median, IQR, range and n. The other study figures were already
  covered by the charts they draw.
* `prisma`: each box reads its label and count, the exclusion box its reasons one under another; the box text stays
  in view.
* Tooltips can hold several lines. A test runs every gallery figure and fails when one exports a series without a
  tooltip, or when a chart has no gallery figure.

### Reference in the legend

* `reference_legend=True` on `bars`, `spread`, `dotplot`, `raincloud`, `ridgeline`, `scatter`, `timeseries` and
  `kaplan_meier` names the labelled reference in the legend row, as a dashed entry, instead of at its line. One
  labelled reference at most: two dashed entries look alike.

### Host contract version 2

* A host context of version 2 gives the document's `column_width_mm` and `page_width_mm`: a figure of size
  `"single"` takes the column, every other size the page, instead of one host width overriding `size`. The manifest
  names each figure's `"span"` (`"column"` or `"page"`). `width_mm` stays the fallback, so version-1 hosts work as
  before. A column too narrow for a chart is refused by its layout errors; the text never shrinks.

### Narrow columns

* `dotplot`, `forest` and every chart drawn to its content grow for a caption, title or legend that wraps to many
  lines in a narrow column, instead of stopping with "figure too small". A height you give is still kept, or
  refused when too short.
* The value axes of `dotplot`, `forest`, `spread` and `likert` thin their ticks to the plot's width, as the other
  axes do: "−0.50" and "−0.25" no longer meet on a narrow plot.
* `correlation` wraps the names to the width that leaves the largest cells when the usual wrap would push the matrix
  past the figure's edge, and says so plainly when no wrap fits.
* `ridgeline`: a mean diamond on a flat bottom ridge no longer reaches below the panel; the plot grows instead.
* `check_layout()` measures censor ticks and diamonds by their drawn shape.
* The hard cases include every chart in a 75.7 mm column (a journal PDF column), drawn through the host hand-off.

### Fixes

* Values beside horizontal bars side by side (`bars(by=..., horizontal=True)`) no longer run into each other: the
  plot grows until each bar is as tall as its value, as the category labels already keep their rows apart.
* With a brand of fewer categorical slots than groups, explicit `colors=` (a mapping or a ramp) now draw: only
  series that would repeat a colour are refused.
* A reference's `legend_label` joins the legend row also when the chart sets its own legend (`raincloud(summary=...)`)
  or shows none.

## 0.3.0

What two real reports needed beyond 0.2.1: a quality report on a perioperative drug and the
staffing of a surgical unit over the day. Then two rules for every chart: nothing overlaps, and the same measures
(`summary=`, `stats=`) on every distribution chart, with differences between groups as numbers beside them
(`compare=` and `numbers=`). Existing calls keep working; a figure whose texts or marks collided now lays out
without the collision (see "Nothing overlaps" below).

### For reports

* `bars(facet=, scales=, columns=)`: one panel per facet value, each with its own value axis or one shared
  axis, the facet's total in its panel header. `top=` and `other=` keep the largest categories per panel and
  fold the rest into one bar.
* `partial=` on `bars()` and `timeseries()`: incomplete periods are drawn lighter and named in the caption, in
  the locale ("Unvollständig, heller: 2021 (2 Monate)").
* `show_n=` on `bars()`, `spread()` and `ridgeline()`, `n=` on `dotplot()`: the n after the label or in the
  numbers column, formatted in the locale; colours and `order` keep keying on the bare group.
* `min_n=` on `spread()`, `ridgeline()` and `raincloud()`, `clip=` (a quantile or `(low, high)`) and
  `clip_stats=` on those and `scatter()`: groups and values left out are counted in the caption.
* `normalize=` on `bars()`: shares from counts, the n of each category kept in its label.
* `color_by=` on every chart with groups: groups coloured by a coarser column, which the legend lists and the
  palette check counts. `dimension=` and `hl.scope()` keep the categories of one dimension off the slots another
  dimension holds, with an error naming both when the palette is full.
* `spread(stats=("levels", ...), discrete=True)`: the most frequent values with their shares, and quantiles on
  the data's own levels, each level written as given (12.5 mg, 50 mg). `spread()` and `describe()` warn when a
  median falls between two levels that each hold more than 20 % of the values.
* `table()`: any frame in hairline's typography, numbers in the locale, wrapped headings, indents kept,
  `bold_rows=` and `footnotes=`; `save()` writes it as PDF, PNG, SVG and as a real HTML `<table>`.
* `report()`: figures and tables numbered in the locale, in one self-contained Markdown or HTML file.

### Over the time of day

* `lanes()`, `levels()` and `swimlanes()`, with `days=` (weekdays, weekends, a list), `hours=`, `spans=` and
  `into=` / `panel=` to draw into a composed figure on one time axis.
* `figure(heights=, sharex=, sharey=)`: panel rows sized by content; rows with `heights` share y only when asked.
* `HairlineFigure.time_axis()`, `integer_axis()`, `row_blocks()`, `legend_ramp()` and `hover()` for hand-built
  figures. `legend_ramp()` draws a binned colour key with hairline outlines in the legend row, after the series items.
* Quantiles of whole people (`levels()`, `spread(discrete=True)`) use the inverted empirical CDF (R's type 1):
  the 0.9 quantile of daily peaks is the count that is enough on at least 9 of 10 days.
* `correlation()` shows its colour key as the binned `legend_ramp()` key in the legend row, with
  outlined squares, as the R package's `hl_correlation()` does now.
* The time-of-day window no longer gains an hour from float noise in a data limit: a span from 07:00 read
  6.999999999999998 once the axes were placed, and the axis started at 05:00 instead of 06:00.

### Surveys

* `likert()`: diverging bars for rating scales. The levels are binned so their colours can be told apart (a
  ten-point scale reads 1–2, 3–5 | 6–8, 9–10; `bins=` names others), a middle level is centred on the split,
  `reverse=` recodes and marks negatively worded items, `group=` draws sections, median, IQR and n stand beside
  each row, and the binned key sits in the legend row. Agreement takes the diverging ramp's first pole (blue).
* `spread(section=, panel_letters=, mean=, sort="median")`: rows in lettered blocks under their names, the mean as
  an open diamond beside the median, rows ordered by median; the legend row names median and mean.
* `bars(respondents=)`: multiple-choice answers as shares of the panel's respondents, each respondent once per
  answer, with a caption note that several answers were possible. `context=` draws categories in the context grey
  (an exclusive "none" answer), last when sorted by value; `header="n"` gives each facet its n instead of its
  total; `show_n="column"` writes each bar's n in a column right of the panel; `inside="name"` writes each stacked
  segment's name and value inside it, in greys by position, so rows may hold different answers.
* `HairlineFigure.numbers_column()` for a numbers column beside a hand-built panel; `legend_ramp(labels=)` names
  the steps of a binned key; the legend row takes a `"diamond"` (open marker) item.

### One design across charts

* Category and row names are set in ink in every chart, as spread, forest and Likert rows already were; numbers on
  the axes (years and lane numbers included) stay faint. Bar, ridgeline, raincloud and study panels change.
* Binned keys (`legend_ramp()`, the correlation heatmap, `likert()`, `lanes()`, `levels()`) start at the left
  edge after the series items, as every other legend does, instead of sitting at the right.
* Interval headings follow the locale: "Effect [95% CI]" in English, "Effekt [95 %-KI]" in German, on `forest()`,
  `dotplot()` and `study().effects()`.
* `levels(by=...)` shades its panels in greys unless `colors=` is given, as its binned key already was: the panel
  names say whose levels they are, and the hues stay free for the places drawn beside them.
* `colors="blues"` (any ramp name) on any chart gives ordered groups the steps of one ramp, light to dark.
* `dotplot(percent=True)` draws shares as percent; `arcs(key_title=)` names the width key, which now has a title
  by default.

### Options every chart shares

* One module (`charts/options.py`) applies the options every chart shares, so each works the same wherever it
  appears; `docs/guide/options.md` shows which chart has which.
* `reference=` (0.9, (0.9, "Target"), a list of them or {"Target": 0.9}) on `bars`, `spread`, `dotplot`,
  `raincloud`, `ridgeline`, `scatter`, `timeseries` and `kaplan_meier`: dashed lines on the value axis, labelled at
  their end, or above the rows on charts drawn as rows. `dotplot(reference=)` now draws this line instead of a
  plain null line.
* `highlight=` on the same charts keeps the named groups in colour and greys the others, legend included; on bars
  it now reaches bar series, and a highlighted group keeps the colour it has without the highlight.
* `key_title=` titles the legend row on every chart with a legend (`HairlineFigure.key_title()` on hand-built
  figures); `x_title=` and `y_title=` on every chart with axes (`x_title` is the same as `axis_title` on `spread`
  and `likert`).
* `min_n=` on `bars`, `scatter`, `likert` and `dotplot` (with `n=`); `sort=` ("median", "mean", "n") on `raincloud`
  and `ridgeline`; `percent=` on `raincloud`, `ridgeline` and `scatter`; `clip=` on `timeseries`;
  `show_n=False` on `raincloud`, `dotplot` (the n column then only counts for `min_n`) and `likert` (n left out of
  the key numbers); `dotplot(order=)`.
* `facet=` on `scatter`, `raincloud` and `ridgeline` (panels on shared axes, each with its own fit or comparisons;
  ridges on one height scale) and on
  `spread`, `dotplot` and `likert` (a block of rows per value under its name, on one axis; a group keeps its colour
  in every block).
* `ridgeline` keeps room above the top ridge for the labels of reference lines.
* Three gallery figures in both languages: `scatter_sites`, `spread_years` and `ridgeline_sites`; `dotplot_rates`
  draws a benchmark.

### Summaries: the same measures on every chart

* `summary=` chooses the marks on `raincloud`, `spread`, `ridgeline`, `dotplot` and `timeseries` from one
  vocabulary: `"median"`, `"mean"` (an open diamond), `"iqr"` (a thick bar), `"range"` (a thin line), and `"sd"`
  and `"ci"` (the mean's SD or 95 % CI as a slim bar). A summary you give is named in the legend; without one,
  each chart draws what it did before. See `docs/guide/summaries.md`.
* `stats=` writes the same measures as numbers: rows under the groups (raincloud), a column beside the ridges
  (ridgeline), the panel headers (timeseries, now also `"iqr"`, `"sd"`, `"ci"` and `"n"`) and the column of
  spread (now also `"sd"` and `"ci"`). Their labels follow the locale ("Spannweite", "95 %-KI").
* `dotplot(summary=("mean", "ci"))` takes one row per value and draws one row per label, with its n.
  `timeseries(summary=("median", "iqr"))` draws each x's centre as a line over its interval as a band.
* Legend keys `"tick"`, `"bar"` and `"slim"` for the marks; the numbers column beside a panel holds several
  measures per row, aligned.
* Numbers under the x axis never meet: `n = 20` shortens to `20` after the label `n`, and a row that still cannot
  stand apart stops the figure with what would fit.

### Comparisons

* `compare=` on `raincloud`, `spread`, `ridgeline` and `dotplot` (with `summary=`): each group's difference from one
  group or from the group before it (`"adjacent"`), with its 95 % CI and p, written beside the other numbers, never
  over the data. The test follows the centre: the Hodges–Lehmann shift and Wilcoxon rank-sum test with the median,
  the difference in means and Welch's t-test with the mean alone. The caption names it and, for several
  comparisons, says that p values are not adjusted.
* `numbers=` on `spread`, `dotplot` and `forest`: `"auto"` (beside the plot while it keeps its least width, else
  under each row, as before), `"right"` (always beside it) or `"below"` (always under each row).
* Messages that stop a figure name the chart that was called: a dot plot's says `dotplot`, not `forest`.

### Nothing overlaps

* `check_layout()` lists what a reader would see collide in a figure: text over text, text off the figure, marks
  outside their plot. Every gallery figure and the hard cases in `tokens/fixtures/stress.json` are checked on each
  test run, in both languages; `docs/guide/layout.md` has the rules.
* Marks stay inside their plot: data reaching an outer tick widens the axis by the largest mark's half-size.
* The plot grows until no two y labels meet; x axes take fewer ticks where their numbers would meet; names on an x
  axis wrap to their slot, and labels of several lines get their room under the axis.
* Values inside stacked bars show only where the segment holds them.
* Count axes tick at whole numbers; numbered categories (years) keep their order in `bars`; titles follow bars
  that turn horizontal.
* More groups than colours: `raincloud`, `spread`, `ridgeline` and `chord` draw them in one colour instead of
  refusing.
* `correlation` wraps long names and leaves values out of cells too small for them; `arcs` grows the figure for
  tall labels instead of refusing.

The R package mirrors all of this under the same names (`hl_bars(facet = ...)`, `hl_lanes()`, ...); a composed
figure there is `hl_rows()`.

## 0.2.1

### Long labels

* Long labels wrap instead of running off the figure, by one rule in every chart: a label keeps one line while the
  chart keeps its minimum size, and otherwise wraps into the room that size leaves. Donut and chord labels wrap
  beside a ring of the minimum radius, Venn set names beside circles of the minimum radius, risk-of-bias domains
  (and the `overall` row) beside bars of `risk_of_bias.min_plot`, Sankey labels beside links of `sankey.min_plot`
  (new tokens), and the forest plot's `favours` labels between the null line and the panel's edge. A value that no
  longer fits after the last line takes a line of its own.
* A word wider than its room is a `HairlineLayoutError` that names the label, the room it needs and the room the
  figure leaves, as the forest and spread layouts do.
* The donut's `total_label` wraps inside the hole, and is refused with the hole's width when a word does not fit.
* Labels taller than the panel grow the figure instead of piling up: a Sankey diagram keeps a line of height per
  node on average and a gap between nodes that holds the tallest label (40 sources at 120 mm lost a node above the
  panel), a nested donut's key starts at the top of the panel and runs on below it (80 children started at
  y = -455 pt), and donut, chord and Venn labels that need more height than the panel make it taller. These charts
  never shrink: at normal widths they keep the size they had.

### Fixes from the 0.2.0 stress test

* Study endpoints with more groups than the palette has colours (nine groups on an eight-slot palette), or a
  categorical variable with more categories than that, return their table, values and text with `figure=None` and
  a warning that says why, instead of failing. `describe()`, `compare()`, `distribution()`, `survival()` and
  `over_time()` follow the same rule.
* The log-rank test counts each group's number at risk and deaths at every event time from its sorted times at
  once, so it is linear in the rows: 100,000 rows take a fraction of a second. Its values are unchanged.
* Values too small to show within six decimals keep two significant digits: a median near 1e-9 reads
  0.0000000012 in tables, texts, spread key numbers, tooltips and axis labels, not 0.000000. Float noise is snapped
  away relative to the value, so values near 1e-11 keep their digits too.
* `save()` raises `HairlineLayoutError` itself when a figure cannot be laid out, as drawing does, instead of
  wrapping it in a `RuntimeError`. The R package now refuses the same figures in `hl_save()`.
* Brand files follow one rule for the shape of every section hairline reads: `color`, `color.palette`,
  `typography`, `defaults.hairline`, its `colors`, `groups`, `sizes` and `outputs`, and `meta` are mappings; a list
  (`typography.fonts`, `categorical`, a group's members) may be written as its single value
  (`categorical: harbor`); each font entry is a mapping. Anything else is an error naming the file, the key and
  what it holds. A key given twice in one mapping is an error naming its line, as in R, instead of the last one
  winning.
* `save()` refuses a dpi below 20, at which text is smaller than a pixel, instead of failing inside FreeType.
* A bar whose values are all missing draws no bar, no value label and no tooltip, instead of a bar labelled 0.
  For sorting and percent totals it counts as zero, as before.
* Study texts count one row in the singular: "1 participant", "1 row repeats an id", "1 value is infinite",
  "1 variable". `study(unit=...)` takes a plural noun, whose singular drops a final s, or a singular and plural
  pair such as `("mouse", "mice")`.
* `use(output=...)` refuses an unknown export type with `brand=False` too.
### Narrow figures (one column of a two-column page)

* Axes charts keep their plot room: when the title, legend, panel headers, axis or table would squeeze the panels
  below `spacing.min_plot_height` (8 x the base size, for all panel rows together, each row at least
  `min_panel_height`), the figure grows instead of failing with "figure too small". `scatter(by=...)` and
  `timeseries()` at 75 mm (`width_mm` from a host context) used to fail; the rule lives in the frame, so it holds
  for every axes figure, hand-built ones included. Figures with room to spare keep their size (the gallery is
  unchanged). It replaces the Kaplan–Meier-only `keep_plot_height()` and the `survival.min_plot` token. A chart
  can ask for more room (`HairlineFigure.min_plot`): `raincloud()` does, by its bracket levels, and the study
  overview asks for less (`study.overview_min_row` per group row), as its strip is sized from its rows.
* `HairlineFigure.resize(width_mm=None, height_mm=None)` sets a chart's size after the fact, as `hl_save(width_mm
  =, height_mm =)` does in R; a chart fitted to its content (forest, spread, ...) is fitted again for a new width.
  "Figure too small" (still raised for drawn panels) now names the height that fits: "make it at least 52 mm tall
  (figure.resize(height_mm=52))".
* `bars()` lies down when its category names, or the values over its bars, are too wide for upright bars at the
  figure's width (`bars.label_space` x the base size between neighbours), not only by label count and length:
  seven or eight department names collided at 85 mm, and eight already did at 120 mm.
* `raincloud()` comparison brackets keep room for their p labels: a short plot grows until every bracket level is
  taller than its label, instead of stacking the labels into the brackets above.
* `scatter()` draws points at the axis limits whole; limits end on a break, so the panel edge cut them in half.
* Numbers from 10^9 on are written in one short-scale unit per axis and per bar chart (`1.25 tn`, `0.8 tn`;
  German `Bio.`, `Mrd.`), with the tick step's decimals on axes and `numbers.compact_digits` on bars, instead of
  thirteen digits that ran past the bars and the figure. Tooltips keep the full number.

## 0.2.0

* Study results carry `numbers`: the unrounded quantities their table, values and text are formatted from. Per
  group n and the median and quartiles, mean and SD, range, or counts and shares; for a test its method,
  statistic, degrees of freedom where defined and p (NaN when undefined); for survival n, events, medians and the
  log-rank test; for effects the estimates, intervals, scale (ratio or difference) and, for formula models, the
  reference level of each factor.
* Every study result counts the rows it analysed and those left out because the variable, group or date was
  missing, overall and per group, and its text says so when rows were left out: "82 of 100 patients; 18 without
  a value were left out." `describe()` names the variables with missing values; rows without a group are counted
  in Overall only, and the text says how many.
* With `id=`, `describe()`, `compare()` and `distribution()` refuse a variable with more than one row per id
  instead of counting repeated measurements as separate patients; the error names the id column and the most
  rows per id, and points to one row per id or to `over_time()`.
* Rows in groups that `order=` leaves out are counted (`other_groups`) and named in the text, so the analysed
  count is exact when `order` selects groups.

### Fixes from a second external review

* `study(order=...)` refuses a group named twice, which analysed the same rows as two samples (Kruskal–Wallis on
  three samples instead of the rank-sum test on two).
* A variable named like the column the endpoints add for the group (`_group`) no longer breaks `compare()` and
  `distribution()`; the internal name never collides with a data column.
* A group called "Overall" keeps its own column in `describe()`; the aggregate is then "Overall (all)".
* A group column without a single value, or an `order` that names none of its groups, is a study error that the
  endpoints name, instead of an `IndexError`. `compare()` and `over_time()` refuse a variable with no value in any
  group.
* `stats=[]` is refused with a clear message.
* `HairlineFigure.percent_axis()` takes `digits`, and the new `HairlineFigure.number_axis()` does the same for
  plain numbers: the decimals of the values a reader looks up in interactive output. A power of 89.6 % no longer
  shows as 90 % beside a 90 % target. Without `digits` tooltips follow the shared digits rule as before; ticks
  are unchanged.
* `import hairline` no longer loads pandas. Chart and study functions load on first use, so a figure drawn with
  `figure()` and saved as SVG or HTML never imports pandas, and `import hairline` takes about 40 % less time.

### Fixes from a stress test

* Numbers keep their exact value at any size: 1,000,000,000 no longer prints as 1,000,000,001, and 1,234.499999
  rounds to 1,234. The float tolerance no longer grows with the number.
* Nested donuts and partitions match children by their whole path, so a label repeated under two parents
  ("Other", "Shared") no longer counts its children twice.
* `kaplan_meier(order=...)` and `study.survival()` test only the groups they draw; a group left out of `order`
  is no longer part of the log-rank p. Groups without a single event draw without a test instead of failing,
  and missing follow-up times are refused.
* `save()` writes every format before it replaces anything: a failed format, or a folder in the way, leaves
  existing files as they were.
* Stacked bars put negative segments below zero, as the R package does, with the signed total past the positive
  segments. Percent bars refuse a category that totals zero.
* The forest plot and dot plot refuse a table that leaves no room for the intervals, instead of drawing the axis
  backwards; the error names the room needed.
* A data column named `Count` stays a column when rows are counted (the count becomes `Rows`).
* HTML embeds the font the figure was drawn with: the installed files of a custom font, the bundled files only
  for Hairline Sans. Tooltips keep the locale the figure was made in.
* TIFF files carry the figure's title and description, as the other formats do.
* `spread()`, `timeseries()` and the other grouped charts find numeric groups from text `order` (`["1", "2"]`).
* `share_above` leaves missing values out of its denominator; `raincloud()` leaves them out of the cloud and its
  n; `describe()` keeps its overview when one group has no values; Venn diagrams count iterators like lists.
* Clear errors for inputs without a defined result: rolling windows below 1, PRISMA counts that are negative or
  fractional, standard errors of zero or less, an interval with only one end, repeated risk-of-bias judgements, a
  linear fit without two x values, a constant column in a correlation. Rank tests on all-equal values read
  "p not defined".
* The t quantile and the chi-square tail hold at extreme degrees of freedom and probabilities.

### Fixes from a second stress test

* Numbers are rounded in decimal from the 15 significant digits a double holds: 999,999,999,999,999.4 stays
  999,999,999,999,999, and the stored 8.645 is a half. A missing number reads "–", an infinite one "∞".
* Decimals follow the data's spread as well as its size, so 0.0004 and 1000.2 ± 0.1 keep their digits in tables,
  key numbers and tooltips. A median between two small whole numbers keeps its half (2.5, not 3). Bar, flow and
  donut labels keep the data's decimals (0.12, not 0), slopes show two significant digits, survival medians gain
  decimals for short times, and forest and dot plots show small estimates with the digits they need.
* The Kaplan–Meier median on a flat 50 % is the middle of the flat, as survival::survfit takes it. The log-rank
  test, as survival::survdiff, uses only groups with expected events and is left out (no p) where it is undefined
  instead of failing.
* A missing group label, an `order` naming no group, empty data, text where numbers belong, and values a chart
  cannot draw (an estimate outside its interval, a self-flow, negative arc values) each give a message that names
  the column and row.
* Flow charts skip missing values like bars and donuts; an arc carries both directions of a pair (A ↔ B) instead
  of two arcs drawn on top of each other. A real "Other" joins the folded "Other" slice.
* Pandas categories set the group order in every chart. Scatter fits cover the groups drawn.
* Ridgelines show a group too small or uniform for a density as spikes. Egger's test needs three studies with
  different standard errors and reads "p not defined" otherwise.
* Dates in study data are left out of tables (follow them with `over_time()`). Unknown columns, empty studies and
  unknown types are named.
* Saving checks sizes and resolution, reads formats in any case and each once.
* Date tooltips keep the data's time zone and show the clock time for intraday data.
* Figures fitted to their content keep the room for labels turned upright.
* `save()` takes any background colour, saves through a link to its target and keeps short temporary names. A
  drawing error raises instead of leaving a blank figure. `use()` refuses sizes of zero or less and empty palettes.
* Greek letters (α, β, Δ, χ) fall back to DejaVu Sans, glyph by glyph; the bundled font has none.
* `km_estimate()` is vectorised: 50,000 rows take milliseconds instead of seconds.

### Fixes from a third review

* Models fitted from arrays (statsmodels OLS or PHReg without pandas) reach the forest plot, their terms named
  from the model.
* A group named twice in `order` is refused instead of entering the analysis twice.
* Labels that read the same as text (1 and "1") are refused instead of merging their groups.
* Negative bars have proper hover targets in HTML.
* A Kaplan–Meier fit with delayed entry counts only those who have entered in the number at risk; weighted fits
  keep fractional counts.
* Tooltips show seconds when the times have them; ISO text with mixed zone offsets reads in UTC.

### Fixes from a fourth review

* A group left out of `order` no longer adds its categories to a comparison's table: they changed the
  χ² test's degrees of freedom and p-value although none of the group's rows were analysed.
* A 2 × 2 table with an expected count below 5 is tested with Fisher's exact test instead of χ².
* With `id=` set, every endpoint that counts patients (`describe`, `compare`, `distribution`, `survival`)
  refuses an id with more than one row, wherever its values are missing: counts and events take every row.
* The rank-sum p keeps far tails in either order of the groups (it was 0 for one order).
* The SD of a single value is undefined and reads "–" (it read 0.0).
* `compare()` keeps a decimal for quartiles of small whole numbers, as `distribution()` does.
* `.values` of `compare()`, `distribution()` and `survival()` holds the group summaries under `"groups"`,
  beside `"test"` and `"p"`, so a group named "test" or "p" no longer overwrites the test or loses its summary.
* `over_time()` reads ISO times across a clock change (mixed offsets) in UTC.
* The README installs the development version from GitHub; the version is now 0.2.0.dev0, so a checkout is
  told apart from the 0.1.0 release on PyPI.

### Fixes from the pre-release stress test

* Charts that fit their height to their content (`spread`, `forest`, `dotplot`, `correlation`, `arcs`,
  `partition`, `prisma`, `risk_of_bias`) no longer draw the provisional figure as pixels to measure it. Its memory
  grew with the square of the width: 2.8 GB at 4 m, and a 100 m host width filled the machine. Only the frame is
  laid out now, in pt, which is also faster.
* A PNG or TIFF beyond 600 megapixels (about an A0 poster at 600 dpi; token `export.max_megapixels`) is refused
  before its buffer is allocated, by `save()` and by `savefig()` on a hairline figure, with the size and dpi that
  asked for it. matplotlib no longer limits raster sizes itself.
* A `use()` call that fails (a base size of 0, an unknown palette) no longer comes back with every new host
  context: its arguments are kept for re-applying only once they have been applied. Every later figure in the
  session failed with the first call's error.
* A host context whose `width_mm`, `base_size` or `dpi` is not a number above zero warns once and leaves that
  value out (it reached matplotlib as it was); an explicit `width_mm` or `height_mm` of 0 or less is refused, as
  in R, instead of falling back to the preset or failing inside matplotlib.

* A host context is applied without stopping anything: a `locale` like "de-DE" is read as "de", one hairline
  lacks ("fr") warns and is left out (it stopped `import hairline`); a style that cannot be applied (a broken
  `_brand.yml`) warns instead of failing the import; `figure_dir` and `design` of the wrong kind warn and are
  left out; `interactive: "false"` no longer turns HTML on. The first figure after a new context already has its
  style (it had the previous one), and a damaged `hairline-figures.json` is replaced with a warning instead of
  failing every save.
* `use(background=...)` refuses a value that is no colour (it stayed in the session and failed every later
  figure); a brand's `base_size` must be a number above zero; `save()` refuses an empty name.
* Infinite values are refused with the column and row in every chart that reads numbers (`donut`, `partition`,
  `sankey`, `chord`, `arcs`, `correlation`, `kaplan_meier`, `spread`, `scatter`, `bars`, `timeseries`, PRISMA
  counts, `spread` marks): they crashed or drew NaN shapes. Text in a number column of `bars`, `timeseries`,
  `scatter` or `correlation` gets the "needs numbers" message the other charts give.
* Clear messages instead of internal errors: `kaplan_meier` without time and event columns, with `stats` that are
  not (label, value) pairs, `times` that are negative, or an `order` group without a fit; `prisma` with
  `excluded_reasons` that is not a mapping; `risk_of_bias` with a missing study or domain; `donut` without a
  label column; `correlation` with two columns of one name; `raincloud` with no values; `spread` with `marks` for
  a group that is not drawn or that are not finite, a statistic named twice, or `digits` that is not a whole
  number; `funnel` on a ratio scale with standard errors so large that its limits pass ratios of 1e±10 (a model
  with separation); timeseries bands and events that are not dates on a date axis (or numbers on a number axis);
  `bars(percent=True)` with negative values (they drew -100 % and 200 %).
* An empty `order` is no order. `stats="median"` is one statistic.
* Labels that leave a panel less than 2 x the base size (token `spacing.min_panel_width`) are refused, "figure
  too narrow", as a figure too short already was: long bar labels drew the bars into nothing.
* `dotplot` and `forest` keep their row pitch and the figure grows to hold every row; with many rows the rows
  were squeezed until their labels overlapped.
* Study: `order` without `group` is refused at `study()`; numeric `order` values name groups as text
  (`order=[2, 1]`); values of a numeric variable that are no numbers ("<5") or infinite are study errors the
  endpoints name; follow-up times that are infinite are refused; a DataFrame with a repeated index and `id=` no
  longer fails; `distribution()` draws the groups that have values; `effects()` refuses a term named twice (it
  dropped one); a variable named twice is refused. Numeric levels read the same in both languages (0.1 + 0.2 and
  0.3 are one level, 1e-4 reads 0.0001, -0 reads 0). Titles and sentences use the group's label ("by treatment
  arm") and keep acronyms ("Median PFS", not "Median pfs").

### Fixes for narrow figures and installed fonts

* `forest()` and `dotplot()` fit one column of a two-column page (75 mm): when the columns beside the intervals
  (effect, weight, extra columns) would leave the plot less than `forest.min_plot`, they move to a line under each
  study, aligned in columns under a two-line heading, as `spread()` does with its numbers. A 5-study forest failed
  at 75 and 85 mm; one too narrow even for that is refused with the room it needs.
* `kaplan_meier()` grows the figure when its frame (title, legend, header, axis, number-at-risk table) would leave
  the curves less than 8 x the base size high (token `survival.min_plot`): at 75 and 85 mm the curves had -7 and
  13 pt and the figure failed. Wider figures keep their size.
* `spread()` keeps its plot on a narrow figure. The key numbers sit beside the plot while it keeps at least
  8 × the base size (token `spread.min_plot`, as the forest plot has); on a narrower figure, such as one column of
  a two-column page (75 mm), they move to a line under each row, so no statistic is dropped. The plot had shrunk
  to nothing and its axis ran backwards, the tick labels piled on one another. A figure too narrow even for that
  is refused with the room it needs. Rows keep their pitch and the figure grows to hold them, instead of rows
  squeezed into the default height; `stats=[]` draws the plot to the right edge instead of failing.
* Text is drawn in a weight the font has: a requested weight resolves to the nearest face of the family, as
  browsers match fonts (600 of a family with 400 and 700 is 700). A title in Helvetica Neue no longer makes
  matplotlib log "findfont: Failed to find font weight 600"; HTML output embeds the faces actually drawn.

## 0.1.0

* First release.
