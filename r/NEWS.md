# hairline (development version)

New on maps:

* `routes` also takes your own lines, such as roads from a routing engine (GeoJSON, sf object), with their
  length in `km` and travel time in `minutes`; they are drawn smoothed.
* `fill_rings = TRUE` colours the distances of `rings`, darker the nearer.
* `kind = "stacked"` shows values split by `group`, such as years, as one column per place, its height the total.
* `cities` adds towns for orientation, small and in grey, where there is room.
* `credit` names the source of what you supply (`"osm"` for OpenStreetMap, or any text) in the caption. An attribution
  stated in the GeoJSON is credited by itself, and a source nobody names gives a warning.
* `show_distances` says whether labels state the distances of routes.
* `colors` also takes one colour, or a ramp's name for distances and driving times.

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
* Groups follow the order of a factor, the same at every place, and rows of one place and group add up.
* Negative values in a donut are an error; they used to be drawn wrongly.

# hairline 0.6.1

Corrections, on results first: several figures showed a number, an interval or a label that the data did not
support, and now either show the right one or stop with a message. Each change that can alter a figure you already
have is listed under "Changes to existing figures".

## Changes to existing figures

* Values that lie close together keep one decimal: haemoglobin medians of 12.7 and 13.3 used to read 13 both, beside
  p = 0.006. This holds on every chart and table for values with decimals from 10 up whose interquartile range is below
  10 (haemoglobin, BMI, sodium); wider ones (age, operating time), whole numbers, percentages and a map's route
  distances read as before, except that whole percentages below 10 drop an empty decimal (7%, not 7.0%).
  `digits = 0` gives whole numbers back on dot plot, spread, raincloud, ridgeline, time series and table, tooltips and
  alt text included, and `digits = c(haemoglobin = 0)` in a study.
* A difference takes more decimals where rounding would hide it: "0.6 [0.1; 1.2]" instead of "1 [0; 1]". `digits`,
  where you set it, is kept.
* The numbers of one figure agree in their decimals: tooltips with the labels on bars, sankey and chord diagrams,
  totals above facets, heatmap margins, a map's alt text, the panels of a time series, and bar facets with
  `scales = "shared"`. The tooltip of a percent bar may be finer than its label (96.3% beside 96%), but reads 0% or
  100% only for none or all. A study's tables and figures agree when `order` leaves a group out.
* On a dot plot with `facet = ` each row carries its own n, where every block used to repeat one block's, and
  `min_n = ` leaves out each row that is too small and names it with its block ("East · B").
* The caption of `clip = ` states a limit that is true: as you gave it ("above 7.5", not "above 8"), or, from a
  quantile, with the decimals it needs; in percent on percent charts; and it counts only the groups drawn.
* A time series writes its threshold as given ("≥ 12.5", not "≥ 13"), and a map its rings and reach.
* A small flow no longer reads 0 at its node or in an arc diagram, a total that cancels out reads 0 rather than
  rounding noise, and an arc diagram's key rounds half of its largest link up.
* The alt text of bars names a counted combination without rows as 0, as the chart draws it, and tells apart values
  below 0.000000001.
* Forest plots: `pooled = "random"` estimates tau² by restricted maximum likelihood (REML), as metafor's `rma()` does,
  instead of a formula that differed from it; estimate, interval, weights and tau² change slightly. I² for random
  effects comes from that tau² and agrees with it. A fixed effect is unchanged.
* `hl_effects()` recognises ratios under their longer names ("aOR", "adjusted hazard ratio") and draws them on a log
  axis around 1 instead of as differences around 0. A table whose intervals all lie above 0 without such a name warns;
  `ratio = TRUE` or `ratio = FALSE` settles it.
* Percent bars, dot plots and tables read given values as shares from 0 to 1. Bars stop at a value above 1 (90 for
  90%); the other charts, where more than 100% can be real, warn when most values are far above 1. Percent
  references on a dot plot are shares too (`reference = 0.1`); a number above 1 still works until 0.7, with a
  warning.
* Stacked percent bars stop at a missing part, whose place the others used to fill, and warn when given shares do not
  add up to 1.
* Missing values are named in the caption instead of disappearing into a total: a category, part, flow or place that
  adds up only some of its rows, and a group without any value on the distribution charts.
* A single proportion of 0/1 data gets a Wilson interval, which stays within 0 and 100%.
* A rolling mean on numbers runs over the last x values rather than the last rows, and is called "Rolling mean
  (7 values)". Dates, hours and years get ticks of their own kind (2021, not 2,021), and text on the x axis of a
  time series stops with the way to turn it into dates.
* Small parts read "<1%", and parts just short of the whole ">99%", where they used to read 0% and 100%.
* `hl_kaplan_meier()` names the level of its bands when a fit holds another than 95%, and always in the alt text.
* `hl_dotplot()` with `compare =` and `facet =` draws; it used to stop with an error. So did lying bars from 10^9 on,
  `hl_bars(respondents =)` without `facet =`, and `hl_table()` with `digits =` for some of its columns.
* A time series with `order =` and `clip =` takes the limit from the groups drawn, as in Python, and with `clip_stats`
  keeps the decimals of every value.
* p values above a raincloud's brackets name their test and that they are not adjusted.
* `hl_heatmap()` and `hl_surface()` write axis numbers with the decimals their step needs, and a small grid by its own
  values; the two numbers at a surface's corner no longer overlap.
* Donuts with many small segments take a key when their leader lines would tangle; `labels = "outside"` keeps the
  lines, which no longer cross. Forest plots over many powers of ten label every second or third; long arm names
  stand above their numbers at risk instead of taking the curve's room.
* A chart without groups shows its key numbers in the panel header, as in Python.
* `hl_rows()` keeps each plot's axis titles and reference labels, hides an upper x axis only where the one below shows
  the same range, and says when it leaves out numbers under an x axis.

## Clearer calls and messages

* Misspelled group names in `order =`, `colors =` and `highlight =` stop or warn and name the groups there are, on every
  chart. A single colour (`colors = "#0a6ddd"`) colours a chart without groups.
* Data in the wrong shape says how to reshape it: several columns, a table, numbers stored as text with decimal
  commas.
* `hl_save()` warns when texts overlap or run off the figure, and when limits cut off values.
* `digits =` sets the decimals of `hl_raincloud()`, `hl_ridgeline()`, `hl_timeseries()` and a study's tables.
* `labs(fill =)`, `guides()`, `theme(legend.position = "none")` and `scale_y_hairline(limits =, breaks =, labels =)`
  are honoured; text sizes in `theme()`, which the frame sets, say so.
* In R Markdown and Quarto a plot is drawn at its own size, with its description as alt text.
* `hl_prisma()` checks reports and included studies separately, as PRISMA 2020 counts them.
* Map labels try finer places before they give up, and a label without a free place is named in a warning.
* The CSV download holds the plotted values unrounded, with the locale's decimal mark, and "(%)" in the heading of
  shares.
* Reports no longer repeat each figure's title below it, show all figures at one text size, and give Markdown images
  the figure's description as alt text. TIFF files without transparency are written as RGB.

## Documentation

* [Which chart for which question](../docs/guide/charts.md) lists every chart with the columns it reads.
* `?hairline` lists the charts by the question they answer.
* The README and colour guide examples run as printed.
* The survival, forest and raincloud examples of the gallery show results computed from their data; they used to carry
  numbers typed by hand that did not match it.

# hairline 0.6.0

Regional maps, an HTML export that reads a whole chart at once and has a layout of its own for phones, a CSV
download under each figure, pooled forest plots, and faster work on large data; with fixes from an audit of both
packages. Three argument names line up across the charts; the old ones keep working until 0.7, with a warning.
Existing calls keep their output, except where noted below (saving to a name that ends in a format, and small-sample
p values).

## Maps

`hl_map()` draws regional maps for medical questions, identical to Python's `hl.map()`
([guide](../docs/guide/map.md)):

* Boundaries: the bundled Natural Earth German states (public domain, about 70 KB; the caption credits
  "Boundaries: Natural Earth."), your own GeoJSON file or parsed list, or an sf object (other file types are read
  with sf when it is installed). Drawing never needs the network.
* Reach rings around a base (`center =`, `rings = c(25, 50, 100)`), drawn geodesically and labelled on a halo; with
  `speed =` (km/h) each ring and route adds its straight-line flight time ("50 km · 14 min").
