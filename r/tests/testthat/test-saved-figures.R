# Saving: warnings about what a file would get wrong, and files that hold what was asked for.
counts <- data.frame(ward = c("A", "B", "C"), n = c(3, 5, 9))
points <- data.frame(x = 0:3, y = c(10, 30, 20, 90))
saved <- function(plot, name, ..., dpi = 72) hl_save(plot, file.path(tempdir(), name), ..., dpi = dpi)

test_that("hl_save() names texts that collide", {
  crossed <- ggplot2::ggplot(data.frame(x = 0:1, y = 0:1), ggplot2::aes(x, y)) + ggplot2::geom_line() +
    ggplot2::annotate("text", 0.5, 0.5, label = "First text") +
    ggplot2::annotate("text", 0.5, 0.5, label = "Second text") + ggplot2::labs(title = "Collide") + theme_hairline()
  warned <- caught(saved(crossed, "collide", formats = "png"))$warned
  expect_length(warned, 1)
  expect_match(warned, "in collide.png, 'First text' and 'Second text' overlap", fixed = TRUE)
  expect_length(caught(saved(hl_bars(counts, "ward", "n"), "clean", formats = "png"))$warned, 0)
})

# The number of colour channels a TIFF names in its header (tag 277).
tiff_channels <- function(path) {
  bytes <- readBin(path, "raw", file.size(path))
  number <- function(at, size) {
    readBin(bytes[at + seq_len(size)], "integer", size = size, signed = size == 4,
            endian = if (rawToChar(bytes[1:2]) == "II") "little" else "big")
  }
  start <- number(4, 4)
  entries <- start + 2 + 12 * (seq_len(number(start, 2)) - 1)
  number(entries[vapply(entries, number, integer(1), size = 2) == 277] + 8, 2)
}

test_that("a TIFF is opaque unless the figure is transparent", {
  plot <- hl_bars(counts, "ward", "n")
  expect_equal(tiff_channels(saved(plot, "opaque", formats = "tiff")), 3)
  expect_equal(tiff_channels(saved(plot, "clear", formats = "tiff", background = "transparent")), 4)
})

test_that("a study result saves like a figure", {
  study <- caught(hl_study(data.frame(arm = rep(c("Iron", "Placebo"), each = 6), days = 0:11), group = "arm"))$result
  paths <- saved(hl_describe(study), "table", formats = "png")
  expect_true("table.png" %in% basename(paths) && all(file.exists(paths)))
})

test_that("limits, breaks and labels set by the reader are kept", {
  texts <- drawn_texts(hl_scatter(points, "x", "y") +
                         scale_x_hairline(breaks = c(0, 1.5, 3), labels = c("pre", "mid", "post")))
  expect_true(all(c("pre", "mid", "post") %in% texts))
  drawn <- caught(drawn_texts(hl_scatter(points, "x", "y") + scale_y_hairline(limits = c(0, 200))))
  expect_true(all(c("0", "200") %in% drawn$result))
})

test_that("a legend can be turned off", {
  data <- data.frame(ward = c("x", "x", "y", "y"), part = c("Alpha", "Beta", "Alpha", "Beta"), n = c(4, 6, 3, 5))
  plot <- hl_bars(data, "ward", "n", by = "part")
  expect_true("Alpha" %in% drawn_texts(plot))
  expect_false("Alpha" %in% drawn_texts(plot + ggplot2::theme(legend.position = "none")))
})

test_that("the download holds the plotted numbers unrounded", {
  data <- data.frame(ward = c("A", "B"), change = c(-12.54321, 1200.25))
  path <- hl_save(hl_bars(data, "ward", "change"), withr::local_tempfile(fileext = ".html"))
  page <- paste(readLines(path, warn = FALSE), collapse = "")
  expect_match(page, "-12.54321", fixed = TRUE)
  expect_match(page, "1200.25", fixed = TRUE)
})

