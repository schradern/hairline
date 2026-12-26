#' @section Charts, by the question they answer:
#' * How often, or how much: [hl_bars()]; parts of a whole: [hl_donut()], [hl_waffle()], [hl_partition()]; answers on a
#'   rating scale: [hl_likert()].
#' * How values spread: [hl_raincloud()] for a few groups, [hl_spread()] for many, [hl_ridgeline()] for ordered ones;
#'   estimates with intervals: [hl_dotplot()].
#' * How measures go together: [hl_scatter()], [hl_correlation()], [hl_heatmap()], [hl_surface()].
#' * Over time: [hl_timeseries()], [hl_levels()], [hl_lanes()], [hl_swimlanes()].
#' * Survival and evidence: [hl_kaplan_meier()], [hl_forest()], [hl_funnel()], [hl_risk_of_bias()], [hl_prisma()].
#' * Flows and overlaps: [hl_sankey()], [hl_chord()], [hl_arcs()], [hl_process()], [hl_venn()].
#' * Places: [hl_map()]. Numbers to look up: [hl_table()].
#'
#' Not sure? [hl_study()] describes a data set and draws a fitting chart for each column.
#'
#' @section Around every chart:
#' [hl_use()] sets the language, size and colours, [hl_save()] writes the files, [hl_rows()] stacks charts,
#' [hl_report()] collects them, and [hl_check_layout()] finds texts that collide. `?hairline_colours` covers colour.
#'
#' @keywords internal
"_PACKAGE"

hairline_state <- new.env(parent = emptyenv())

#' Shared design tokens
#'
#' Returns the design tokens shared by the R and Python packages (type and
#' spacing scales, line widths, neutral colours, palettes, size presets).
#'
#' @return A named list.
#' @keywords internal
hl_tokens <- function() {
  if (is.null(hairline_state$tokens)) {
    path <- system.file("tokens", "hairline.json", package = "hairline")
    if (!nzchar(path)) {
      stop("hairline: bundled tokens missing in inst/tokens/hairline.json; reinstall the package", call. = FALSE)
    }
    hairline_state$tokens <- jsonlite::read_json(path, simplifyVector = TRUE)
  }
  hairline_state$tokens
}
