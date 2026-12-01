# R code is ASCII with \u escapes, as portable packages need: every string is then marked UTF-8 and keeps its
# characters in any locale, where a literal en dash would be re-read as native bytes outside UTF-8.

test_that("the package's R code is ASCII", {
  folder <- test_path("..", "..", "R")
  skip_if_not(dir.exists(folder), "package sources are not next to the tests")
  offending <- unlist(lapply(list.files(folder, "\\.R$", full.names = TRUE), function(path) {
    lines <- readLines(path, encoding = "UTF-8", warn = FALSE)
    code <- !grepl("^\\s*#", lines)
    found <- which(code & grepl("[^\\x01-\\x7f]", lines, perl = TRUE))
    if (length(found)) paste0(basename(path), ":", found) else character()
  }))
  expect_equal(offending, character())
})


# Every text hairline writes itself follows the session's locale: titles, labels, keys, tooltips, study results and
# the HTML export. A German session reads German throughout; the English texts are the same as before. As the Python
# package's tests/test_locale.py.

locale_trial <- function() {
  set.seed(3)
  rows <- lapply(c(A = 10, B = 16), function(scale) {
    data.frame(months = round(stats::rexp(60, 1 / scale), 1), died = as.integer(stats::runif(60) < 0.75))
  })
  data <- rbind(cbind(arm = "A", rows$A), cbind(arm = "B", rows$B))
  data$treated <- data$arm == "A"
  data
}

test_that("default titles join names in the locale", {
  on.exit(hl_use(brand = FALSE))
  hl_use(brand = FALSE, locale = "de")
  data <- data.frame(ward = c("ICU", "ICU", "Ward"), arm = c("A", "B", "A"), length_of_stay = c(3, 5, 2))
  expect_equal(hl_bars(data, "ward", "length_of_stay", by = "arm")$labels$title, "Length of stay nach ward und arm")
  expect_equal(hl_bars(data, "ward")$labels$title, "Anzahl nach ward")
  dated <- data.frame(day = as.Date("2025-01-01") + 0:9, value = 0:9)
  expect_equal(hl_timeseries(dated, "day", "value")$labels$title, "Value im Zeitverlauf")
  expect_equal(hl_prisma(list(identified = 10, screened = 10, included = 2))$labels$title, "Studienauswahl")
})

test_that("survival labels its header in the locale", {
  on.exit(hl_use(brand = FALSE))
  hl_use(brand = FALSE, locale = "de")
  plot <- hl_kaplan_meier(locale_trial(), "months", "died", by = "arm")
  expect_equal(plot$labels$title, "Überleben nach arm")
  header <- plot@meta$hairline_headers[[1]]
  expect_equal(names(header$stats), c("Median", "Log-Rank"))
  expect_match(header$stats[["Median"]], " vs. ", fixed = TRUE)
})

test_that("chart keys and tooltips are in the locale", {
  on.exit(hl_use(brand = FALSE))
  hl_use(brand = FALSE, locale = "de")
  rob <- data.frame(study = c("S1", "S1", "S2", "S2"), domain = c("D1", "D2", "D1", "D2"),
                    judgement = c("low", "high", "some", "low"))
  plot <- hl_risk_of_bias(rob, "study", "domain", "judgement")
  expect_equal(vapply(plot@meta$hairline_legend, `[[`, "", "label"),
               c("Geringes Risiko", "Einige Bedenken", "Hohes Risiko"))
  expect_equal(plot$labels$title, "Verzerrungsrisiko")
  dated <- data.frame(day = as.Date("2025-01-01") + 0:9, value = (0:9) / 2)
  tips <- unlist(lapply(interactive_targets(hl_timeseries(dated, "day", "value", window = 3))$series,
                        function(series) vapply(series$tips, `[[`, "", "text")))
  expect_true(any(grepl("01.01.2025; 0", tips, fixed = TRUE)))
})

test_that("study results are German in a German session", {
  on.exit(hl_use(brand = FALSE))
  hl_use(brand = FALSE, locale = "de")
  study <- suppressWarnings(hl_study(locale_trial(), group = "arm", time = "months", event = "died",
                                     variables = "treated", labels = c(arm = "Arm")))
  described <- hl_describe(study)
  expect_equal(names(described$table), c("Merkmal", "A", "B", "Gesamt"))
  expect_true("Ja" %in% trimws(described$table[[1]]))
  expect_match(described$text, "^120 Personen: 60 in A und 60 in B\\.")
  survival <- hl_survival(study)
  expect_equal(names(survival$table), c("Gruppe", "n", "Ereignisse", "Median"))
  expect_equal(survival$values$test, "Log-Rank")
  expect_match(survival$text, "^Median Months:")
})

test_that("the export names the page language and undefined tests", {
  on.exit(hl_use(brand = FALSE))
  hl_use(brand = FALSE, locale = "de")
  expect_equal(format_p(NaN), "p nicht definiert")
  expect_match(html_page("Titel", "<p></p>", locale = "de"), '^<!doctype html>\n<html lang="de">')
})

test_that("English texts stay as they were", {
  hl_use(brand = FALSE)
  data <- data.frame(ward = c("ICU", "Ward"), arm = c("A", "B"), length_of_stay = c(3, 2))
  expect_equal(hl_bars(data, "ward", "length_of_stay", by = "arm")$labels$title, "Length of stay by ward and arm")
  plot <- hl_kaplan_meier(locale_trial(), "months", "died", by = "arm")
  expect_equal(plot$labels$title, "Survival by arm")
  expect_equal(names(plot@meta$hairline_headers[[1]]$stats), c("Median", "Log-rank"))
  expect_equal(format_p(NaN), "p not defined")
})