* Flight routes (`routes =`): great-circle lines from the base to each destination, labelled with distance and time.
* Several bases (`bases =`): with `reach =` (km) and no `by =`, the land any base reaches in one colour (coverage, gaps
  in grey); with `by =` a colour per group or per base (`by = "name"`), each place going to its nearest base
  (catchment areas, competition), cut to the reach or to the regions holding a base. Opaque tints, so areas never
  mix and match their legend.
* Grouped regions (`region_group =`): boundary features coloured by a property, e.g. each district's hospital from a
  road-based routing analysis done outside hairline; the guide shows how with OSRM.
* Driving times: isochrone polygons you supply (`isochrones =`, one feature per time with a `minutes` property),
  nested and shaded light to dark. hairline itself never calls a routing service.
* Charts on locations (`points =`): proportional circles (`value =`), small bars or small donuts per group
  (`group =`, `kind = "bars"` or `"donut"`), each labelled with its name, count and change (`previous =`, "+12%").
  Labels never overlap: each tries eight places around its mark, then leader lines further out, and keeps clear of
  rings and routes where it can; a label no place keeps off them takes the place crossing the fewest, on a
  halo, so the line breaks behind it.
* Azimuthal equidistant projection around the base (or the map's middle): distances from the base are true. A
  scale bar appears when no ring gives the distances.
* Tooltips for rings, routes, isochrones and every mark in the HTML export; alt text names the largest location
  and the rings.

## A layout for phones in the HTML export

* On a screen narrower than 520 px a wide figure shows a second layout, drawn by hairline at 90 mm (108 mm where
  90 would drop a key number or let labels meet): the text stays readable where the whole figure used to shrink.
  Tooltips, highlighting and pinning work in both, and `hl_save()` leaves the plot itself as it was.
* A chart that cannot be drawn narrower (many names side by side, a process with several stages) keeps readable
  text and scrolls sideways, with a faded edge where there is more. Maps keep their one layout: whole at
  the default size, scrolling when wider.
* The file holds both layouts, so it grows by the second drawing; a figure whose SVG is over 2 MB carries the full
  one only. Print always uses the full layout.

## Reading values in the HTML export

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

## Faster on large data

The same figures, files and texts, in a fraction of the time on large data (measured on an Apple M4 Pro):

* The HTML export writes numbers for all tooltips at once and its JSON column by column (jsonlite dispatched per
  value): 100,000 points of a scatter plot in 6.8 s, were 26 s; a Kaplan–Meier curve of 100,000 rows in 6 s, was
  37 s, whose step path had been built point by point.
* `hl_timeseries()` of 100,000 rows draws in 1.3 s, was 6.8 s.
* A drawn chart's long runs of cells are one grob: a 150 × 150 heatmap saves as PNG in 1.4 s, was 5 s, pixel for
  pixel the same.
* The HTML export rounds lines and outlines to 0.01 pt like every other position (they kept 15 digits), which
  makes their pages smaller.

## Deprecations

Each old form still works until hairline 0.7 and gives a warning of class `hairline_deprecation` that names the new
one (once per session, as R repeats a warning on every call).

* `columns =` for the panels per row is now `panel_columns =` on `hl_bars`, `hl_scatter`, `hl_raincloud` and
  `hl_ridgeline`: other charts take `columns =` for data columns (a spread's extra numbers, a correlation's
  variables, a Venn diagram's sets). Giving both is an error.
* `axis_title =` is now `x_title =` on `hl_spread` and `hl_likert`, as on every other chart.
* `hl_spread` and `hl_ridgeline` will write each group's n by default from 0.7, as raincloud, Likert and the dot
  plot do. Until then a call without `show_n =` leaves it out and says so; `show_n = FALSE` keeps today's figure. A
  spread whose `stats` hold `"n"` looks the same either way and does not warn. Bars keep it off: their labels are
  the counts.
* `colors =` stays: every chart takes a mapping of names to colours, and a ramp's name where the groups are ordered
  or the chart draws a scale.

## Fixes

* The README, `?hl_install_font`, `?hl_save` and the warning say when a PDF needs the bundled font installed (macOS
  without XQuartz, and Windows), where the files go and how to remove them. Installing it takes effect after a
  restart of R: `hl_install_font()` now says so, and so does the warning once the font is installed (it repeated the
  advice to install it).
* Drawing no longer fails in the first R session after the installed font was deleted on macOS, which lists it a moment
  longer.
* `hl_ridgeline()` and `hl_raincloud()` hand out colours in the groups' own order (as given, or as the data has
  them), not in the order a sort draws them: a diagnosis keeps its colour however its ridges are sorted, in every
  figure of the same data.
* `hl_correlation()` keeps cells that hold their values: in a short panel (a single column) the cells shrank to the
  panel's height, and the values ran into each other. The figure now grows to the cells instead.
* `hl_forest()` writes the weights in whole percent when every one is whole at one decimal: 31 %, not 31.0 %.
* `hl_process()`: a labelled flow between two lanes of a stage keeps its label off the lane rule; the upper lane
  makes room for it.
* Bar value labels sit a fixed distance in pt past the bar end, as in Python: R set them off by a share of the
  label's own width and height, so a long number stood further from its bar (horizontal bars, 3.8 pt for "68%")
  and a column's label sat 2.5 pt lower than Python's. The same holds for a cohort profile's shares and the
  raincloud's comparison labels.
* X tick labels hang from the tick pad by their line, as in Python, not by their glyphs: they sat 1.4 pt higher.
* Sankey: a middle column's label takes the place around its node that covers the least of the links (above or
  below it, centred or ending at either edge), and keeps its surface halo only where a link runs behind the text.
  The halo cut white notches into the links beside the label.
* Donut and chord: a label pushed past its segment's height (labels spread apart near the top or bottom) keeps its
  leader off the ring: the leader runs out at the segment's height and turns beyond the ring. It crossed the
  neighbouring segment.
