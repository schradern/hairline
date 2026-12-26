read_fixture <- function(name) {
  jsonlite::read_json(testthat::test_path("fixtures", name), simplifyVector = FALSE)
}

as_colors <- function(values) vapply(values, identity, character(1))

# Runs `expr` without the warning that this machine's PDF route cannot reach the bundled font (it depends on the
# installation, not on the code under test); every other warning still surfaces.
without_pdf_font_warning <- function(expr) {
  withCallingHandlers(expr, warning = function(warning) {
    if (grepl("this PDF uses a substitute font", conditionMessage(warning), fixed = TRUE)) invokeRestart("muffleWarning")
  })
}

# Evaluates `code` without the warning that a chi-squared table is sparse, which tests on tiny tables expect.
quiet_sparse <- function(code) {
  withCallingHandlers(code, warning = function(warning) {
    if (grepl("expected counts of", conditionMessage(warning), fixed = TRUE)) invokeRestart("muffleWarning")
  })
}

# The notice that spread and ridgeline will write the n by default is expected of the tests that pin today's figures:
# it counts as given already. Tests of the notices themselves start from a fresh session with fresh_deprecations().
hairline_state$deprecations <- c("spread show_n", "ridgeline show_n")

fresh_deprecations <- function(env = parent.frame()) {
  before <- hairline_state$deprecations
  hairline_state$deprecations <- NULL
  withr::defer(hairline_state$deprecations <- before, envir = env)
}

# The call's result and hairline's own warnings, for tests that read them.
caught <- function(code) {
  warned <- character()
  result <- withCallingHandlers(code, warning = function(condition) {
    if (startsWith(conditionMessage(condition), "hairline")) warned <<- c(warned, conditionMessage(condition))
    invokeRestart("muffleWarning")
  })
  list(result = result, warned = warned)
}

caption_of <- function(plot) as.character(plot@labels$caption %||% "")

# Every text a plot writes, read from its SVG.
drawn_texts <- function(plot, size = NULL) {
  path <- withr::local_tempfile(fileext = ".svg")
  suppressWarnings(hl_save(plot, path, size = size))
  svg <- paste(readLines(path, warn = FALSE, encoding = "UTF-8"), collapse = "")
  found <- regmatches(svg, gregexpr("<text[^>]*>[^<]*</text>", svg))[[1]]
  texts <- gsub("<[^>]*>", "", found)
  for (entity in list(c("&lt;", "<"), c("&gt;", ">"), c("&amp;", "&"))) {
    texts <- gsub(entity[1], entity[2], texts, fixed = TRUE)
  }
  texts
}
