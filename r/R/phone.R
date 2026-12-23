# The figure laid out again for a phone, carried by the HTML export beside the full one: the same chart at a width
# where its text keeps a readable size, instead of the whole figure shrunk. Mirrors Python's phone.py.

# How many texts collide or leave the figure at this size, and what it warns of (key numbers dropped).
layout_problems <- function(plot, size_mm) {
  warned <- character()
  findings <- withCallingHandlers(drawn_findings(plot, size_mm), warning = function(condition) {
    warned <<- c(warned, conditionMessage(condition))
    invokeRestart("muffleWarning")
  })
  list(findings = length(findings), warned = unique(warned))
}

# The narrowest of the phone widths (tokens `phone$widths_mm`, per pt of the base size) at which the plot lays out as
# cleanly as at `size_mm`, with its height there; NULL for a figure that is narrow already, places its labels for its
# own size (a map) or fits none of them. As Python's phone_size_mm().
phone_size_mm <- function(plot, size_mm) {
  settings <- plot@meta$hairline_settings %||% hl_settings()
  widths <- unlist(hl_tokens()$phone$widths_mm) * settings$base_size
  if (isTRUE(plot@meta$hairline_keeps_layout) || size_mm[1] <= widths[length(widths)]) return(NULL)
  now <- layout_problems(plot, size_mm)
  for (width in widths) {
    # A width the chart refuses (names that no longer fit) is no error here: the full layout is already drawn.
    size <- tryCatch({
      fitted <- suppressWarnings(fitted_size_mm(plot, c(width, size_mm[2])))
      found <- layout_problems(plot, fitted)
      if (found$findings <= now$findings && all(found$warned %in% now$warned)) fitted
    }, error = function(error) NULL)
    if (!is.null(size)) return(size)
  }
  NULL
}