* Plots composed with `hl_rows()` (and a cohort profile's tiles) keep room for their panels' y labels to stand
  apart, as a single plot and the Python figure do: their panels could be squeezed a point below it.
* `hl_profile()`: a histogram's count axis ends at the round tick above its tallest bar; it stopped 5 % above it, so a
  bar of 73 rose past ticks of 0 to 60.
* `hl_spread(discrete = TRUE)` counts its axis in whole steps: a rating from 1 to 10 no longer reads 0.0, 2.5, 5.0.
* An HTML report takes its language from its first figure, for its `lang` and its default title ("Bericht"); it
  took the session's, so a German report written in an English session was marked English.
* `hl_save()` without `formats =` writes the format the name ends in: `hl_save(plot, "fig.png")` writes
  `fig.png` alone, no longer a PDF beside it. A name without a format still writes PDF and PNG; `formats =`
  given always wins.
* `hl_dotplot()` leaves out rows without an estimate or limit and names them in the caption ("Not shown (no
  value): B, C."), where one such row stopped the chart; `order =` and `highlight =` may still name them.
* The Wilcoxon rank-sum test is exact for two groups of fewer than 50 values each, with or without ties, and so
  is the Hodges–Lehmann interval, as `wilcox.test()` computes them in R 4.6, on every supported R version; a larger
  group keeps the normal approximation with tie and continuity correction. **p values of small samples change**:
  3 against 4 fully separated values read p = 0.057 (was 0.052), 2 against 2 p = 0.33 (was 0.25). This reaches
  `hl_compare()`, `compare =` on spread, dot plot, raincloud and ridgeline, and raincloud's `comparisons =`.
* `hl_bars(facet = )`: a panel may lack a category the others have. Years and other numbered categories are
  ordered over all panels, so a group without 2023 was refused for an `order` nobody gave ("order names '2023',
  which is not a group"); a given `order` may now name a category one panel lacks, and one that leaves a panel
  empty says so.
* Empty data is named instead of crashed on: `hl_likert()` without a rating, `hl_lanes()`, `hl_levels()` and
  `hl_swimlanes()` without a row read "no values to draw"; `hl_swimlanes()` names a row without a name.
* Errors name the chart that was called: a dot plot's rows no longer report as "forest", a waffle's or
  partition's as "donut"; "a arcs diagram" reads "arcs draws flows between different groups".
* A misspelt colour in `colors =` is named with its group, and `hl_timeseries(partial = )` names a key that is not
  an x value.
* HTML export: a label holding `<!--<script` no longer swallows the page's script (no tooltip worked, without an
  error); the targets are written with `<` escaped.
* HTML export: points under a "Linear fit" header are named by the figure's title in their tooltip, not
  "Linear fit: 2.6, 1.9".
* `hl_compare()` writes "Median (IQR)" and the test's name in the session's locale, in its text and `values$test`.
* `hl_study()` refuses data that is not a data frame or has two columns of one name (the first was used silently).
* `hl_profile(by = )`: "1 with no arm is in Overall only", no longer "without a arm".
* `hl_save(background = )`: a colour and `"transparent"` take effect; the frame drew its own surface over both. In
  the HTML export the page, the veil over the other series and the tooltip take that background.
* HTML export: the page names the language the plot was made in, not the session's at the time of saving; two
  series without a name highlight together, as in Python.
* Whole numbers from 1e15 (ids stored as numbers) stay apart as group labels and ids; they shared 15 digits.
* Egger's test is undefined on a fit that is perfect but for float noise, as in Python (it read "p < 0.001").

## Pooling in forest plots

* `hl_forest(pooled = "fixed")` and `pooled = "random"` pool the studies by inverse variance from their 95 %
  intervals (log scale for ratios), the random-effects tau² by REML as `metafor::rma()` estimates it, and agree
  with it to 1e-8. The squares take the model's weights unless `weight =` is given, and the caption starts with
  the heterogeneity in the locale ("Heterogeneity: I² = 31%, τ² = 0.025, p = 0.22": Higgins' I² and the p of
  Cochran's Q) unless `heterogeneity =` is. A pooled row computed elsewhere is still given as before.
* A `metafor::rma()` fit writes its heterogeneity in the same words and the session's locale.

## Easier calls

* `hl_compare()` warns when more than a fifth of a table's expected counts are below 5 (Cochran's rule), where the
  chi-squared test it reports is unreliable; a 2 × 2 table already took Fisher's exact test.
* `hl_venn(table)` takes every column as a set and `hl_risk_of_bias(table, "study")` every other column as a domain;
  `columns =` and `domains =` still pick them.

## Tooltips for keyboard, touch and screen readers

* The arrow keys step through a focused series value by value, Home and End jump to its ends, Escape puts the tip
  away; before, the keyboard reached the first value only. A focused series shows a focus ring.
* The tip is announced to screen readers as it changes, stays inside the figure at its edges and stays up after a
  finger lifts, until the next touch elsewhere.
* **Download data (CSV)** under every HTML figure with tooltips: the values its tooltips show, a row per tooltip
  with its series and the axis titles as column names (bars: the category and the value), in the figure's number
  format and locale (semicolons where the comma is the decimal mark). A chart without axes writes each tooltip's
  text. The file is named after the title; a cell a spreadsheet would run as a formula is quoted. The link is left
  out in print. `hl_save(..., download = FALSE)` and `hl_report_write(report, path, download = FALSE)` leave it
  out, for a page that should show the figure alone.
* A click on a series or a legend entry holds it in view, with the value clicked: the tip can then be read,
  selected and copied. The next click on it, a click beside the marks or Escape lets go; Enter and the space bar
  do the same from the keyboard.
* The legend's entries take the keyboard's focus and highlight their series; the drawing's own texts (every tick
  label) are left out of the accessibility tree, which reads the figure's description and the series' values; a
  table's column headings are marked as such.
* Moving along one series moves its tip without drawing the series again (a scatter of thousands of points drew
  them on every pointer move).

# hairline 0.5.0

Everything hairline writes itself follows the session's locale: a German session reads German titles,
labels, study tables and test names. The English texts are unchanged; existing calls keep working.

## Every text in the session's locale

A German session (`hl_use(locale = "de")`) now reads German in everything hairline writes itself, not only in the
numbers, month names and alt text:

* Default titles join names in the locale ("Liegedauer nach Station und Arm", "Wert im Zeitverlauf",
  "Überleben nach Arm"); the count of rows without `value =` is "Anzahl"; a folded slice is "Übrige".
* Chart labels: Kaplan–Meier ("Zeit", "Median", "Log-Rank", "nicht erreicht", "Anzahl unter Risiko"), forest
  ("Studie", "Gewicht", "Gepoolt"), funnel ("Standardfehler", "Schätzer"), scatter ("Lineare Anpassung",
  "Steigung"), time series ("Rohwerte", "Gleitender Mittelwert (7)", "Mittelwert des Zeitraums"), risk of bias
  ("Geringes Risiko", "Einige Bedenken", "Hohes Risiko", "Gesamt") and every PRISMA box and phase.
* Study results: `hl_describe()`, `hl_distribution()`, `hl_compare()`, `hl_survival()`, `hl_effects()`,
  `hl_over_time()` and `hl_profile()` write their titles, table headings, sentences and test names in the locale
  ("Merkmal", "Gruppe", "Ereignisse", "Wilcoxon-Rangsummentest", "1 ohne Wert wurde ausgelassen"); `TRUE`/`FALSE`
  read "Ja"/"Nein"; the default unit is "Personen"; labels keep their capitals inside a German sentence. Printing
  a study and every error and warning stay English.
* Export: the HTML page and report name their language (`<html lang="de">`); tooltips and alt text write dates as
  "31.01.2025" and join two values with a semicolon where the comma is the decimal mark; an undefined test reads
  "p nicht definiert".