test_that("a report keeps one text size and no doubled titles", {
  report <- hl_report("Quality")
  report <- hl_report_add(report, hl_bars(counts, "ward", "n", title = "Stays"))
  report <- hl_report_add(report, hl_bars(counts, "ward", "n", title = "Stays"), "One column.")
  report <- hl_report_add(report, hl_table(counts, "Counts"))
  page <- report_html(report)
  expect_match(page, "<figcaption><b>Figure 1.</b></figcaption>", fixed = TRUE)
  expect_match(page, "<b>Figure 2.</b> One column.", fixed = TRUE)
  expect_match(page, "<b>Table 1.</b> Counts", fixed = TRUE)
  expect_match(page, "max-width:", fixed = TRUE)
  expect_match(report_markdown(report), "![Figure 1. Stays. Bar chart. Highest: C (9); lowest: A (3).]", fixed = TRUE)
})

test_that("a colour key wraps instead of running off", {
  names <- sprintf("Reason number %d with a long name", 1:6)
  data <- data.frame(ward = rep(c("A", "B"), 6), reason = rep(names, each = 2), n = 1:12)
  plot <- hl_bars(data, "ward", "n", by = "reason", stacked = TRUE)
  expect_length(hl_check_layout(plot), 0)
  expect_true(all(names %in% drawn_texts(plot)))
})

test_that("long arm names leave the curve its room", {
  arms <- c("Standard care with usual physiotherapy", "Early mobilisation protocol, twice daily")
  data <- data.frame(months = rep(1:10, 2), died = rep(1:0, 10), arm = rep(arms, each = 10))
  plot <- hl_kaplan_meier(data, "months", "died", by = "arm")
  expect_length(hl_check_layout(plot, size = "single"), 0)
})

test_that("many small segments move to a key", {
  data <- data.frame(route = c("Home", "Rehabilitation facility", "Nursing home", "Other hospital", "Died",
                               "Left against medical advice", "Unknown"), n = c(800, 120, 90, 60, 30, 3, 1))
  for (size in c("single", "double")) {
    plot <- hl_donut(data, "route", "n")
    expect_length(hl_check_layout(plot, size = size), 0)
    texts <- paste(drawn_texts(plot, size = size), collapse = " ")
    expect_true(all(vapply(data$route, grepl, logical(1), x = texts, fixed = TRUE)))
  }
})

test_that("forest over many powers of ten thins its ticks", {
  trials <- data.frame(study = c("a", "b", "c"), estimate = c(0.45, 0.0123, 12.5), low = c(0.2, 0.0004, 1.2),
                       high = c(1.02, 0.4, 130))
  expect_length(hl_check_layout(hl_forest(trials, pooled = "random")), 0)
})

test_that("rows of plots keep their axis titles and say what they leave out", {
  data <- withr::with_seed(4, data.frame(ward = sample(c("ICU", "Ward"), 40, TRUE), age = round(rnorm(40, 60, 12)),
                                         los = round(rexp(40, 0.2), 1)))
  scatter <- hl_scatter(data, "age", "los", x_title = "Age (years)", y_title = "Stay (days)")
  rows <- hl_rows(hl_bars(data, "ward"), scatter, title = "Two charts", height_mm = 170)
  expect_true(all(c("Age (years)", "Stay (days)") %in% drawn_texts(rows)))
  curve <- hl_kaplan_meier(data.frame(t = 1:4, e = c(1, 1, 0, 1)), "t", "e")
  expect_match(caught(hl_rows(curve, hl_bars(counts, "ward", "n")))$warned[1],
               "the numbers under the x axis of plot 1 are left out", fixed = TRUE)
})

test_that("a figure in R Markdown has its own size and its description", {
  skip_if_not_installed("knitr")
  folder <- withr::local_tempdir()
  withr::local_dir(folder)
  writeLines(c("```{r, echo=FALSE}", "hl_bars(data.frame(ward = c('A', 'B'), n = 3:4), 'ward', 'n')", "```"),
             "page.Rmd")
  knitted <- withr::with_options(list(knitr.duplicate.label = "allow"), {
    old <- knitr::opts_knit$get("rmarkdown.pandoc.to")
    on.exit(knitr::opts_knit$set(rmarkdown.pandoc.to = old))
    knitr::opts_knit$set(rmarkdown.pandoc.to = "html")
    knitr::knit("page.Rmd", quiet = TRUE, envir = environment())
  })
  page <- paste(readLines(knitted, warn = FALSE), collapse = "\n")
  expect_match(page, "Highest: B (4)", fixed = TRUE)
  expect_match(page, "hairline-1.png", fixed = TRUE)
})