* `hl_kaplan_meier(x_title =, endpoint =)`, `hl_forest()`'s `study_heading` and `weight_heading` and
  `hl_timeseries(raw_label =)` default to `NULL` (the locale's word); `hl_risk_of_bias(overall = TRUE)` names the
  overall row in the locale.

The English texts are unchanged.

## Fixes

* `hl_profile()`: one row without a group reads "1 without a sex is in Overall only", no longer "are".

# hairline 0.4.0

New charts beyond 0.3.0: waffle, scatter in hexagons, heatmap with marginal bars, process in swimlanes and
3D surfaces. Figures describe their data in alt text, link across a report and carry tooltips on every chart
in the HTML export. Existing calls keep working.

## Process in swimlanes

* `hl_process()` draws a procedure in swimlanes: one lane per role, steps left to right in stages (`stage =`, or one
  stage after the latest step handing on), flows from step to step with rounded corners, labelled where they leave
  (`label =`). `status =` outlines a step or flow in the accent when it is new ("highlight") and dashes it when
  it is absent or open ("tentative"); `note =` numbers a step on its corner and lists the note below the lanes;
  `section =` stacks versions of the process (before, after) on the same lanes and stages. A flow never crosses
  another step: one that would is an error naming both steps. In the HTML export each step names its lane and
  note. New gallery figure `process`.

## Heatmap with marginal bars

* `hl_heatmap(margins = "mean")` puts each column's mean of `z` in a grey bar above the grid and each row's in a bar
  to its right, the largest of each written at its end; `margins = "sum"` draws their sums, for counts. The bars
  add to the figure's height rather than shrink the cells. In the HTML export a row's bar lights up with its cells
  and each bar names its value ("Week 3: Mean 72%"). New gallery figure `heatmap_margins`.

## Scatter in hexagons

* `hl_scatter(density = TRUE)` counts the points in hexagons instead of drawing them, each coloured by its count in
  the bins of the ramp `colors` and keyed in the legend row ("Points per hexagon"), with the linear fit and its
  numbers on top: for clouds too dense to read point by point. A number (`density = 30`) sets the hexagons across
  the x range; facets share one lattice and one colour scale. In the HTML export each hexagon names its count. Its
  alt text adds the most points one hexagon holds ("Scatter plot with hexagonal bins. Linear fit: n = 2,400, r =
  0.86, slope 0.49. Most points in one hexagon: 117."). New gallery figure `scatter_density`.

## Waffle chart

* `hl_waffle()` shows shares of a whole as 100 cells, one per percent, filled row by row from the top left, with
  each slice's name and share in a key beside the grid. It takes the data of a one-ring `hl_donut()` (`label`,
  `value`, `colors`, `order`; more than seven slices fold into "Other"). Cells round by the largest remainder, so
  they add up to 100; in a narrow figure the grid gives way to the key. Its alt text names the largest and smallest
  slice ("Waffle chart. Largest: Home (55%); smallest: Died (3%)."). New gallery figure `waffle_discharge`.

## Figures that describe their data

* A chart writes what its data shows into its alt text, in the plot's locale: the kind of chart and what stands
  out. `hl_bars()` names the highest and lowest bar as their labels write them ("Bar chart. Highest: Ward (30);
  lowest: ICU (12)."; ties named together, a stack by its total); `hl_heatmap()` and `hl_surface()` name the grid
  point where the value is highest and lowest ("3D surface. Highest at Hour 12, Week 3 (85%); …");
  `hl_timeseries()` says where each series' line starts, ends and is highest ("Line chart. ICU: from 41
  (2025-01-01) to 52 (2025-12-01), highest 55 (2025-08-01)."), the line being the rolling mean (or the `summary =`
  centre) and not the raw values under it, four series at most and then how many more; `hl_spread()`,
  `hl_raincloud()` and `hl_ridgeline()` name the groups whose centre is highest and lowest ("Interval plot. Highest
  median: ER (5.4); lowest: ICU (2.4)."), the centre they draw (the mean where `summary =` centres on it) written as
  their numbers write it. A facet's rows are named as the captions name them ("2025 · ICU").
  `hl_kaplan_meier()` gives each group's median as its panel header writes it, or where the curve stays above half
  the share still without the event at its last time, and the log-rank p where it shows one ("Kaplan–Meier curve.
  Median: ICU 9.0; Ward not reached (64% at 24). Log-rank: p = 0.038."); `hl_forest()` gives the pooled
  estimate with its interval, then the highest and lowest estimate ("Forest plot. Pooled: 0.82 [0.70; 0.96].
  Highest: Lee 2021 (1.20); lowest: Smith 2019 (0.55)."); `hl_dotplot()` names its highest and lowest row in its
  digits ("Dot plot. Highest: Medical (13.00%); lowest: Cardiac (6.00%)."), with `summary =` the centre it draws;
  `hl_scatter()` gives each panel's linear fit as its header writes it ("Scatter plot. Linear fit: n = 144,
  r = 0.64, slope 0.23."), or with `fit = NULL` how many points it draws; `hl_donut()` gives the total its centre
  writes and the largest and smallest slice of the inner ring ("Donut chart. Total: 700 patients. Largest: Home
  (59%); smallest: Died (3%)."); `hl_likert()` names the items with the highest and lowest share on the high side of
  the split ("Likert chart. Highest share at 4–5: Staffing (75%); lowest: Food (15%)."); `hl_sankey()` gives its
  total and the largest flow at each step ("Sankey diagram. Total: 270. Largest flow per step: ER → ICU (100);
  ICU → Home (130)."); `hl_chord()` the largest exchange and the groups with the highest and lowest total;
  `hl_venn()` each set's size and how many are in all of them ("Venn diagram. Sets: Diabetes (120), Obesity (90).
  In both: 40."); `hl_correlation()` names the pairs with the highest and lowest correlation; `hl_funnel()` gives
  its studies, the pooled estimate and Egger's test as its header writes them ("Funnel plot. 14 studies; pooled
  estimate 0.80, Egger's test p = 0.018."); `hl_prisma()` the records at each stage ("PRISMA flow diagram. 1,325
  records identified, 1,020 screened, 110 reports assessed, 18 studies included."); `hl_risk_of_bias()` the
  overall row and the domains most often judged high ("Risk-of-bias summary. Overall: 2 low, 7 some concerns,
  3 high. Most often high: Randomisation (2)."); `hl_arcs()` the largest link ("Arc diagram. Largest link: Ward →
  Rehabilitation (61)."); `hl_swimlanes()` how many intervals in how many rows, from the earliest start to the
  latest end, and the longest interval as its tooltip names it; `hl_partition()` names the largest and smallest
  part of its top level as `hl_donut()` does; `hl_lanes()` gives its rows and its highest cell as the cell's tooltip
  writes it ("Lane chart. 6 rows; highest at Bed 3, 10:00–10:30 (95%)."); `hl_table()` its rows and columns and the
  columns' names, the HTML table carrying the cells. Every chart but the palette swatches describes its data.
* `hl_prisma()` no longer reads `excluded_reasons` as the excluded records when `excluded` is left out.
* The alt text (title, subtitle and description) is the description of every saved file (PDF Subject, PNG and TIFF
  description, SVG `<desc>`), the HTML figure's label for screen readers and the host manifest's `alt`.
* `hl_description(plot)` reads the sentence; `hl_description(plot) <- text` writes your own, and `NULL` leaves it
  out.

## Figures linked across a report

* `hl_report_write(report, "….html")` draws the figures as interactive SVG, as `hl_save(formats = "html")` does,
  instead of PNG images: tooltips, highlighting and turnable surfaces work in the report too (this needs
  svglite). The fonts, styles and scripts are embedded once for the page, not once per figure. Markdown keeps PNG
  images at `dpi`.
* Figures on one page answer each other: pointing at a group (or its legend entry) in one figure highlights the
  group of the same name and colour in every other, the rest fading as in the figure itself. hairline keeps a
  group's colour across charts, so name and colour together are the same group. This holds in a report and on any
  page that holds several figures from `hl_save(formats = "html")`.

## 3D surfaces

* `hl_surface(data, x, y, z)`: one value over two numeric axes (time of day by week, dose by age) as a 3D surface
  from a fixed viewpoint (`elevation =`, `azimuth =`), its height binned into the steps of a ramp (`colors =`) and
  keyed in the legend row; `gradient = TRUE` blends each cell's colour along the ramp instead, the key showing the
  ramp at each tick. Drawn as flat vector shapes, so PDF and SVG stay sharp; ticks sit on the edges nearest
  the reader, titles clear of them. A pair without a row leaves a gap in the surface.
* In the HTML export the reader turns the surface by dragging or with the arrow keys (Home or a double click
  returns to the printed view), and the pointer reads the nearest grid point. The file stays one offline page.
* `hl_heatmap(data, x, y, z)`: the same grid as one cell per pair, in the same bands or gradient and key; a row
  highlights as one series in HTML. `hl_surface(heatmap = TRUE)` draws it beside the surface (saved at the double
  size by default): the surface shows the shape, the heatmap the values, and in HTML pointing at either marks the
  same grid point in both.

## The cohort at a glance, and results that show and save

* `hl_profile(study, dates =, by =)`: one tile per variable. A histogram for each number on round bins (5 years,
  5 kg, 1 day), its median as an ink line, "Median (IQR)" in the header; the share of each level for each category;
  and for each column of `dates` (dates or ISO date text) patients per month, quarter or year. Missing values are
  named beside the variable ("9 missing"). The table is Table 1 of the whole cohort, whatever its groups.
* `by =` splits every tile into the same groups, in the session's colours, named once in the legend row; rows
  without a group are a grey "Missing". The table gets a column per group before Overall.
* Tooltips name the bin, level or period, and the group.
* In R Markdown and Quarto a chunk that ends with a study result shows its figure, sentence and table; printed in an
  interactive session, a result also draws its figure.
* `hl_save(result, name)` writes a result's figure and its table as `name.csv`.

## Other measures beside spread rows

* `hl_spread(columns =)` writes other measures of each group beside its numbers, not drawn: a column, several, or
  `c(column = "label")`. Each shows the centre and interval named in `stats` (`stats = c("mean", "iqr")` writes
  "61.4 (53-73)"); the caption says which. A group without values writes a dash.
* With written columns, every number column beside the plot (Median, IQR, n, the written ones, the difference and
  p) is named once under its values, on the axis title's line, and the rows hold values alone. Without them nothing
  changes; under each row, on a narrow figure, every number keeps its label.

## A brand short of chart colours says how to add them

* When a chart has more groups than the brand has slots, the error now says where slots come from: the brand's
  `defaults.hairline.categorical`, or failing that `color.primary`, `secondary` and `tertiary`. Colours named under
  `color.palette` are not slots until listed there, so a brand that names five colours but sets only `primary` has
  one slot. The advice to fold categories into "Other" stays for hairline's own palettes, where it fits.
* "1 slot", not "1 slots".

## Tooltips on every chart

* `hl_raincloud()`: each group's box reads its n, every measure of `summary =` and `stats =`, and with `compare =`
  its difference [95% CI] and p, as the numbers under the groups; each point reads its value ("Surgical: 12.3").
  Hovering a group keeps its density, marks and points in colour, in every `facet` panel; values cut by `clip` and
  groups below `min_n` have no tooltip.
* `hl_ridgeline()`: each ridge reads its n, its centres and the `stats =` and `compare =` numbers beside it, at its
  median line (or its peak); hovering it keeps it in colour, in every panel.
* `hl_describe()`: each overview row reads its median, IQR, range and n. The other study figures were already covered
  by the charts they draw.
* `hl_prisma()`: each box reads its label and count, the exclusion box its reasons one under another; the box text
  stays in view.
* Tooltips can hold several lines. A test runs every gallery figure and fails when one exports a series without a
  tooltip, or when a chart has no gallery figure.

## Reference in the legend

* `reference_legend = TRUE` on `hl_bars()`, `hl_spread()`, `hl_dotplot()`, `hl_raincloud()`, `hl_ridgeline()`,
  `hl_scatter()`, `hl_timeseries()` and `hl_kaplan_meier()` names the labelled reference in the legend row, as a
  dashed entry, instead of at its line. One labelled reference at most: two dashed entries look alike.

## Host contract version 2

* A host context of version 2 gives the document's `column_width_mm` and `page_width_mm`: a plot of size
  `"single"` takes the column, every other size the page, instead of one host width overriding `size`. The manifest
  names each figure's `"span"` (`"column"` or `"page"`). `width_mm` stays the fallback, so version-1 hosts work as
  before. A column too narrow for a chart is refused by its layout errors; the text never shrinks.

## Narrow columns

* `hl_dotplot()`, `hl_forest()` and every chart drawn to its content grow for a caption, title or legend that wraps
  to many lines in a narrow column, never below the least panel height.
* The value axes of `hl_dotplot()`, `hl_forest()`, `hl_spread()` and `hl_likert()` thin their ticks to the plot's
  width, as the other axes do: "-0.50" and "-0.25" no longer meet on a narrow plot.
* `hl_correlation()` wraps the names to the width that leaves the largest cells when the usual wrap would push the
  matrix past the figure's edge, and says so plainly when no wrap fits.
* `hl_ridgeline()`: a mean diamond on a flat bottom ridge no longer reaches below the panel; the plot grows instead.
* The hard cases include every chart in a 75.7 mm column (a journal PDF column), drawn through the host hand-off.

## Fixes

* Values beside horizontal bars side by side (`hl_bars(by = ..., horizontal = TRUE)`) no longer run into each
  other: the plot grows until each bar is as tall as its value, as the category labels already keep their rows
  apart.
* On the base `pdf()` and `postscript()` devices outside a UTF-8 session (the C locale), minus signs and en dashes
  are drawn as hyphens: these devices cannot convert them there, and the examples stopped under
  `R CMD check --as-cran`. Every other device, and a UTF-8 session, draws the text as written.
* A reference's `legend_label` (`hl_reference()`) joins the legend row also when the chart sets its own legend
  (`hl_raincloud(summary = ...)`) or shows none.

# hairline 0.3.0

What two real reports needed beyond 0.2.1: a quality report on a perioperative drug and the
staffing of a surgical unit over the day. The same options as the Python package, under the same names, and every
gallery figure agrees with Python within 1 pt (`tools/parity.py`). Then two rules for every chart: nothing overlaps,
and the same measures (`summary =`, `stats =`) on every distribution chart, with differences between groups as
numbers beside them (`compare =` and `numbers =`). Existing calls keep working; a figure whose texts or marks
collided now lays out without the collision (see "Nothing overlaps" below).

## For reports

* `hl_bars(facet =, scales =, columns =)`: one panel per facet value, each with its own value axis or one shared
  axis, the facet's total in its panel header. `top =` and `other =` keep the largest categories per panel and fold
  the rest into one bar.
* `partial =` on `hl_bars()` and `hl_timeseries()`: incomplete periods are drawn lighter and named in the caption,
  in the locale ("Unvollständig, heller: 2021 (2 Monate)").
* `show_n =` on `hl_bars()`, `hl_spread()` and `hl_ridgeline()`, `n =` on `hl_dotplot()`: the n after the label or
  in the numbers column, formatted in the locale; colours and `order` keep keying on the bare group.
* `min_n =` on `hl_spread()`, `hl_ridgeline()` and `hl_raincloud()`, `clip =` (a quantile or `c(low, high)`) and
  `clip_stats =` on those and `hl_scatter()`: groups and values left out are counted in the caption.
* `normalize =` on `hl_bars()`: shares from counts, the n of each category kept in its label.
* `color_by =` on every chart with groups: groups coloured by a coarser column, which the legend lists and the
  palette check counts. `dimension =` and `hl_scope()` keep the categories of one dimension off the slots another
  dimension holds, with an error naming both when the palette is full.
* `hl_spread(stats = c("levels", ...), discrete = TRUE)`: the most frequent values with their shares, and quantiles
  on the data's own levels, each level written as given (12.5 mg, 50 mg). `hl_spread()` and `hl_describe()` warn
  when a median falls between two levels that each hold more than 20 % of the values.
* `hl_table()`: any data frame in hairline's typography, numbers in the locale, wrapped headings, indents kept,
  `bold_rows =` and `footnotes =`; `hl_save()` writes it as PDF, PNG, SVG and as a real HTML `<table>`.
* `hl_report()`, `hl_report_add()` and `hl_report_write()`: figures and tables numbered in the locale, in one
  self-contained Markdown or HTML file.

## Over the time of day

* `hl_lanes()`, `hl_levels()` and `hl_swimlanes()`, with `days =` (weekdays, weekends, dates), `hours =` and
  `spans =`.
* `hl_rows()` stacks plots as the panel rows of one figure: rows sized by `heights =`, one time axis shared and
  labelled at the bottom (`sharex =`), one legend row and caption. It is the R counterpart of the Python
  `figure(heights=, sharex=)` with charts drawn `into=` it.
* `hl_legend_ramp()` draws a binned colour key with hairline outlines in the legend row, after the series items. The
  lanes, levels and the correlation heatmap add it themselves; `hl_correlation()` now shows its key this way, as
  Python does.
* Quantiles of whole people (`hl_levels()`, `hl_spread(discrete = TRUE)`) use quantile type 1: the 0.9 quantile of
  daily peaks is the count that is enough on at least 9 of 10 days.

## Surveys

* `hl_likert()`: diverging bars for rating scales. The levels are binned so their colours can be told apart (a
  ten-point scale reads 1-2, 3-5 | 6-8, 9-10; `bins =` names others), a middle level is centred on the split,
  `reverse =` recodes and marks negatively worded items, `group =` draws sections, median, IQR and n stand beside
  each row, and the binned key sits in the legend row.
* `hl_spread(section =, panel_letters =, mean =, sort = "median")`: rows in lettered blocks under their names, the
  mean as an open diamond beside the median, rows ordered by median.
* `hl_bars(respondents =)`: multiple-choice answers as shares of the panel's respondents, with a caption note that
  several answers were possible. `context =` draws categories in the context grey, `header = "n"` gives each facet
  its n, `show_n = "column"` writes each bar's n in a column right of the panel, and `inside = "name"` writes each
  stacked segment's name and value inside it, in greys by position.
* `hl_legend_ramp(labels =)` names the steps of a binned key; `hl_legend()` takes a `"diamond"` (open marker) item.

## One design across charts

* Category and row names are set in ink in every chart, as spread, forest and Likert rows already were; numbers on
  the axes (years and lane numbers included) stay faint. Bar, ridgeline, raincloud and study panels change.
* Binned keys (`hl_legend_ramp()`, the correlation heatmap, `hl_likert()`, `hl_lanes()`, `hl_levels()`) start at the
  left edge after the series items, as every other legend does, instead of sitting at the right.
* Interval headings follow the locale: "Effect [95% CI]" in English, "Effekt [95 %-KI]" in German, on `hl_forest()`,
  `hl_dotplot()` and `hl_effects()`.
* `hl_levels(by = ...)` shades its panels in greys unless `colors =` is given, as its binned key already was: the panel
  names say whose levels they are, and the hues stay free for the places drawn beside them.
* `colors = "blues"` (any ramp name) on any chart gives ordered groups the steps of one ramp, light to dark.
* `hl_dotplot(percent = TRUE)` draws shares as percent; `hl_arcs(key_title =)` names the width key, which now has a
  title by default.

## Options every chart shares

* One module (`chart_options.R`) applies the options every chart shares, so each works the same wherever it appears;
  `docs/guide/options.md` shows which chart has which.
* `reference =` (0.9, several values, or `c(Target = 0.9)`) on `hl_bars()`, `hl_spread()`, `hl_dotplot()`,
  `hl_raincloud()`, `hl_ridgeline()`, `hl_scatter()`, `hl_timeseries()` and `hl_kaplan_meier()`: dashed lines on the
  value axis, labelled at their end, or above the rows on charts drawn as rows. `hl_dotplot(reference =)` now draws
  this line instead of a plain null line.
* `highlight =` on the same charts keeps the named groups in colour and greys the others, legend included; on bars it
  now reaches bar series, and a highlighted group keeps the colour it has without the highlight.
* `key_title =` titles the legend row on every chart with a legend; `x_title =` and `y_title =` on every chart with
  axes (`x_title` is the same as `axis_title` on `hl_spread()` and `hl_likert()`).
* `min_n =` on `hl_bars()`, `hl_scatter()`, `hl_likert()` and `hl_dotplot()` (with `n =`); `sort =` ("median", "mean",
  "n") on `hl_raincloud()` and `hl_ridgeline()`; `percent =` on `hl_raincloud()`, `hl_ridgeline()` and `hl_scatter()`;
  `clip =` on `hl_timeseries()`; `show_n = FALSE` on `hl_raincloud()`, `hl_dotplot()` (the `n` column then only
  counts for `min_n`) and `hl_likert()` (n left out of the key numbers); `hl_dotplot(order =)`.
* `facet =` on `hl_scatter()`, `hl_raincloud()` and `hl_ridgeline()` (panels on shared axes, each with its own fit or
  comparisons; ridges on one height scale) and on `hl_spread()`, `hl_dotplot()` and `hl_likert()` (a block of rows per value under its name, on one axis; a group
  keeps its colour in every block).
* `hl_ridgeline()` keeps room above the top ridge for the labels of reference lines.
* Three gallery figures in both languages: `scatter_sites`, `spread_years` and `ridgeline_sites`; `dotplot_rates`
  draws a benchmark.

## Summaries: the same measures on every chart

* `summary =` chooses the marks on `hl_raincloud()`, `hl_spread()`, `hl_ridgeline()`, `hl_dotplot()` and
  `hl_timeseries()` from one vocabulary: `"median"`, `"mean"` (an open diamond), `"iqr"` (a thick bar), `"range"`
  (a thin line), and `"sd"` and `"ci"` (the mean's SD or 95% CI as a slim bar). A summary you give is named in the
  legend; without one, each chart draws what it did before. See `docs/guide/summaries.md`.
* `stats =` writes the same measures as numbers: rows under the groups (raincloud), a column beside the ridges
  (ridgeline), the panel headers (timeseries, now also `"iqr"`, `"sd"`, `"ci"` and `"n"`) and the column of spread
  (now also `"sd"` and `"ci"`). Their labels follow the locale ("Spannweite", "95 %-KI").
* `hl_dotplot(summary = c("mean", "ci"))` takes one row per value and draws one row per label, with its n.
  `hl_timeseries(summary = c("median", "iqr"))` draws each x's centre as a line over its interval as a band.
* Legend kinds `"tick"`, `"bar"` and `"slim"` for the marks; the numbers column beside a panel holds several
  measures per row, aligned.
* Numbers under the x axis never meet: `n = 20` shortens to `20` after the label `n`, and a row that still cannot
  stand apart stops the figure with what would fit.

## Comparisons

* `compare =` on `hl_raincloud()`, `hl_spread()`, `hl_ridgeline()` and `hl_dotplot()` (with `summary =`): each
  group's difference from one group or from the group before it (`"adjacent"`), with its 95% CI and p, written beside
  the other numbers, never over the data. The test follows the centre: the Hodges-Lehmann shift and Wilcoxon
  rank-sum test with the median, the difference in means and Welch's t-test with the mean alone. The caption names
  it and, for several comparisons, says that p values are not adjusted.
* `numbers =` on `hl_spread()`, `hl_dotplot()` and `hl_forest()`: `"auto"` (beside the plot while it keeps its
  least width, else under each row, as before), `"right"` (always beside it) or `"below"` (always under each row).
* Messages that stop a figure name the chart that was called: a dot plot's says `dotplot`, not `forest`.

## Nothing overlaps

* `hl_check_layout()` lists what a reader would see collide in a figure: text over text, text off the figure, marks
  outside their plot (it reads the figure's SVG and needs svglite). Every gallery figure and the hard cases in
  `tokens/fixtures/stress.json` are checked on each test run, in both languages; `docs/guide/layout.md` has the
  rules.
* Marks stay inside their plot: data reaching an outer tick widens the axis by the largest mark's half-size.
* The plot grows until no two y labels meet; x axes take fewer ticks where their numbers would meet; names on an x
  axis wrap to their slot, and labels of several lines get their room under the axis.
* Values inside stacked bars show only where the segment holds them.
* Count axes tick at whole numbers; numbered categories (years) keep their order in `hl_bars()`; titles follow bars
  that turn horizontal.
* More groups than colours: `hl_raincloud()`, `hl_spread()`, `hl_ridgeline()` and `hl_chord()` draw them in one
  colour instead of refusing.
* `hl_correlation()` wraps long names and leaves values out of cells too small for them; `hl_arcs()` grows the figure
  for tall labels instead of refusing.

## Fixes

* Bar value labels are no longer cut off at the panel's top edge when they reach past the last break, as in Python.
* `hl_kaplan_meier()` draws its censor ticks as strokes of the token's length and width, as Python does; the "|"
  glyph it used before took its stroke from the font and came out thinner.
* `hl_forest()` with a `metafor::rma` fit no longer carries metafor's attributes into the study table.

# hairline 0.2.1

## Long labels

* Long labels wrap instead of running off the figure, by one rule in every chart: a label keeps one line while the
  chart keeps its minimum size, and otherwise wraps into the room that size leaves. `hl_donut()` and `hl_chord()`
  labels wrap beside a ring of the minimum radius, `hl_venn()` set names beside circles of the minimum radius,
  `hl_risk_of_bias()` domains (and the `overall` row) beside bars of `risk_of_bias.min_plot`, `hl_sankey()`
  labels beside links of `sankey.min_plot` (new tokens), and the `favours` labels of `hl_forest()` between the
  null line and the panel's edge. A value that no longer fits after the last line takes a line of its own.
* A word wider than its room is an error that names the label, the room it needs and the room the figure leaves,
  as the forest and spread layouts do.
* The donut's `total_label` wraps inside the hole, and is refused with the hole's width when a word does not fit.
* Labels taller than the panel grow the figure instead of piling up: a Sankey diagram keeps a line of height per
  node on average and a gap between nodes that holds the tallest label (40 sources at 120 mm lost a node above the
  panel), a nested donut's key starts at the top of the panel and runs on below it (80 children started at
  y = -455 pt), and donut, chord and Venn labels that need more height than the panel make it taller. These charts
  never shrink: at normal widths they keep the size they had.

## Fixes from the 0.2.0 stress test

* Study endpoints with more groups than the palette has colours (nine groups on an eight-slot palette), or a
  categorical variable with more categories than that, return their table, values and text with `figure = NULL`
  and a warning that says why, instead of failing. `hl_describe()`, `hl_compare()`, `hl_distribution()`,
  `hl_survival()` and `hl_over_time()` follow the same rule.
* `hl_survival()`, `hl_kaplan_meier()` and the log-rank test count the number at risk, events and deaths per
  group from sorted times at once instead of rescanning every row at every time: 100,000 rows take a fraction of a
  second instead of about 85 seconds. Results are unchanged and match `survival::survdiff()` and
  `survival::survfit()`.
* Saving a chart with many points checks each distinct colour for the light-slot treatment once instead of once
  per point: a Kaplan–Meier figure of 100,000 rows saves about five times faster.
* Values too small to show within six decimals keep two significant digits: a median near 1e-9 reads
  0.0000000012 in tables, texts, spread key numbers, tooltips and axis labels, not 0.000000. Float noise is snapped
  away relative to the value, so values near 1e-11 keep their digits too.
* `hl_save()` refuses a figure whose frame cannot be laid out with an error of class `hairline_layout_error`, as the
  Python package raises `HairlineLayoutError`, instead of saving the plot without the hairline frame. Drawing
  through ggplot2 itself (printing, `ggsave()`, a viewer window that can still be resized) keeps the fallback and
  its warning.
* Brand files follow one rule for the shape of every section hairline reads: `color`, `color.palette`,
  `typography`, `defaults.hairline`, its `colors`, `groups`, `sizes` and `outputs`, and `meta` are mappings; a list
  (`typography.fonts`, `categorical`, a group's members) may be written as its single value
  (`categorical: harbor`); each font entry is a mapping. Anything else is an error naming the file, the key and
  what it holds, instead of "$ operator is invalid for atomic vectors" or a list taken as a palette. A key given
  twice reads "key 'harbor' is given twice".
* `hl_save()` refuses a dpi below 20, at which text is smaller than a pixel.
* A bar whose values are all missing draws no bar, no value label and no tooltip, instead of a bar labelled 0.
  For sorting and percent totals it counts as zero, as before.
* Study texts count one row in the singular: "1 participant", "1 row repeats an id", "1 value is infinite",
  "1 variable". `hl_study(unit = ...)` takes a plural noun, whose singular drops a final s, or a singular and plural
  pair such as `c("mouse", "mice")`.
* `hl_use(output = ...)` refuses an unknown export type with `brand = FALSE` too.
## Narrow figures (one column of a two-column page)

* Plots with axes keep their plot room: when the title, legend, panel headers, axis or table would squeeze the
  panels below `spacing.min_plot_height` (8 x the base size, for all panel rows together, each row at least
  `min_panel_height`), `hl_save()` (and `hl_layout_report()`, host hand-off, HTML) makes the figure taller instead
  of failing with "figure too small". `hl_scatter(by =)` and `hl_timeseries()` at 75 mm (`width_mm` from a host
  context) used to fail. Figures with room to spare keep their size (the gallery is unchanged). It replaces the
  Kaplan–Meier-only rule and the `survival.min_plot` token. A chart can ask for more room
  (`plot@meta$hairline_min_plot`): `hl_raincloud()` does, by its bracket levels, and the study overview asks for
  less (`study.overview_min_row` per group row), as its strip is sized from its rows. A plot printed to a device of
  fixed size keeps that size; "figure too small" then names the height that fits: "make it at least 52 mm tall
  (hl_save(height_mm = 52))".
* `hl_timeseries()` plots are saved at the `"double"` size (174 mm) by default, as in the Python package, where
  they were 120 mm wide: `hl_save()`, `hl_layout_report()` and the host hand-off take `size = NULL`, the plot's own
  size (`"onehalf"` for every other plot).
* `hl_bars()` lies down when its category names, or the values over its bars, are too wide for upright bars at
  the figure's width (`bars.label_space` x the base size between neighbours), not only by label count and length:
  seven or eight department names collided at 85 mm, and eight already did at 120 mm. The new `size` argument
  names the size the bars are laid out for (the host's column, else the preset's width), as `size=` does in
  Python, and becomes the plot's own size for `hl_save()`.
* `hl_raincloud()` comparison brackets keep room for their p labels: a short plot grows until every bracket level
  is taller than its label, instead of stacking the labels into the brackets above.
* `hl_scatter()` draws points at the axis limits whole (`coord_cartesian(clip = "off")`); limits end on a break,
  so the panel edge cut them in half.
* Numbers from 10^9 on are written in one short-scale unit per axis and per bar chart (`1.25 tn`, `0.8 tn`;
  German `Bio.`, `Mrd.`), with the tick step's decimals on axes and `numbers.compact_digits` on bars, instead of
  thirteen digits that ran past the bars and the figure. Tooltips keep the full number.

# hairline 0.2.0

* Study results carry `numbers`: the unrounded quantities their table, values and text are formatted from. Per
  group n and the median and quartiles, mean and SD, range, or counts and shares; for a test its method,
  statistic, degrees of freedom where defined and p (`NA` when undefined); for survival n, events, medians and
  the log-rank test; for effects the estimates, intervals, scale (ratio or difference) and, for `lm`, `glm` and
  `coxph` models, the reference level of each treatment-coded factor.
* Every study result counts the rows it analysed and those left out because the variable, group or date was
  missing, overall and per group, and its text says so when rows were left out: "82 of 100 patients; 18 without
  a value were left out." `hl_describe()` names the variables with missing values; rows without a group are
  counted in Overall only, and the text says how many.
* With `id =`, `hl_describe()`, `hl_compare()` and `hl_distribution()` refuse a variable with more than one row
  per id instead of counting repeated measurements as separate patients; the error names the id column and the
  most rows per id, and points to one row per id or to `hl_over_time()`.
* Rows in groups that `order =` leaves out are counted (`other_groups`) and named in the text, so the analysed
  count is exact when `order` selects groups.

## Fixes from a second external review

* `hl_study(order = ...)` refuses a group named twice, which analysed the same rows as two samples
  (Kruskal–Wallis on three samples instead of the rank-sum test on two).
* A variable named like the column the endpoints add for the group (`.group`) no longer breaks `hl_compare()` and
  `hl_distribution()`; the internal name never collides with a data column.
* A group called "Overall" keeps its own column in `hl_describe()`; the aggregate is then "Overall (all)".
* A group column without a single value, or an `order` that names none of its groups, is a study error that the
  endpoints name. `hl_compare()` and `hl_over_time()` refuse a variable with no value in any group.
* `stats = character()` is refused with a clear message.
* `scale_y_hairline()` and `scale_x_hairline()` take `digits`, the decimals of the values a reader looks up in
  interactive output. A power of 89.6 % no longer shows as 90 % beside a 90 % target. Without `digits`
  tooltips follow the shared digits rule as before; axis labels are unchanged.

## Fixes from a stress test

* Numbers keep their exact value at any size: 1,000,000,000 no longer prints as 1,000,000,001, and 1,234.499999
  rounds to 1,234. The float tolerance no longer grows with the number.
* Nested donuts and partitions match children by their whole path, so a label repeated under two parents
  ("Other", "Shared") no longer counts its children twice.
* `hl_kaplan_meier(order = ...)` and `hl_survival()` test only the groups they draw; a group left out of `order`
  is no longer part of the log-rank p. Groups without a single event draw without a test instead of failing.
* Study endpoints read factor columns by their labels: follow-up `factor(c("10", "20"))` is 10 and 20, not the
  level codes 1 and 2.
* `hl_save()` writes every format before it replaces anything: a failed format, or a folder in the way, leaves
  existing files as they were, and a failed move is an error rather than a warning.
* `hl_effects(digits = )` reaches the forest plot as well as the table.
* `hl_over_time()` refuses date text with trailing characters and keeps clock times (2025-01-01 10:00) instead
  of cutting them to the date.
* Rolling means skip missing values inside the window, as in the Python package, and refuse windows below 1.
* Bar sums leave missing values out, as in the Python package; percent bars refuse a category that totals zero.
* The forest plot and dot plot refuse a table that leaves no room for the intervals, instead of drawing the axis
  backwards; the error names the room needed.
* A data column named `Count` stays a column when rows are counted (the count becomes `Rows`).
* HTML embeds the font the plot was drawn with: the installed files of a custom font, the bundled files only for
  Hairline Sans. Tooltips keep the locale the plot was made in.
* TIFF files carry the figure's title and description, as the other formats do.
* `hl_raincloud()` leaves missing values out and draws one group with `comparisons = "all"`.
* Clear errors for inputs without a defined result: PRISMA counts that are negative or fractional, standard
  errors of zero or less, an interval with only one end, repeated risk-of-bias judgements, a linear fit without
  two x values, a constant column in a correlation, missing follow-up times. Rank tests on all-equal values read
  "p not defined".

## Fixes from a second stress test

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
* Factor levels set the group order in every chart. Scatter fits cover the groups drawn.
* Ridgelines show a group too small or uniform for a density as spikes. Egger's test needs three studies with
  different standard errors and reads "p not defined" otherwise.
* Dates in study data are left out of tables (follow them with `hl_over_time()`). Unknown columns, empty studies and
  unknown types are named.
* Saving checks sizes and resolution, reads formats in any case and each once.
* Date tooltips keep the data's time zone and show the clock time for intraday data.
* Figures fitted to their content keep the room for labels turned upright.
* ISO times with a zone (2025-01-01T10:00Z, +01:00) are read; `hl_timeseries()` reads ISO date text as dates. The
  period mean ignores missing values. `hl_study(types = c(...))` works with a named vector.
* `hl_save()` and `hl_layout_report()` refuse sizes and resolutions of zero or less, which crashed R in ragg.
  `hl_use()` refuses sizes of zero or less and empty palettes. `hl_format_number()` formats one number.
* Models with aliased terms leave those out with a warning; a Kaplan–Meier fit without intervals draws its curves.

## Fixes from a third review

* `lm` models in the forest plot keep their own Student-t intervals (as `confint()`); glm and coxph keep their
  Wald intervals.
* A group named twice in `order` is refused instead of entering the analysis twice.
* `hl_timeseries()` keeps data columns named `.mean`, `.group`, `.x` or `.y` as they are.
* Labels holding a carriage return no longer merge with other labels.
* Negative bars keep their sign in HTML tooltips and have proper hover targets; interactive lines break where the
  static line breaks.
* A survfit with delayed entry draws without a number-at-risk table, with a warning: it keeps no entry times, so
  the counts between its times are unknown.
* `hl_save()` names its temporary files so they never meet existing ones.
* Tooltips show seconds when the times have them; impossible zone offsets (+99:99) are refused.

## Fixes from a fourth review

* A group left out of `order` no longer adds its categories to a comparison's table: they changed the
  chi-squared test's degrees of freedom and p-value although none of the group's rows were analysed.
* A 2 x 2 table with an expected count below 5 is tested with Fisher's exact test instead of chi-squared.
* With `id =` set, every endpoint that counts patients (`hl_describe()`, `hl_compare()`, `hl_distribution()`,
  `hl_survival()`) refuses an id with more than one row, wherever its values are missing.
* The rank-sum p keeps far tails in either order of the groups; `wilcox.test()` returned 0 for one order.
* The SD of a single value is undefined and reads "–" (it read 0.0).
* `hl_compare()` keeps a decimal for quartiles of small whole numbers, as `hl_distribution()` does.
* `$values` of `hl_compare()`, `hl_distribution()` and `hl_survival()` holds the group summaries under
  `groups`, beside `test` and `p`, so a group named "test" or "p" no longer collides with them.
* The README installs the package from GitHub (it is not on CRAN yet); the version is now 0.1.0.9000.

## Fixes from the pre-release stress test

* A host context file that is missing or broken no longer breaks every `hl_save()` ("$ operator is invalid for
  atomic vectors"): the warning said "continuing without it", and now it does.
* Charts that fit their height to their content measure on a device whose resolution drops for very large
  figures, so its buffer stays small; it grew with the square of the width (a 100 m width filled the machine).
* A PNG or TIFF beyond 600 megapixels (about an A0 poster at 600 dpi; token `export$max_megapixels`) is refused
  before its buffer is allocated, with the size and dpi that asked for it.
* An `hl_use()` call that fails (a base size of 0, an unknown palette) no longer comes back with every new host
  context: its arguments are kept for re-applying only once they have been applied. Every later plot in the
  session failed with the first call's error.
* A host context whose `width_mm`, `base_size` or `dpi` is not a number above zero warns once and leaves that
  value out.

* The bundled font is registered when the package loads: without `hl_use()`, plots were measured and drawn in a
  system font (Helvetica on macOS) and their layout differed from the Python package's.
* A host context is applied without stopping anything: a `locale` like "de-DE" is read as "de", one hairline
  lacks ("fr") warns and is left out (it stopped `library(hairline)`); a style that cannot be applied (a broken
  `_brand.yml`) warns instead of failing to load; a context file that holds a JSON array, a `figure_dir` or
  `design` of the wrong kind warn and are left out. The first plot after a new context already has its style,
  and a damaged `hairline-figures.json` is replaced with a warning instead of failing every save.
* `hl_use(background = ...)` refuses a value that is no colour; a brand's `base_size` must be a number above
  zero; `hl_save()` checks the size preset first ("unknown size") and refuses an empty name. Brand errors about a
  value YAML read as empty (an unquoted `#hex` is a comment) say "null" instead of having no message.
* Infinite values are refused with the column and row in every chart that reads numbers (`hl_donut()`,
  `hl_partition()`, `hl_sankey()`, `hl_chord()`, `hl_arcs()`, `hl_correlation()`, `hl_kaplan_meier()`,
  `hl_spread()`, `hl_scatter()`, `hl_bars()`, `hl_timeseries()`, PRISMA counts, `hl_spread()` marks). Text in a
  number column of `hl_bars()`, `hl_timeseries()`, `hl_scatter()` or `hl_correlation()` gets the "needs numbers"
  message.
* Clear messages instead of internal errors for empty data (`hl_donut()`, `hl_partition()`, `hl_bars()`), an
  empty `order` (now: no order), `hl_kaplan_meier()` without time and event columns, `hl_risk_of_bias()` without
  domain and judgement columns, `hl_swatches(character())`, `hl_funnel(pooled = NaN)` and standard errors so
  large that a ratio funnel passes 1e±10, `hl_spread()` marks for groups that are not drawn, a statistic named
  twice or fractional `digits`, timeseries events that are not dates on a date or time axis (a POSIXct axis
  failed on every event), and `hl_bars(percent = TRUE)` with negative values.
* `hl_bars()` and `hl_scatter()` without `by` draw no legend swatch (an empty one took a legend row, and made a
  scatter at 75 mm too small to draw).
* Labels that leave a panel less than 2 x the base size (token `spacing$min_panel_width`) are refused, "figure
  too narrow". `hl_dotplot()` and `hl_forest()` keep their row pitch and the figure grows to hold every row.
* Study: `order` without `group` is refused; numeric `order` values name groups as text; values of a numeric
  variable that are no numbers or infinite are study errors; infinite follow-up times are refused;
  `hl_compare()` keeps a factor's level order (it sorted the levels alphabetically); `hl_distribution()` draws
  the groups that have values; `hl_effects()` refuses a term named twice; a variable named twice is refused
  (it failed with "factor level is duplicated"). Numeric levels read the same in both languages (1e-04 reads
  0.0001, -0 reads 0). Titles and sentences use the group's label and keep acronyms ("Median PFS").

## Fixes for narrow figures and installed fonts

* `hl_forest()` and `hl_dotplot()` fit one column of a two-column page (75 mm): when the columns beside the intervals
  (effect, weight, extra columns) would leave the plot less than `forest$min_plot`, they move to a line under each
  study, aligned in columns under a two-line heading, as `hl_spread()` does with its numbers. A 5-study forest failed
  at 75 and 85 mm; one too narrow even for that is refused with the room it needs.
* `hl_kaplan_meier()` grows the figure when its frame (title, legend, header, axis, number-at-risk table) would leave
  the curves less than 8 x the base size high (token `survival$min_plot`): at 75 and 85 mm the curves had -7 and
  13 pt and the figure failed. Wider figures keep their size.
* `hl_spread()` keeps its plot on a narrow figure. The key numbers sit beside the plot while it keeps at least
  8 × the base size (token `spread$min_plot`, as the forest plot has); on a narrower figure, such as one column of
  a two-column page (75 mm), they move to a line under each row, so no statistic is dropped. The plot had shrunk
  to nothing and its axis ran backwards, the tick labels piled on one another. A figure too narrow even for that
  is refused with the room it needs. Rows keep their pitch and the figure grows to hold them, instead of rows
  squeezed into the default height; `stats = character()` draws the plot to the right edge instead of failing.
* Text is measured and drawn in a weight the font has: a requested weight resolves to the nearest face of the
  family, as browsers match fonts (600 of a family with 400 and 700 is 700), as the Python package does. HTML
  output embeds the faces actually drawn.

# hairline 0.1.0

* First release.
* One frame for titles, legends, panels and captions around any ggplot (`theme_hairline()`), with the
  type scale, spacing and line widths of the shared design tokens.
* Nineteen charts, from bars and time series to Kaplan-Meier, forest, Sankey and PRISMA diagrams.
* `hl_study()` with endpoints for cohort description, group comparison, effects, survival and change over
  time; each returns a figure, a table, values and a sentence.
* Brands in the 'brand.yml' format, entity colours pinned to names, colour-vision checked palettes, light
  and dark schemes.
* `hl_save()` for PDF, PNG, TIFF, SVG and interactive HTML; files are named by the figure and carry no
  timestamps.
* Output matches the 'hairline' Python package.
