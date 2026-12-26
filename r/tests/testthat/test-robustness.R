# Inputs that once changed values, misrepresented data or lost files without an error.

test_that("exact values stay exact", {
  cases <- list(list(500000000, 0, "500,000,000"), list(1e9, 0, "1,000,000,000"), list(1e9, 2, "1,000,000,000.00"),
                list(1e6, 3, "1,000,000.000"), list(1234.499999, 0, "1,234"), list(8.645, 2, "8.65"),
                list(2.5, 0, "3"))
  for (case in cases) expect_equal(hl_format_number(case[[1]], case[[2]], "en"), case[[3]])
})

test_that("a label repeated under two parents counts once", {
  data <- data.frame(one = c("A", "B"), two = c("Shared", "Shared"), three = c("a", "b"), n = c(10, 30))
  rings <- donut_rings(data, NULL, "n", c("one", "two", "three"))
  totals <- vapply(rings, function(ring) sum(vapply(ring, `[[`, numeric(1), "value")), numeric(1))
  expect_equal(totals, c(40, 40, 40))
  expect_equal(vapply(rings[[3]], `[[`, character(1), "name"), c("a", "b"))
})

three_arms <- function() {
  data.frame(time = c(1:20, 2:21, seq_len(20) / 100), event = 1, arm = rep(c("A", "B", "C"), each = 20))
}

test_that("the log-rank test covers only the groups drawn", {
  plot <- hl_kaplan_meier(three_arms(), "time", "event", by = "arm", order = c("A", "B"))
  expect_equal(plot@meta$hairline_headers[[1]]$stats[["Log-rank"]], "p = 0.50")
})

test_that("study survival tests only the groups it reports", {
  study <- suppressWarnings(hl_study(three_arms(), group = "arm", time = "time", event = "event",
                                     order = c("A", "B")))
  result <- hl_survival(study)
  expect_equal(result$table$Group, c("A", "B"))
  expect_equal(result$values$p, "p = 0.50")
})

test_that("all-censored groups draw without a test", {
  data <- data.frame(time = 1:4, event = 0, arm = c("A", "A", "B", "B"))
  expect_true(is.na(logrank_test(data$time, data$event, data$arm)$p))
  plot <- hl_kaplan_meier(data, "time", "event", by = "arm")
  expect_equal(names(plot@meta$hairline_headers[[1]]$stats), "Median")
})

test_that("factor numbers are read by their labels", {
  data <- data.frame(months = factor(c("10", "20", "30")), died = 1, score = factor(c(10, 20, 30)))
  study <- suppressWarnings(hl_study(data, time = "months", event = "died", types = c(score = "numeric")))
  expect_equal(hl_survival(study)$values$groups[["Overall"]], "20.0")
  expect_equal(study_numbers(data$score), c(10, 20, 30))
})

test_that("a failed save keeps the existing files", {
  folder <- withr::local_tempdir()
  existing <- file.path(folder, "figure.png")
  writeBin(charToRaw("old figure"), existing)
  testthat::local_mocked_bindings(write_html = function(...) stop("cannot read a missing value"))
  plot <- ggplot2::ggplot() + ggplot2::labs(title = "T") + theme_hairline()
  expect_error(hl_save(plot, file.path(folder, "figure"), formats = c("png", "html"), dpi = 72), "missing value")
  expect_equal(rawToChar(readBin(existing, "raw", 100)), "old figure")
  expect_equal(list.files(folder, all.files = TRUE, no.. = TRUE), "figure.png")
})

test_that("a folder in the way stops the save before writing", {
  folder <- withr::local_tempdir()
  existing <- file.path(folder, "figure.png")
  writeBin(charToRaw("old figure"), existing)
  dir.create(file.path(folder, "figure.html"))
  plot <- ggplot2::ggplot() + ggplot2::labs(title = "T") + theme_hairline()
  expect_error(hl_save(plot, file.path(folder, "figure"), formats = c("png", "html"), dpi = 72),
               "a folder of that name exists")
  expect_equal(rawToChar(readBin(existing, "raw", 100)), "old figure")
})

test_that("negative segments stack below zero and the total sits past the positive ones", {
  data <- data.frame(unit = "Ward", part = c("a", "b", "c"), change = c(5, -3, 2))
  built <- ggplot2::ggplot_build(hl_bars(data, "unit", "change", by = "part", stacked = TRUE, horizontal = FALSE))
  bars <- built@data[[1]]
  expect_equal(sort(c(bars$ymin, bars$ymax)), c(-3, 0, 0, 5, 5, 7))
  total <- Filter(function(layer) identical(layer$label, "4"), built@data)
  expect_equal(total[[1]]$y, 7)
})

test_that("missing values are left out of bar sums", {
  built <- ggplot2::ggplot_build(hl_bars(data.frame(unit = c("A", "A"), n = c(1, NA)), "unit", "n"))
  expect_equal(built@data[[1]]$y, 1)
})

test_that("percent bars refuse a category without a total", {
  data <- data.frame(unit = c("Ward", "Ward", "ICU"), part = c("a", "b", "a"), n = c(1, 2, 0))
  expect_error(hl_bars(data, "unit", "n", by = "part", stacked = TRUE, percent = TRUE), "'ICU' totals 0")
})

test_that("a count column in the data stays a category", {
  built <- ggplot2::ggplot_build(hl_bars(data.frame(Count = c("A", "A", "B")), "Count"))
  expect_equal(sort(built@data[[1]]$y), c(1, 2))
})

test_that("a long study label is refused rather than reversing the axis", {
  data <- data.frame(study = "Early mobilisation plus physiotherapy versus standard rehabilitation", estimate = 1,
                     low = 0.5, high = 2)
  expect_error(hl_layout_report(hl_forest(data), size = "onehalf"), "forest: the figure leaves [0-9]+ pt for the table")
})

test_that("rolling means skip missing values and refuse invalid windows", {
  expect_equal(rolling_mean(c(1, NA, 3, 4), 2), c(1, 1, 3, 3.5))
  data <- data.frame(day = 1:3, value = c(2, 4, 8))
  for (window in list(0, -1, 1.5)) {
    expect_error(hl_timeseries(data, "day", "value", window = window), "window must be a whole number of 1 or more")
  }
})

test_that("iso dates refuse trailing text and keep clock times", {
  expect_error(study_iso_dates("2025-01-01garbage", "day"), "'2025-01-01garbage', which is not an ISO date")
  times <- study_iso_dates(c("2025-01-01T10:00", "2025-01-01 11:00:00", "2025-01-01 12:00"), "day")
  expect_equal(length(unique(times)), 3)
  expect_equal(study_iso_dates("2025-01-31", "day"), as.Date("2025-01-31"))
})

test_that("effects use the requested digits in the table and the figure", {
  study <- suppressWarnings(hl_study(data.frame(x = 1:3)))
  table <- data.frame(study = "Age", estimate = 1.23456, low = 0.45678, high = 2.34567)
  result <- hl_effects(study, table, digits = 4)
  expect_equal(result$table[[2]], "1.2346 [0.4568; 2.3457]")
  spec <- environment(result$figure@meta$hairline_drawing)$spec
  expect_equal(spec$rows[[1]]$effect_text, "1.2346 [0.4568; 2.3457]")
})

test_that("a one-group raincloud has no pairs to compare", {
  expect_no_error(hl_raincloud(data.frame(group = "A", value = c(1, 2, 3)), "group", "value", comparisons = "all"))
})

test_that("tests on identical samples read 'p not defined'", {
  expect_equal(format_p(rank_sum_p(c(1, 1, 1), c(1, 1, 1))), "p not defined")
  expect_equal(format_p(kruskal_p(list(c(2, 2), c(2, 2), c(2, 2)))), "p not defined")
})

test_that("prisma counts are whole and not negative", {
  for (value in c(-5, 3.4)) {
    expect_error(prisma_spec(list(identified = 10, screened = value, included = 2)),
                 "counts must be whole numbers of 0 or more")
  }
})

test_that("funnel refuses standard errors of zero or less", {
  data <- data.frame(ratio = c(0.8, 1.1, 0.9), se = c(0.2, -0.1, 0.3))
  expect_error(funnel_spec(data, "ratio", "se"), "'se' is -0.1 in row 2")
})

test_that("an interval needs both ends", {
  expect_error(hl_dotplot(data.frame(unit = "A", rate = 1, low = 0.5), "unit", "rate", low = "low"),
               "needs both low and high")
})

test_that("repeated judgements are refused", {
  data <- data.frame(study = c("S1", "S1", "S2"), domain = "D1", judgement = c("low", "low", "high"))
  expect_error(risk_of_bias_spec(data, "study", "domain", "judgement"), "S1 has 2 judgements for D1")
})

test_that("a fit without spread in x and a constant correlation column name their need", {
  expect_error(hl_scatter(data.frame(x = 1, y = 1), "x", "y"), "2 different x values")
  expect_error(correlation_spec(data.frame(a = 1:3, b = 5)), "'b' has the same value in every complete row")
})

test_that("missing follow-up times are refused", {
  expect_error(km_estimate(c(1, NA, 3), c(1, 1, 0)), "must not be missing; row 2")
})

test_that("raincloud leaves missing values out", {
  expect_no_error(ggplot2::ggplot_build(hl_raincloud(data.frame(group = "A", value = c(1, NA, 3)), "group",
                                                     "value")))
})

test_that("tooltips keep the locale the plot was made in", {
  hl_use(brand = FALSE, locale = "de")
  plot <- ggplot2::ggplot(data.frame(x = c(1.1, 2.2), y = c(1.1, 2.2)), ggplot2::aes(x, y)) + ggplot2::geom_line() +
    ggplot2::labs(title = "T") + theme_hairline()
  hl_use(brand = FALSE, locale = "en")
  tips <- vapply(interactive_targets(plot)$series[[1]]$tips, `[[`, character(1), "text")
  expect_match(tips[1], "1,1; 1,1", fixed = TRUE)
})

test_that("html embeds the requested font, not the bundled one", {
  fonts <- systemfonts::system_fonts()
  usable <- fonts[grepl("\\.ttf$", fonts$path, useBytes = TRUE) & fonts$family != hl_tokens()$font$family, ]
  skip_if(nrow(usable) == 0, "no installed TrueType font to embed")
  family <- usable$family[1]
  faces <- font_faces(family)
  expect_match(faces, sprintf("font-family:'%s'", family), fixed = TRUE)
  bundled <- vapply(hl_tokens()$interactive$fonts, function(file) {
    path <- system.file("fonts", file, package = "hairline")
    gsub("\n", "", jsonlite::base64_enc(readBin(path, "raw", file.info(path)$size)))
  }, character(1))
  for (data in bundled) expect_false(grepl(data, faces, fixed = TRUE))
})

tiff_text <- function(path, tag) {
  bytes <- readBin(path, "raw", file.size(path))
  little <- identical(rawToChar(bytes[1:2]), "II")
  start <- tiff_read(bytes, 4, 4, little)
  for (index in seq_len(tiff_read(bytes, start, 2, little)) - 1) {
    at <- start + 2 + index * 12
    if (tiff_read(bytes, at, 2, little) != tag) next
    count <- tiff_read(bytes, at + 4, 4, little)
    from <- if (count <= 4) at + 8 else tiff_read(bytes, at + 8, 4, little)
    return(rawToChar(bytes[from + seq_len(count - 1)]))
  }
  NULL
}

test_that("tiff names its figure", {
  plot <- ggplot2::ggplot() + ggplot2::labs(title = "Überleben", subtitle = "Nach Gruppe") + theme_hairline()
  path <- hl_save(plot, file.path(withr::local_tempdir(), "named"), formats = "tiff", dpi = 72)
  title <- tiff_text(path, 269)
  Encoding(title) <- "UTF-8"
  expect_equal(title, "Überleben")
  description <- tiff_text(path, 270)
  Encoding(description) <- "UTF-8"
  expect_equal(description, "Überleben. Nach Gruppe")
  expect_equal(tiff_read(readBin(path, "raw", 8), 0, 2, TRUE) %in% c(0x4949, 0x4d4d), TRUE)
})

test_that("html export skips missing values", {
  plot <- hl_timeseries(data.frame(day = 1:4, value = c(NA, 2, NA, 4)), "day", "value", window = 1)
  targets <- suppressWarnings(interactive_targets(plot))
  tips <- unlist(lapply(targets$series, function(series) vapply(series$tips, `[[`, character(1), "text")))
  expect_false(any(grepl("NA", tips, fixed = TRUE)))
})

test_that("a median on a flat half is the middle of the flat, as survfit takes it", {
  expect_equal(km_median(km_estimate(1:4, c(1, 1, 1, 1))), 2.5)
  expect_equal(km_median(km_estimate(1:4, c(1, 1, 0, 0))), 2)
})

# Second stress test

test_that("numbers beyond their precision do not round up, and non-finite ones read plainly", {
  expect_equal(hl_format_number(999999999999999.4, 0, "en"), "999,999,999,999,999")
  expect_equal(hl_format_number(1234567.345, 2, "en"), "1,234,567.35")
  expect_equal(hl_format_number(NA), "–")
  expect_equal(hl_format_number(Inf, 0, "de"), "∞")
  expect_error(hl_format_interval(c(1, 2), 0.5, 3), "formats one estimate")
})

test_that("values close together keep a decimal", {
  cases <- list(list(c(11.9, 12.7, 13.3, 14.2), 1), list(c(23.9, 26.4, 29.5, 31.2), 1),
                list(c(134.6, 137.2, 139.9, 141.0), 1), list(c(41.3, 55.2, 62.7, 70.8), 0),
                list(c(60.5, 95.2, 140.1, 181.7), 0), list(12:15, 0), list(12.7, 1),
                list(c(20.0, 25.0, 30.0, 30.5), 1), list(c(20.0, 20.0, 30.0, 30.5), 0),
                list(c(0.35 * 60, 30.0, 45.0), 0),
                # An interquartile range of exactly 10, but for float noise on either side.
                list(c(47.8, 64.7, 50.2, 57.9), 0), list(c(60.9, 40.1, 49.3, 42.9), 0),
                list(c(54.8, 61.7, 63.3, 48, 67.6, 69.6), 0))
  for (case in cases) expect_equal(auto_digits(case[[1]]), case[[2]])
})

test_that("percentages stay whole unless they would round away", {
  shares <- list(c(85.2, 87.9, 91.4), c(99.1, 99.3, 99.4), c(2.1, 3.4, 4.6))
  expect_equal(vapply(shares, auto_digits, numeric(1), coarse = TRUE), c(0, 1, 1))
})

test_that("two medians that differ no longer read the same", {
  data <- data.frame(arm = rep(c("A", "B"), each = 5),
                     haemoglobin = c(11.9, 12.4, 12.7, 13.1, 13.6, 12.6, 13.0, 13.3, 13.8, 14.1))
  medians <- function(digits) {
    vapply(spread_spec(data, "arm", "haemoglobin", digits = digits)$rows, function(row) {
      Filter(function(pair) pair[1] == "Median", row$pairs)[[1]][2]
    }, character(1))
  }
  expect_equal(medians(NULL), c("12.7", "13.3"))
  expect_equal(medians(0), c("13", "13"))
})

test_that("a study and its figures share their decimals", {
  # The third group, which order leaves out, spreads widely; the two compared lie close together.
  data <- data.frame(arm = rep(c("Iron", "Control", "Screened"), c(5, 5, 20)),
                     ferritin = c(31.2, 32.4, 33.9, 35.1, 36.0, 29.3, 30.1, 30.8, 32.2, 33.4,
                                  round(0:19 * 9.7 + 20.3, 1)))
  found <- hl_distribution(hl_study(data, group = "arm", order = c("Iron", "Control")), "ferritin")
  expect_match(found$text, "Iron 33.9", fixed = TRUE)
  expect_match(found$figure@meta$hairline_description, "Iron (33.9)", fixed = TRUE)
})

test_that("a study keeps halves when the group left out has decimals", {
  data <- data.frame(arm = rep(c("A", "B", "Pilot"), each = 4), pain = c(1, 2, 3, 4, 2, 3, 4, 6, 1.5, 2.5, 4.5, 5))
  found <- hl_study(data, group = "arm", order = c("A", "B"))
  expect_match(hl_distribution(found, "pain")$text, "A 2.5 (1.8–3.3) and B 3.5 (2.8–4.5)", fixed = TRUE)
  expect_match(hl_compare(found, "pain")$text, "A 2.5 (1.8–3.3)", fixed = TRUE)
})

arm_values <- function(values = c(12.3, 18.1, 15.6, 40.2, 60.1, 80.4)) {
  data.frame(unit = rep(c("A", "B", "C"), 2), arm = rep(c("Drug", "Placebo"), each = 3), value = values)
}

test_that("bar tooltips and shared facets write the decimals of the labels", {
  tips <- function(plot) vapply(interactive_targets(plot)$series[[1]]$tips, `[[`, "", "text")
  expect_setequal(tips(hl_bars(arm_values(), "unit", "value", by = "arm")),
                  c("Drug: A, 12", "Drug: B, 18", "Drug: C, 16"))
  small <- hl_bars(arm_values(c(0.04, 18.1, 15.6, 40.2, 60.1, 80.4)), "unit", "value", by = "arm")
  expect_true("Drug: A, 0.04" %in% tips(small))
  shared <- hl_bars(arm_values(), "unit", "value", facet = "arm", scales = "shared")
  expect_match(shared@meta$hairline_description, "Drug · A (12)", fixed = TRUE)
  expect_equal(vapply(shared@meta$hairline_headers, function(header) unname(header$stats), ""), c("46", "181"),
               ignore_attr = TRUE)
})

test_that("heatmap margins follow the cells, and whole cells keep finer means", {
  cells <- rbind(c(62.1, 41.3, 88.4), c(57.7, 70.2, 33.9), c(51.6, 79.8, 60.5))
  rows <- function(grid) unlist(heatmap_margin_spec(grid, "mean", FALSE, "heatmap")$texts$rows)
  expect_equal(rows(cells), c("64", "54", "64"))
  expect_equal(rows(floor(cells)), c("63.7", "53.3", "63.3"))
})

test_that("a route is whole kilometres and a round clip stays round", {
  town <- data.frame(name = "Fulda", lon = 9.93, lat = 51.54)
  plot <- hl_map(center = c(9.48, 51.31), center_name = "Kassel", routes = town, speed = 220)
  texts <- unlist(lapply(interactive_targets(plot)$series, function(series) lapply(series$tips, `[[`, "text")))
  expect_true("Kassel – Fulda: 40 km · 11 min" %in% texts)
  values <- c(22.1, 24.9, 26.4, 28.8, 36.2)
  expect_match(clip_caption(values, c(-Inf, 35), c(NA, 35), FALSE, "en"), "^1 value above 35 not drawn")
  expect_match(clip_caption(values, c(-Inf, 33.48), 0.8, FALSE, "en"), "^1 value above 33.5 not drawn")
})

test_that("a dot plot compares within facets", {
  skip_if_not_installed("svglite")
  data <- data.frame(arm = rep(c("A", "B"), 12), site = rep(c("North", "South"), each = 12),
                     value = round(seq(10.2, 14.9, length.out = 24), 1))
  plot <- hl_dotplot(data, "arm", "value", summary = c("mean", "ci"), compare = "A", facet = "site")
  expect_length(hl_check_layout(plot, size = "onehalf"), 0)
})

test_that("a map describes amounts as it labels them", {
  points <- data.frame(name = rep(c("Kassel", "Fulda"), each = 2), lon = rep(c(9.48, 9.68), each = 2),
                       lat = rep(c(51.31, 50.55), each = 2), sent = c(12.4, 15.3, 20.1, 30.3))
  expect_match(hl_map(points = points, name = "name", value = "sent")@meta$hairline_description, "Fulda (50.4)",
               fixed = TRUE)
})

test_that("small or tight values keep their digits, and small whole medians their half", {
  expect_equal(auto_digits(c(0.0004, 0.0003, 0.0005)), 4)
  expect_equal(auto_digits(c(1000.1, 1000.2, 1000.3)), 1)
  median_iqr <- function(values) summary_text(summary_numbers(values, "median_iqr", 0), "median_iqr", 0, whole = TRUE)
  expect_equal(median_iqr(c(1, 2, 3, 4)), "2.5 (1.8–3.3)")
  expect_equal(median_iqr(c(55, 56, 61, 70)), "59 (56–63)")
})

test_that("bar labels keep the data's decimals and order leaves out what it does not name", {
  built <- ggplot2::ggplot_build(hl_bars(data.frame(g = c("A", "B"), v = c(0.25, 0.5)), "g", "v"))
  expect_setequal(unlist(lapply(built@data[-1], `[[`, "label")), c("0.25", "0.50"))
  data <- data.frame(u = rep(c("Ward", "ICU", "ED"), each = 2), n = 1:6)
  bars <- ggplot2::ggplot_build(hl_bars(data, "u", "n", order = "ICU"))@data[[1]]
  expect_equal(bars$y, 7)
  expect_error(hl_bars(data, "u", "n", order = "Theatre"), "order names 'Theatre'")
})

test_that("a missing group label is named", {
  data <- data.frame(arm = c("A", NA, "B"), n = c(30, 10, 60))
  expect_error(hl_bars(data, "arm", "n"), "'arm' is missing in row 2")
  expect_error(hl_donut(data, "arm", "n"), "'arm' is missing in row 2")
  expect_error(hl_raincloud(data, "arm", "n"), "'arm' is missing in row 2")
})

test_that("flows skip missing values, refuse self-flows and combine both directions of an arc", {
  data <- data.frame(s = c("A", "A", "B"), t = c("x", "x", "x"), v = c(5, NA, 3))
  expect_equal(sort(vapply(chord_spec(data, "s", "t", "v")$links, `[[`, numeric(1), "value")), c(3, 5))
  expect_error(chord_spec(data.frame(s = c("A", "A"), t = c("A", "B"), v = c(10, 1)), "s", "t", "v"),
               "flows to itself")
  spec <- arcs_spec(data.frame(s = c("A", "B"), t = c("B", "A"), v = c(2, 3)), "s", "t", "v")
  expect_equal(spec$links[[1]]$pair, "A ↔ B")
  expect_equal(spec$links[[1]]$value, 5)
})

test_that("log-rank follows survdiff where groups have no expected events", {
  expect_true(is.na(logrank_test(1:6, c(0, 0, 0, 0, 1, 0), rep(c("A", "B", "C"), each = 2))$p))
  expect_true(is.na(logrank_test(rep(3, 6), rep(1, 6), rep(c("A", "B", "C"), each = 2))$p))
  expect_equal(logrank_test(1:6, rep(1, 6), letters[1:6])$p, 0.09259092767611, tolerance = 1e-9)
  expect_no_error(hl_kaplan_meier(data.frame(time = 1:3, event = c(1, 1, 0), arm = "A"), "time", "event",
                                  by = "arm"))
})

test_that("forest refuses values it cannot draw and gives small values their digits", {
  rows <- data.frame(study = "S", estimate = 5, low = 0.9, high = 1.6)
  expect_error(hl_forest(rows), "outside its interval")
  expect_error(hl_forest(transform(rows, estimate = NA)), "must be numbers")
  expect_error(hl_forest(transform(rows, estimate = 1), favours = "A"), "favours takes two labels")
  tiny <- data.frame(study = "S", estimate = 0.0004, low = 0.0003, high = 0.0005)
  spec <- forest_spec(tiny, "study", "estimate", "low", "high", ratio = FALSE, colour = "#000000")
  expect_equal(spec$rows[[1]]$effect_text, "0.0004 [0.0003; 0.0005]")
  expect_equal(anyDuplicated(spec$axis$labels), 0L)
})

test_that("egger needs three studies with different errors", {
  expect_true(is.na(egger_p(c(0.1, 0.2), c(0.1, 0.2))))
  expect_true(is.na(egger_p(c(0.1, 0.2, 0.3), c(0.1, 0.1, 0.1))))
})

test_that("scatter fits the points it draws and gives the slope two significant digits", {
  data <- data.frame(x = 0:29, y = (0:29) %% 7, g = rep(c("A", "B", "C"), 10))
  plot <- hl_scatter(data, "x", "y", by = "g", order = c("A", "B"))
  expect_equal(plot@meta$hairline_headers[[1]]$stats[["n"]], "20")
  expect_equal(significant_places(0.000407), 5)
})

test_that("survival medians gain decimals for short times", {
  expect_equal(median_digits(list(km_estimate(c(0.01, 0.02, 0.03, 0.05), c(1, 1, 1, 0)))), 2)
})

test_that("study refuses what it cannot summarise and names unknown columns", {
  data <- data.frame(g = rep(c("a", "b"), 3), x = c(1.5, 2, 3, 4, 5, 6), a = 1:6,
                     day = as.Date("2025-01-01") + 0:5)
  study <- suppressWarnings(hl_study(data, group = "g", types = c(a = "categorical")))
  expect_equal(study$variables, c("x", "a"))
  expect_error(hl_compare(study, "nope"), "'nope' is not a column of the study")
  expect_error(hl_study(data[0, ], group = "g"), "no rows")
  expect_error(suppressWarnings(hl_study(data, types = list(x = "banana"))), "type 'banana'")
})

test_that("iso dates with a zone are read in UTC, and timeseries reads iso text as dates", {
  times <- study_iso_dates(c("2025-01-01T10:00:00Z", "2025-01-01T11:00+01:00"), "x")
  expect_equal(times[1], times[2])
  plot <- hl_timeseries(data.frame(day = c("2025-01-01", "2025-01-02", "2025-01-03"), v = 1:3), "day", "v")
  expect_true(inherits(plot@data$.x, "Date"))
})

test_that("save refuses sizes that would crash the device and reads formats as given", {
  plot <- ggplot2::ggplot() + ggplot2::labs(title = "T") + theme_hairline()
  folder <- withr::local_tempdir()
  expect_error(hl_save(plot, file.path(folder, "a"), formats = "png", width_mm = -5), "width_mm must be a number")
  expect_error(hl_save(plot, file.path(folder, "a"), formats = "png", dpi = 0), "dpi must be a number")
  expect_equal(basename(hl_save(plot, file.path(folder, "b"), formats = c("PNG", "png"), dpi = 72)), "b.png")
  expect_error(hl_use(base_size = 0), "base_size must be a number above zero")
})

test_that("ridgeline shows constant groups and venn leaves missing values out", {
  data <- data.frame(g = rep(c("A", "B"), each = 10), v = c(rep(5, 10), seq(0, 1, length.out = 10)))
  built <- ggplot2::ggplot_build(hl_ridgeline(data, "g", "v"))
  expect_true(any(vapply(built@data, function(layer) "xend" %in% names(layer) && any(layer$x == 5), logical(1))))
  codes <- venn_member_codes(list(A = c(1, 2, NA), B = c(2, NA, NA)))
  expect_equal(length(codes), 2)
})

test_that("a real Other joins the folded Other slice", {
  folded <- fold_other(c(LETTERS[1:7], "Other", "H"), c(9, 8, 7, 6, 5, 4, 3, 100, 1))
  expect_equal(folded$labels, c(LETTERS[1:6], "Other"))
  expect_equal(folded$values[7], 104)
})

test_that("upright arc labels keep their room when the figure fits its height", {
  data <- data.frame(g = c("Intensive care unit of the university hospital", "Ward B"), h = c("z", "w"), v = 1:2)
  plot <- hl_arcs(data, "g", "h", "v")
  height <- fitted_size_mm(plot_for_size(plot, "onehalf"), figure_size_mm("onehalf", NULL, NULL))[2]
  expect_gt(height, 145 / 72 * 25.4)
  expect_no_error(hl_layout_report(plot))
})

# Third review

test_that("a linear model keeps its own t intervals", {
  fit <- lm(y ~ x, data.frame(x = 1:6, y = c(1, 3, 2, 5, 4, 8)))
  table <- forest_from_model(fit, NULL)$table
  expect_equal(c(table$low, table$high), unname(stats::confint(fit)["x", ]))
})

test_that("a group named twice in order is refused", {
  data <- data.frame(g = rep(c("A", "B"), c(3, 4)), v = 1:7)
  expect_error(hl_raincloud(data, "g", "v", order = c("A", "A", "B")), "order names 'A' more than once")
})

test_that("timeseries leaves data columns named like its working columns alone", {
  plot <- hl_timeseries(data.frame(t = 1:4, .mean = c(1, 3, 5, 9)), "t", ".mean", window = 2)
  raw <- ggplot2::ggplot_build(plot)@data[[1]]
  expect_equal(raw$y, c(1, 3, 5, 9))
  plot <- hl_timeseries(data.frame(.group = 1:4, v = c(1, 3, 5, 9)), ".group", "v", window = 1)
  expect_equal(ggplot2::ggplot_build(plot)@data[[1]]$x, 1:4)
})

test_that("labels holding the key separator stay apart", {
  data <- data.frame(a = c("A\rB", "A"), b = c("C", "B\rC"), n = c(2, 3))
  expect_equal(nrow(donut_totals(data, c("a", "b"), "n")), 2)
})

test_that("negative bars keep their sign and a proper target", {
  plot <- hl_bars(data.frame(g = c("A", "B"), v = c(-3, 2)), "g", "v", sort = "given", horizontal = FALSE)
  series <- interactive_targets(plot)$series[[1]]
  expect_true(all(vapply(series$marks, function(mark) mark$rect[3] > 0 && mark$rect[4] > 0, logical(1))))
  texts <- vapply(series$tips, `[[`, character(1), "text")
  expect_equal(sub(".*, ", "", texts), c("−3", "2"))
})

test_that("interactive lines break where the static line breaks", {
  plot <- hl_timeseries(data.frame(x = 1:5, y = c(1, 2, NA, 4, 5)), "x", "y", window = 1, raw = FALSE)
  targets <- suppressWarnings(interactive_targets(plot))
  expect_length(targets$series[[1]]$marks, 2)
})

test_that("a save leaves unrelated hidden files alone", {
  folder <- withr::local_tempdir()
  for (name in c(".f.png.backup", ".f.png.partial")) writeLines("keep", file.path(folder, name))
  plot <- ggplot2::ggplot() + ggplot2::labs(title = "T") + theme_hairline()
  hl_save(plot, file.path(folder, "f"), formats = "png", dpi = 72)
  expect_setequal(list.files(folder, all.files = TRUE, no.. = TRUE), c("f.png", ".f.png.backup", ".f.png.partial"))
})

test_that("impossible zone offsets are refused", {
  expect_error(study_iso_dates("2025-01-01T10:00:00+99:99", "x"), "not a time zone")
})

test_that("a delayed-entry fit draws without a number-at-risk table it cannot know", {
  skip_if_not_installed("survival")
  fit <- survival::survfit(survival::Surv(c(0, 0, 3, 5), c(2, 4, 6, 8), c(1, 0, 1, 0)) ~ 1)
  expect_warning(plot <- hl_kaplan_meier(fit), "delayed entry")
  expect_null(plot@meta$hairline_table)
})

test_that("tooltips show seconds when the data has them", {
  times <- as.POSIXct("2025-01-01 10:00:01", tz = "UTC") + 0:2
  expect_equal(datetime_texts(as.numeric(times), "UTC"),
               c("2025-01-01 10:00:01", "2025-01-01 10:00:02", "2025-01-01 10:00:03"))
})

# Three patients measured on several days: rows are visits, not patients.
visits <- function() {
  data.frame(patient = c(1, 1, 1, 2, 2, 3), arm = rep(c("A", "B"), each = 3),
             day = c("2025-01-01", "2025-01-02", "2025-01-03", "2025-01-01", "2025-01-02", "2025-01-01"),
             lactate = c(2.1, 2.4, 2.0, 3.1, 2.9, 2.5))
}

test_that("repeated rows of one id are not counted as patients", {
  study <- suppressWarnings(hl_study(visits(), group = "arm", id = "patient", variables = "lactate",
                                     units = c(lactate = "mmol/l")))
  pattern <- "id 1 has 3 rows in 'patient'.*one row per id first"
  expect_error(hl_describe(study), pattern)
  expect_error(hl_compare(study, "lactate"), pattern)
  expect_error(hl_distribution(study, "lactate"), pattern)
  expect_equal(hl_over_time(study, "day", "lactate")$numbers$rows$analysed, 6)
})

test_that("an id repeated where the value is missing is still refused", {
  # Counts take every row: four patients in five rows would read "5 patients: 3 in A and 2 in B".
  data <- data.frame(id = c(1, 1, 2, 3, 4), arm = c("A", "A", "A", "B", "B"), age = c(60, NA, 72, 65, 58))
  study <- suppressWarnings(hl_study(data, group = "arm", id = "id", variables = "age", unit = "patients"))
  expect_error(hl_describe(study), "id 1 has 2 rows in 'id'")
  expect_error(hl_compare(study, "age"), "id 1 has 2 rows in 'id'")
})

test_that("results say how many rows were left out", {
  data <- data.frame(arm = rep(c("A", "B"), each = 50), score = c(0:81, rep(NA, 18)))
  study <- suppressWarnings(hl_study(data, group = "arm", variables = "score", unit = "patients"))
  result <- hl_compare(study, "score")
  expect_true(endsWith(result$text, " 82 of 100 patients; 18 without a value were left out."))
  expect_equal(result$numbers$rows, list(total = 100, analysed = 82, missing = list(variable = 18, group = 0),
                                         other_groups = 0))
  expect_equal(vapply(result$numbers$groups, `[[`, numeric(1), "n"), c(A = 50, B = 32))
  expect_equal(result$numbers$groups$B$missing, 18)
  expect_equal(result$table$n[1:2], c("50", "32"))
})

test_that("survival counts rows without a group", {
  data <- three_arms()
  data$arm[40] <- NA
  result <- hl_survival(suppressWarnings(hl_study(data, group = "arm", time = "time", event = "event")))
  expect_equal(result$numbers$rows, list(total = 60, analysed = 59, missing = list(group = 1), other_groups = 0))
  expect_true(endsWith(result$text, " 59 of 60 participants; 1 without a group was left out."))
  expect_equal(result$numbers$test[c("method", "df")], list(method = "Log-rank", df = 2))
})

test_that("numbers keep what the text rounds", {
  data <- data.frame(arm = rep(c("A", "B"), each = 3), score = c(11, 12, 12, 12, 12, 12))
  result <- hl_compare(suppressWarnings(hl_study(data, group = "arm", variables = "score",
                                                 types = c(score = "numeric"))), "score")
  expect_equal(result$numbers$groups$A$q1, 11.5)
  expect_equal(result$values$groups$A, "12 (12–12)")
  expect_equal(result$numbers$test[c("method", "statistic")], list(method = "Wilcoxon rank-sum", statistic = 3))
  data$score <- 2
  tied <- hl_compare(suppressWarnings(hl_study(data, group = "arm", variables = "score",
                                               types = c(score = "numeric"))), "score")$numbers$test
  expect_true(is.na(tied$p))
  expect_null(tied$df)
})

test_that("effects name the reference level of a model", {
  data <- data.frame(sex = rep(c("Female", "Male"), 4), age = c(60, 72, 65, 58, 70, 61, 66, 59))
  study <- suppressWarnings(hl_study(data))
  result <- hl_effects(study, stats::lm(age ~ sex, data = data))
  expect_equal(result$numbers$reference, list(sex = "Female"))
  expect_equal(result$numbers$scale, "difference")
  expect_equal(result$numbers$terms$sexMale$estimate, unname(stats::coef(stats::lm(age ~ sex, data = data))[2]))
  table <- data.frame(study = "age", estimate = 0.5, low = 0.1, high = 0.9)
  expect_equal(hl_effects(study, table)$numbers,
               list(scale = "difference", reference = stats::setNames(list(), character()),
                    terms = list(Age = list(estimate = 0.5, low = 0.1, high = 0.9))))
})

two_arms <- function() data.frame(arm = c(rep("A", 3), rep("B", 4)), value = c(1, 2, 3, 4, 5, 6, 7))

test_that("order names each group once", {
  expect_error(suppressWarnings(hl_study(two_arms(), group = "arm", order = c("A", "A", "B"))),
               "hairline: study: order names 'A' twice")
})

test_that("a variable may share the internal group name", {
  data <- two_arms()
  names(data)[2] <- ".group"
  study <- suppressWarnings(hl_study(data, group = "arm", variables = ".group"))
  result <- hl_compare(study, ".group")
  expect_equal(result$numbers$test$method, "Wilcoxon rank-sum")
  expect_equal(result$values$p, "p = 0.057")
  expect_equal(hl_distribution(study, ".group")$numbers$groups$B$median, 5.5)
})

test_that("a group called Overall keeps its own column", {
  data <- two_arms()
  data$arm <- c(rep("Overall", 3), rep("B", 4))
  result <- hl_describe(suppressWarnings(hl_study(data, group = "arm", variables = "value")))
  expect_equal(names(result$table), c("Characteristic", "Overall", "B", "Overall (all)"))
  expect_equal(result$values$n, list(Overall = "3", B = "4", `Overall (all)` = "7"))
  expect_equal(result$numbers$variables$value$Overall$median, 2)
})

test_that("a group without rows is an error, not a crash", {
  data <- two_arms()
  data$arm <- NA_character_
  empty <- suppressWarnings(hl_study(data, group = "arm", variables = "value"))
  expect_error(hl_describe(empty), "arm: no row has a group")
  expect_error(hl_compare(empty, "value"), "arm: no row has a group")
  expect_error(hl_distribution(empty, "value"), "arm: no row has a group")
  elsewhere <- suppressWarnings(hl_study(two_arms(), group = "arm", variables = "value", order = "C"))
  expect_error(hl_describe(elsewhere), "order names none of the groups in the data.*data: A, B")
})

test_that("empty stats are refused", {
  study <- suppressWarnings(hl_study(two_arms(), group = "arm", variables = "value"))
  expect_error(hl_distribution(study, "value", stats = character()), "stats is empty")
})

test_that("rows in groups left out of order are counted", {
  data <- two_arms()
  data$arm <- c("A", "A", "B", "B", "B", "C", "C")
  study <- suppressWarnings(hl_study(data, group = "arm", variables = "value", order = c("A", "B")))
  result <- hl_compare(study, "value")
  expect_equal(result$numbers$rows, list(total = 7, analysed = 5, missing = list(variable = 0, group = 0),
                                         other_groups = 2))
  expect_true(endsWith(result$text, " 5 of 7 participants; 2 in groups not named in order were left out."))
  expect_equal(hl_describe(study)$numbers$rows$missing, list(group = 0))
  expect_true(endsWith(hl_describe(study)$text, " 2 in groups not named in order are counted in Overall only."))
})

# Fourth review

test_that("a group left out of order leaves no rows in the test", {
  data <- data.frame(arm = rep(c("A", "A", "B", "B", "C", "C"), c(8, 2, 2, 8, 1, 1)),
                     outcome = rep(c("Low", "High", "Low", "High", "OnlyC", "OtherC"), c(8, 2, 2, 8, 1, 1)))
  study <- suppressWarnings(hl_study(data, group = "arm", variables = "outcome", order = c("A", "B")))
  test <- hl_compare(study, "outcome")$numbers$test
  expect_equal(test$df, 1)
  expect_equal(test$p, 0.00729036, tolerance = 1e-6)
})

test_that("sparse two-by-two tables use Fisher's exact test", {
  data <- data.frame(arm = c("A", "A", "B", "B"), response = c("yes", "yes", "no", "no"))
  test <- hl_compare(suppressWarnings(hl_study(data, group = "arm", variables = "response")), "response")$numbers$test
  expect_equal(test$method, "Fisher's exact test")
  expect_equal(test$p, 1 / 3)
})

test_that("survival refuses repeated ids", {
  data <- data.frame(id = c(1, 2, 3, 3, 4, 5), arm = rep(c("A", "B"), c(4, 2)), t = c(1, 2, 3, 3, 4, 5),
                     e = c(0, 0, 1, 1, 1, 1))
  study <- suppressWarnings(hl_study(data, group = "arm", id = "id", time = "t", event = "e"))
  expect_error(hl_survival(study), "id 3 has 2 rows in 'id'")
})

test_that("rank-sum keeps far tails in either order", {
  expect_equal(rank_sum_p(0:49, 50:99), rank_sum_p(50:99, 0:49))
  expect_equal(rank_sum_p(0:49, 50:99), 7.066071930389029e-18, tolerance = 1e-9)
})

test_that("one value has no standard deviation, and a group named test keeps its summary", {
  study <- suppressWarnings(hl_study(data.frame(x = 60), variables = "x", types = c(x = "numeric")))
  result <- hl_distribution(study, "x", stats = "mean_sd")
  expect_equal(result$values$groups$Overall, "60.0 (–)")
  data <- data.frame(arm = rep(c("control", "test"), each = 3), score = c(1, 2, 3, 4, 5, 6))
  result <- hl_compare(suppressWarnings(hl_study(data, group = "arm", variables = "score")), "score")
  expect_equal(result$values$groups$test, "5 (4.5–5.5)")
  expect_equal(result$values$test, "Wilcoxon rank-sum")
})

test_that("a missing or broken host context leaves saving as it was, without the context", {
  withr::local_envvar(HAIRLINE_HOST_CONTEXT = file.path(tempdir(), "no-such-context.json"))
  path <- suppressWarnings({
    plot <- ggplot2::ggplot() + ggplot2::labs(title = "Without a host") + theme_hairline()
    hl_save(plot, withr::local_tempfile(), formats = "png", dpi = 50)
  })
  expect_true(file.exists(path))
})

test_that("host sizes that are no numbers above zero are left out", {
  for (value in c("\"85\"", "-50", "0", "true")) {
    context <- withr::local_tempfile(fileext = ".json")
    writeLines(sprintf("{\"version\":1,\"host\":\"x\",\"output\":\"pdf\",\"width_mm\":%s}", value), context)
    withr::local_envvar(HAIRLINE_HOST_CONTEXT = context)
    expect_warning(size <- figure_size_mm("onehalf", NULL, NULL), "must be a number above zero")
    expect_equal(size[1], 120)
  }
})

test_that("a raster beyond the pixel budget is refused before it is allocated", {
  plot <- ggplot2::ggplot() + ggplot2::labs(title = "Too large") + theme_hairline()
  name <- file.path(withr::local_tempdir(), "x")
  expect_error(hl_save(plot, name, formats = c("pdf", "tiff"), width_mm = 1200, height_mm = 900, dpi = 600),
               "1200 x 900 mm figure at 600 dpi is 603 megapixels, more than the 600")
  expect_length(list.files(dirname(name)), 0)
})

test_that("fitting the height of a very large figure keeps the measuring device small", {
  hl_use(brand = FALSE)
  data <- data.frame(g = rep(c("a", "b"), each = 8), v = as.numeric(0:15))
  opened <- NULL
  local_mocked_bindings(agg_png = function(path, width, height, units, res, ...) {
    opened <<- width * height / 25.4^2 * res^2
    grDevices::pdf(NULL)
  }, .package = "ragg")
  size <- suppressWarnings(fitted_size_mm(hl_spread(data, "g", "v"), c(100000, 70000)))
  expect_lte(opened, fit_device_megapixels * 1e6 * 1.0001)
  expect_equal(size[1], 100000)
})

test_that("a rejected hl_use() does not come back with the next host context", {
  hl_use(brand = FALSE)
  expect_error(hl_use(brand = FALSE, base_size = -1), "base_size must be a number above zero")
  context <- withr::local_tempfile(fileext = ".json")
  writeLines("{\"version\":1,\"host\":\"x\",\"output\":\"pdf\",\"width_mm\":85}", context)
  withr::local_envvar(HAIRLINE_HOST_CONTEXT = context)
  expect_equal(figure_size_mm("onehalf", NULL, NULL)[1], 85)
})

robustness_frame <- data.frame(g = c("a", "b", "c"), v = c(1, 2, 3))

test_that("input that cannot be drawn gets a hairline message", {
  hl_use(brand = FALSE)
  cases <- list(
    list(function() hl_donut(transform(robustness_frame, v = c(1, Inf, 3)), "g", "v"), "'v' is infinite in row 2"),
    list(function() hl_sankey(data.frame(a = "x", b = "y", n = Inf), c("a", "b"), "n"), "'n' is infinite"),
    list(function() hl_scatter(data.frame(x = c(1, Inf, 3), y = c(1, 2, 3)), "x", "y"), "'x' is infinite"),
    list(function() hl_spread(transform(robustness_frame, v = c(1, 2, -Inf)), "g", "v"), "'v' is infinite in row 3"),
    list(function() hl_kaplan_meier(data.frame(t = c(1, Inf), e = c(1, 0)), "t", "e"), "'t' is infinite"),
    list(function() hl_prisma(list(identified = Inf, screened = 10, included = 2)), "identified is Inf"),
    list(function() hl_spread(robustness_frame, "g", "v", marks = c(typo = 5)), "marks names 'typo'"),
    list(function() hl_spread(robustness_frame, "g", "v", stats = c("median", "median")), "names 'median' twice"),
    list(function() hl_bars(transform(robustness_frame, v = c("1", "2", "3")), "g", "v"), "it needs numbers"),
    list(function() hl_funnel(data.frame(e = c(1, 1.2, 1.3), s = c(20, 0.2, 0.3)), "e", "s"),
         "standard error of 20 puts the funnel's limits beyond ratios"),
    list(function() hl_kaplan_meier(data.frame(t = c(1, 2), e = c(1, 0))), "name the time and event columns"),
    list(function() hl_timeseries(data.frame(t = as.Date("2024-01-01") + 0:4, v = 0:4), "t", "v",
                                  events = list(list(x = 5))), "event x 5 is not a date"),
    list(function() hl_swatches(character()), "no colour sets named"),
    list(function() hl_donut(data.frame(g = character(), v = numeric()), "g", "v"), "no values above zero"),
    list(function() hl_risk_of_bias(data.frame(study = "a"), "study"), "name the domain and judgement columns")
  )
  for (case in cases) expect_error(hl_save(case[[1]](), tempfile(), formats = "png", dpi = 30), case[[2]])
})

test_that("an empty order is no order, and a POSIXct axis takes events", {
  hl_use(brand = FALSE)
  expect_silent(hl_bars(robustness_frame, "g", "v", order = character()))
  times <- data.frame(t = as.POSIXct("2024-03-01", tz = "UTC") + 3600 * 0:47, v = sin(0:47))
  plot <- hl_timeseries(times, "t", "v", events = list(list(x = "2024-03-02")))
  expect_true(file.exists(hl_save(plot, tempfile(), formats = "png", dpi = 30)))
})

test_that("a chart without groups draws no legend swatch", {
  hl_use(brand = FALSE)
  expect_length(hl_layout_report(hl_bars(robustness_frame, "g", "v"), width_mm = 120)$legend_row_centers, 0)
  expect_length(hl_layout_report(hl_scatter(data.frame(x = 1:5, y = c(2, 4, 3, 5, 6)), "x", "y"),
                                 width_mm = 120)$legend_row_centers, 0)
})

test_that("labels that leave no room for the panel are refused", {
  hl_use(brand = FALSE)
  data <- data.frame(g = c("Intensive care unit of the university hospital, north wing, level three", "B"),
                     v = c(12, 7))
  expect_error(hl_layout_report(hl_bars(data, "g", "v"), width_mm = 85), "figure too narrow: .* the y labels take")
})

test_that("the bundled font is registered when the package loads", {
  expect_match(systemfonts::match_fonts(hl_tokens()$font$family)$path, "HairlineSans-Regular.ttf", fixed = TRUE)
})

test_that("host locales follow language tags, and the first plot after a new context has its style", {
  hl_use(brand = FALSE)
  context <- withr::local_tempfile(fileext = ".json")
  writeLines("{\"version\":1,\"host\":\"x\",\"output\":\"pdf\",\"locale\":\"de-DE\",\"base_size\":11}", context)
  withr::local_envvar(HAIRLINE_HOST_CONTEXT = context)
  expect_equal(hl_settings()[c("locale", "base_size")], list(locale = "de", base_size = 11))
  french <- withr::local_tempfile(fileext = ".json")
  writeLines("{\"version\":1,\"host\":\"x\",\"output\":\"pdf\",\"locale\":\"fr\"}", french)
  withr::local_envvar(HAIRLINE_HOST_CONTEXT = french)
  expect_warning(hl_settings(), "locale 'fr' is not one of de, en")
})

test_that("a host context that is a JSON array is no context", {
  context <- withr::local_tempfile(fileext = ".json")
  writeLines("[1, 2]", context)
  withr::local_envvar(HAIRLINE_HOST_CONTEXT = context)
  expect_warning(expect_null(host_context()), "version NULL is not 1")
})

test_that("a damaged manifest is replaced instead of stopping every plot", {
  path <- withr::local_tempfile(fileext = ".json")
  writeLines("{broken", path)
  expect_warning(expect_equal(read_host_manifest(path), list()), "is not a list of figures; starting a new one")
})

test_that("settings that are no colour, size or brand value are refused clearly", {
  expect_error(hl_use(brand = FALSE, background = "notacolor"), "background 'notacolor' is not a colour|not a colour")
  plot <- hl_bars(robustness_frame, "g", "v")
  expect_error(hl_save(plot, tempfile(), size = "huge"), "unknown size 'huge'")
  expect_error(hl_save(plot, ""), "name must be one file path")
  expect_equal(brand_value(NULL), "null")
})

test_that("study refuses order without a group, numbers values that are no numbers, and keeps factor order", {
  data <- data.frame(g = rep(c("A", "B"), each = 4), x = c(1, 2, Inf, 4, 5, 6, 7, 8), t = 1:8, e = rep(0:1, 4),
                     y = c("1", "<5", "3", "4", "5", "6", "7", "8"))
  expect_error(suppressWarnings(hl_study(data, time = "t", event = "e", order = c("A", "B"))),
               "order lists groups, but no group column is given")
  study <- suppressWarnings(hl_study(data, group = "g", variables = c("x", "y"), types = c(y = "numeric")))
  expect_error(hl_compare(study, "x"), "1 value is infinite \\('Inf'\\)")
  expect_error(hl_distribution(study, "y"), "1 value is not a number \\('<5'\\)")
  numeric <- transform(data, g = rep(c(2, 1), each = 4))
  expect_equal(suppressWarnings(hl_study(numeric, group = "g", variables = "t", order = c(2, 1)))$groups, c("2", "1"))
  factors <- data.frame(g = rep(c("A", "B"), each = 6),
                        level = factor(rep(c("lo", "mid", "hi"), 4), levels = c("lo", "mid", "hi")))
  result <- quiet_sparse(hl_compare(suppressWarnings(hl_study(factors, group = "g", variables = "level")), "level"))
  expect_equal(result$table[[1]][1:3], c("lo", "mid", "hi"))
  expect_error(suppressWarnings(hl_study(data, group = "g", variables = c("t", "t"))), "variables names 't' twice")
})

test_that("numeric levels read the same in both languages; sentences keep acronyms", {
  expect_equal(level_text(c(0.1 + 0.2, 0.3, 1e-4, -0, 3, 2.5)), c("0.3", "0.3", "0.0001", "0", "3", "2.5"))
  data <- data.frame(g = rep(c("A", "B"), each = 4), t = 1:8, e = rep(0:1, 4))
  study <- suppressWarnings(hl_study(data, group = "g", time = "t", event = "e",
                                     labels = list(t = "PFS", g = "Treatment arm")))
  expect_match(hl_survival(study)$text, "^Median PFS")
  table <- data.frame(study = c("Age", "Age"), estimate = c(1.1, 1.2), low = c(1, 1.1), high = c(1.2, 1.3))
  expect_error(hl_effects(study, table), "the term 'Age' is named in more than one row")
})

narrow_studies <- data.frame(study = c("Andersen 2019", "Baker 2020", "Chen 2021", "Diaz 2022", "Evans 2023"),
                             est = c(0.72, 0.85, 0.64, 0.91, 0.78), low = c(0.55, 0.62, 0.45, 0.70, 0.60),
                             high = c(0.94, 1.16, 0.91, 1.18, 1.01), w = c(22, 18, 15, 25, 20))

test_that("a forest in one column puts its columns under each study", {
  hl_use(brand = FALSE)
  report <- hl_layout_report(hl_forest(narrow_studies, "study", "est", "low", "high", weight = "w"), width_mm = 75)
  expect_gte(report$panels[[1]][4], 100)
  style <- read_fixture("forest.json")$style
  measure <- function(text, role, weight = NULL) 0.5 * style$sizes[[role]] * nchar(text)
  spec <- forest_spec(narrow_studies, "study", "est", "low", "high", weight = "w", colour = "#2474cf")
  columns <- forest_columns(spec, c(20, 60, 200, 260), measure, hl_tokens()$forest, style$base)
  expect_true(columns$under)
  expect_equal(columns$plot[2], 220)
})

test_that("a survival plot in one column grows taller instead of failing", {
  hl_use(brand = FALSE)
  set.seed(7)
  data <- data.frame(arm = sample(c("Control", "Low dose", "High dose"), 150, TRUE),
                     months = round(stats::rexp(150, 1 / 20), 1) + 0.1, died = stats::rbinom(150, 1, 0.5))
  plot <- hl_kaplan_meier(data, "months", "died", "arm")
  narrow <- hl_layout_report(plot, width_mm = 75)
  expect_equal(narrow$panels[[1]][4], hl_tokens()$spacing$min_plot_height * hl_settings()$base_size, tolerance = 0.5)
  expect_equal(fitted_size_mm(plot, c(120, 84))[2], 84)
})

long_label <- "An exceptionally long category label that keeps going for seventy chars"

# Numbers in a JSON spec that R reads as integers, as doubles (as the chart specs hold them).
as_doubles <- function(value) {
  if (is.list(value)) return(lapply(value, as_doubles))
  if (is.integer(value)) as.numeric(value) else value
}

wrapping_spec <- function(case) {
  spec <- as_doubles(case$spec)
  if (case$chart == "forest") {
    spec$axis$breaks <- as.numeric(unlist(spec$axis$breaks))
    spec$axis$labels <- as.character(unlist(spec$axis$labels))
  }
  if (case$chart == "sankey") spec$groups <- as.character(unlist(spec$groups))
  spec
}

test_that("wrapped labels match the shared fixture", {
  fixture <- read_fixture("wrapping.json")
  measure <- function(text, role, weight = NULL) 0.5 * fixture$style$sizes[[role]] * nchar(text)
  flat <- function(items) unlist(lapply(items, function(shape) {
    if (shape$kind == "text") c(shape$x, shape$y) else as.numeric(t(shape_points(shape)))
  }))
  texts <- function(items) vapply(Filter(function(shape) shape$kind == "text", items), `[[`, character(1), "text")
  drawings <- list(donut = donut_drawing, chord = chord_drawing, venn = venn_drawing,
                   risk_of_bias = risk_of_bias_drawing, forest = forest_drawing, sankey = sankey_drawing)
  for (case in fixture$cases) {
    draw <- function() {
      drawings[[case$chart]](wrapping_spec(case), as.numeric(unlist(case$box)), measure, fixture$style)
    }
    if (!is.null(case$error)) {
      expect_error(draw(), case$error, fixed = TRUE, info = case$chart)
      next
    }
    shapes <- draw()
    expect_equal(texts(shapes), texts(case$shapes), info = case$chart)
    expect_equal(flat(shapes), flat(case$shapes), tolerance = 1e-6, info = case$chart)
  }
  for (case in fixture$blocks) {
    expect_equal(spread_blocks(as.numeric(unlist(case$positions)), as.numeric(unlist(case$heights)), case$top,
                               case$bottom), as.numeric(unlist(case$centres)), tolerance = 1e-9)
  }
})

drawn_extent <- function(plot, width_mm) {
  size_mm <- fitted_size_mm(plot, figure_size_mm("onehalf", width_mm, NULL))
  framed <- frame_plan(plot, "onehalf", width_mm)
  measure <- measure_for(framed$parts$settings)
  xs <- ys <- numeric()
  for (shape in framed$plan$shapes) {
    if (shape$kind == "text") {
      width <- measure(shape$text, shape$role, shape$weight)
      left <- shape$x - switch(shape$align, left = 0, center = width / 2, right = width)
      xs <- c(xs, left, left + width)
      ys <- c(ys, shape$y)
    } else {
      points <- shape_points(shape)
      xs <- c(xs, points[, 1])
      ys <- c(ys, points[, 2])
    }
  }
  texts <- Filter(function(shape) shape$kind == "text", framed$plan$shapes)
  list(left = min(xs), top = min(ys), right = max(xs), bottom = max(ys), size = size_mm / 25.4 * 72,
       box = framed$plan$layout$panels[[1]], texts = vapply(texts, `[[`, character(1), "text"))
}

long_label_charts <- function() {
  single <- data.frame(name = c(long_label, "Home", "Rehab", "Care home"), n = c(40, 30, 20, 10))
  referrals <- data.frame(origin = c(long_label, "ED", "Ward"), destination = c("ICU", "Ward", long_label),
                          patients = c(4, 5, 6))
  judged <- data.frame(study = c("A", "B", "C"), x = c("Low", "High", "Low"), Missing = c("Low", "Low", "Some"))
  names(judged)[2] <- long_label
  trials <- data.frame(study = c("A", "B"), est = c(0.8, 1.2), low = c(0.6, 0.9), high = c(1.1, 1.5))
  flows <- data.frame(a = c("Salary", "Salary", "Benefits"), b = c("Rent", long_label, "Food"), v = c(5, 3, 2))
  list(donut = function() hl_donut(single, "name", "n"),
       chord = function() hl_chord(referrals, "origin", "destination", "patients"),
       venn = function() hl_venn(stats::setNames(list(1:3, 2:4), c(long_label, "Hypertension"))),
       risk_of_bias = function() {
         hl_risk_of_bias(judged, "study", domains = c(long_label, "Missing"),
                         overall = "Overall judgement across every domain of the tool")
       },
       forest = function() {
         hl_forest(trials, "study", "est", "low", "high", favours = c("Favours the experimental treatment arm strongly",
                                                                    "Favours the control arm of the randomised trial"))
       },
       sankey = function() hl_sankey(flows, c("a", "b"), "v"),
       waffle = function() hl_waffle(single, "name", "n"))
}

test_that("long labels wrap inside the figure", {
  for (width_mm in c(120, 75)) {
    for (chart in names(long_label_charts())) {
      hl_use(brand = FALSE)
      extent <- drawn_extent(long_label_charts()[[chart]](), width_mm)
      info <- paste(chart, width_mm)
      expect_gte(extent$left, 0)
      expect_lte(extent$right, extent$size[1] + 0.01)
      expect_gte(extent$top, 0)
      expect_lte(extent$bottom, extent$size[2])
      expect_false(long_label %in% extent$texts, info = info)
    }
  }
})

test_that("a word wider than the room names the room it needs", {
  hl_use(brand = FALSE)
  single <- data.frame(name = c("Supercalifragilisticexpialidocious", "Home"), n = c(3, 1))
  expect_error(hl_layout_report(hl_donut(single, "name", "n"), width_mm = 45),
               "donut: the label 'Supercalifragilisticexpialidocious' needs \\d+ pt, but the figure leaves \\d+ pt")
  expect_error(hl_layout_report(hl_donut(transform(single, name = c("A", "B")), "name", "n", labels = "ring",
                                         total_label = "Supercalifragilisticexpialidocious"), width_mm = 45),
               "total_label .* does not fit the hole")
})

test_that("a sankey with many nodes grows instead of losing them", {
  hl_use(brand = FALSE)
  data <- data.frame(a = rep(paste("Source", 0:39), each = 3), b = rep(c("X", "Y", "Z"), 40),
                     v = 1 + (0:119) %% 5)
  extent <- drawn_extent(hl_sankey(data, c("a", "b"), "v"), 120)
  expect_gte(extent$top, extent$box[2] - 0.01)
  expect_lte(extent$bottom, extent$size[2])
  expect_gt(extent$size[2], 238)
})

test_that("a nested donut key with many rows grows the figure", {
  hl_use(brand = FALSE)
  data <- data.frame(p = paste("Parent", (0:79) %/% 20), c = paste("Child", 0:79), n = 1 + (0:79) %% 7)
  extent <- drawn_extent(hl_donut(data, levels = c("p", "c")), 120)
  expect_gte(extent$top, extent$box[2] - 0.01)
  expect_lte(extent$bottom, extent$size[2])
})

# Deferred findings of the 0.2.0 stress test.

many_groups <- function(groups = 10, sites = 12) {
  set.seed(1)
  data.frame(arm = paste0("G", (0:399) %% groups), age = stats::rnorm(400, 60, 10),
             site = paste0("S", (0:399) %% sites), time = stats::rexp(400, 0.1), event = stats::rbinom(400, 1, 0.5))
}

test_that("study endpoints with more groups than colours keep table, values and text", {
  hl_use(brand = FALSE)
  study <- suppressWarnings(hl_study(many_groups(), group = "arm", time = "time", event = "event",
                                     variables = c("age", "site"), units = c(age = "years", time = "months")))
  calls <- list(function() hl_describe(study), function() hl_compare(study, "age"),
                function() hl_distribution(study, "age"), function() hl_survival(study))
  for (call in calls) {
    expect_warning(result <- call(), "10 groups need more colours than the 8 of palette 'daylight', so the result")
    expect_null(result$figure)
    expect_gt(nrow(result$table), 0)
    expect_true(length(result$values) > 0 && nzchar(result$text))
  }
  expect_warning(result <- quiet_sparse(hl_compare(study, "site")), "12 categories of 'site' need more colours")
  expect_null(result$figure)
  narrow <- hl_study(many_groups(8, 8), group = "arm", variables = c("age", "site"), units = c(age = "years"))
  expect_false(is.null(hl_compare(narrow, "site")$figure))
})

test_that("Kaplan-Meier and the log-rank test count each group once and keep their values", {
  set.seed(4)
  data <- data.frame(time = round(stats::rexp(100000, 0.1), 1), event = stats::rbinom(100000, 1, 0.6),
                     arm = sample(c("A", "B", "C"), 100000, TRUE))
  elapsed <- system.time({
    found <- logrank_test(data$time, data$event, data$arm)
    table <- km_estimate(data$time[data$arm == "A"], data$event[data$arm == "A"])
  })[["elapsed"]]
  expect_lt(elapsed, 10)
  expect_equal(found$chisq, survival::survdiff(survival::Surv(time, event) ~ arm, data)$chisq, tolerance = 1e-9)
  fit <- survival::survfit(survival::Surv(time, event) ~ 1, data[data$arm == "A", ])
  expect_equal(table$survival, fit$surv, tolerance = 1e-12)
  expect_equal(table$at_risk, fit$n.risk)
  expect_equal(table$low, fit$lower, tolerance = 1e-12)
})

test_that("values near zero keep two significant digits", {
  hl_use(brand = FALSE)
  for (case in list(list(1e-9, "0.0000000012"), list(1e-11, "0.000000000012"))) {
    values <- seq(0.8, 1.6, length.out = 61) * case[[1]]
    expect_equal(hl_format_number(snap_noise(stats::median(values)), auto_digits(values)), case[[2]])
    study <- hl_study(data.frame(value = values), units = c(value = "mol"))
    expect_true(startsWith(hl_describe(study)$table[2, 2], case[[2]]))
    plot <- hl_spread(data.frame(group = "A", value = values), "group", "value", stats = "median")
    path <- withr::local_tempfile()
    svg <- paste(readLines(hl_save(plot, path, formats = "svg")), collapse = "")
    expect_match(svg, case[[2]], fixed = TRUE)
    expect_false(grepl(">0.000000<", svg, fixed = TRUE))
  }
  expect_equal(c(auto_digits(c(0.0004, 0.00041)), auto_digits(c(12.3, 14.1)), auto_digits(c(1000.2, 1000.4))),
               c(6, 1, 1))
})

test_that("a figure that cannot be laid out is a layout error from hl_save", {
  hl_use(brand = FALSE)
  # Too short a plot with axes grows; too narrow a one has no room to give.
  plot <- ggplot2::ggplot(datasets::mtcars, ggplot2::aes(wt * 1000, mpg * 1000)) + ggplot2::geom_point() +
    ggplot2::facet_wrap(~cyl, nrow = 1) + ggplot2::labs(title = "T") + theme_hairline()
  folder <- withr::local_tempdir()
  error <- tryCatch(hl_save(plot, file.path(folder, "small"), formats = c("png", "svg"), width_mm = 15,
                            height_mm = 40, dpi = 72), error = function(error) error)
  expect_s3_class(error, "hairline_layout_error")
  expect_match(conditionMessage(error), "figure too narrow")
  expect_length(list.files(folder, all.files = TRUE, no.. = TRUE), 0)
})

robustness_brand <- function(text) {
  path <- withr::local_tempfile(fileext = ".yml", .local_envir = parent.frame())
  writeLines(c("color:", "  palette:", "    harbor: \"#0b3d6e\"", "    poppy: \"#f2545b\"", text), path)
  path
}

test_that("brand sections in the wrong shape name the key", {
  cases <- list(c("typography:\n  fonts: nope", "typography.fonts[0]: must be a mapping with family and source"),
                c("defaults:\n  hairline:\n    colors: [harbor]", "defaults.hairline.colors: must map entity names"),
                c("defaults:\n  hairline:\n    sizes: [1, 2]", "defaults.hairline.sizes: must map text roles to sizes"),
                c("defaults:\n  hairline:\n    outputs: [pdf]", "defaults.hairline.outputs: must map export types"),
                c("defaults:\n  hairline:\n    groups: harbor", "defaults.hairline.groups: must map group names"),
                c("defaults: yes", "defaults: must map tools to their settings"),
                c("meta: Example", "meta: must map its details"))
  for (case in cases) expect_error(hl_use(brand = robustness_brand(case[1])), case[2], fixed = TRUE)
  path <- withr::local_tempfile(fileext = ".yml")
  writeLines(c("color:", "  palette: [\"#0b3d6e\", \"#f2545b\"]"), path)
  expect_error(hl_use(brand = path), "color.palette: must map colour names to hex values", fixed = TRUE)
  brand <- hl_load_brand(robustness_brand("defaults:\n  hairline:\n    categorical: harbor"))
  expect_equal(brand$names, "harbor")
  writeLines(c("color:", "  palette:", "    harbor: \"#0b3d6e\"", "    harbor: \"#f2545b\""), path)
  expect_error(hl_load_brand(path), "key 'harbor' is given twice; give each key once", fixed = TRUE)
})

test_that("a dpi too low for text is refused", {
  plot <- ggplot2::ggplot(datasets::mtcars, ggplot2::aes(wt, mpg)) + ggplot2::geom_point() + theme_hairline()
  expect_error(hl_save(plot, withr::local_tempfile(), formats = "png", dpi = 1),
               "dpi must be at least 20, below which text is smaller than a pixel")
})

test_that("a bar without a value has no bar, label or tooltip", {
  hl_use(brand = FALSE)
  data <- data.frame(name = c("Alpha", "Beta", "Gamma", "Delta"), value = c(3, 5.5, NA, 2))
  path <- hl_save(hl_bars(data, "name", "value", sort = "given"), withr::local_tempfile(), formats = "html")
  html <- paste(readLines(path, warn = FALSE), collapse = "")
  expect_false(grepl("Gamma, ", html, fixed = TRUE))
  expect_match(html, "Delta, 2.0", fixed = TRUE)
  built <- ggplot2::ggplot_build(hl_bars(data, "name", "value", sort = "given"))
  labels <- unlist(lapply(built@data, function(layer) layer$label))
  expect_equal(sort(labels), sort(c("3.0", "5.5", "2.0")))
  grouped <- data.frame(name = c("A", "A", "B", "B"), g = c("x", "y", "x", "y"), value = c(3, NA, 2, 1))
  plot <- hl_bars(grouped, "name", "value", by = "g", stacked = TRUE)
  labels <- c(unlist(lapply(ggplot2::ggplot_build(plot)@data, function(layer) layer$label)),
              vapply(plot@meta$hairline_inside, `[[`, "", "text"))
  expect_equal(sort(labels[nzchar(labels)]), sort(c("3", "2", "1", "3", "3")))
})

test_that("study texts count one row in the singular", {
  study <- suppressWarnings(hl_study(data.frame(arm = "A", age = 61.5), group = "arm", units = c(age = "years")))
  expect_true(startsWith(hl_describe(study)$text, "1 participant: 1 in A."))
  printed <- utils::capture.output(print(study))
  expect_true(startsWith(printed[1], "Study of 1 participant: group = arm; 1 variable"))
  expect_true(any(grepl("group 'A' has 1 row.", printed, fixed = TRUE)))
  mice <- suppressWarnings(hl_study(data.frame(weight = c(21.5, 23, NA)), units = c(weight = "g"),
                                    unit = c("mouse", "mice")))
  expect_true(startsWith(hl_describe(mice)$text, "3 mice."))
  expect_equal(hl_describe(hl_study(data.frame(weight = 21.5), unit = c("mouse", "mice")))$text, "1 mouse.")
  expect_error(hl_study(data.frame(weight = 21.5), unit = 3), "unit must be a plural noun")
})

test_that("an unknown output is refused without a brand", {
  expect_error(hl_use(output = "epub", brand = FALSE), "output 'epub' must be one of screen, pdf, html, docx")
})

local_host_width <- function(width_mm, env = parent.frame()) {
  context <- withr::local_tempfile(fileext = ".json", .local_envir = env)
  writeLines(sprintf("{\"version\":1,\"host\":\"x\",\"output\":\"pdf\",\"width_mm\":%s}", width_mm), context)
  withr::local_envvar(HAIRLINE_HOST_CONTEXT = context, .local_envir = env)
}

narrow_points <- function() {
  set.seed(3)
  data.frame(x = stats::rnorm(90, 5, 2), y = stats::rnorm(90, 10, 3),
             risk = sample(c("Low risk", "Medium risk", "High risk"), 90, TRUE))
}

narrow_wards <- function() {
  set.seed(4)
  data.frame(day = rep(as.Date("2025-01-01") + 0:89, 3), beds = stats::rnorm(270, 80, 8),
             ward = rep(c("Cardiology ward", "Intensive care unit", "General surgery"), each = 90))
}

test_that("axes charts in one column grow until the plot keeps its room", {
  # At 75 mm the legend and headers left these plots -14 to 11 pt ("figure too small"); the figure grows until its
  # panels together keep 8 x the base size.
  hl_use(brand = FALSE)
  local_host_width(75)
  plots <- list(hl_scatter(narrow_points(), "x", "y", by = "risk"),
                hl_timeseries(narrow_wards(), "day", "beds", by = "ward"),
                hl_timeseries(narrow_wards()[1:90, ], "day", "beds", title = paste(
                  "Occupied beds per day in the cardiology ward over the first three months of the year")))
  for (plot in plots) {
    report <- hl_layout_report(plot)
    heights <- vapply(report$panels, `[`, numeric(1), 4)
    rows <- vapply(report$panels, `[`, numeric(1), 2)
    expect_equal(sum(heights[!duplicated(rows)]), hl_tokens()$spacing$min_plot_height * 9, tolerance = 0.01)
    expect_equal(fitted_size_mm(plot, figure_size_mm(plot_size(plot), NULL, NULL))[1], 75)
  }
})

test_that("figures with room for their plot keep their size; timeseries default to the double size", {
  hl_use(brand = FALSE)
  plot <- hl_scatter(narrow_points(), "x", "y", by = "risk")
  expect_equal(fitted_size_mm(plot, figure_size_mm(plot_size(plot), NULL, NULL)), c(120, 84))
  series <- hl_timeseries(narrow_wards(), "day", "beds", by = "ward")
  expect_equal(plot_size(series), "double")
  expect_equal(plot_size(series, "single"), "single")
  expect_equal(figure_size_mm(plot_size(series), NULL, NULL)[1], 174)
})

test_that("a plot too short for its panel names the height it needs", {
  hl_use(brand = FALSE)
  plot <- ggplot2::ggplot(data.frame(x = 1:3, y = 1:3), ggplot2::aes(x, y)) + ggplot2::geom_point() +
    ggplot2::labs(title = "A plot whose title wraps onto a second line at this narrow width") + theme_hairline()
  frame <- ggplot2::ggplotGrob(plot)
  expect_error(plan_frame(frame$parts, c(40, 12) / 25.4 * 72),
               "make it at least [0-9]+ mm tall \\(hl_save\\(height_mm = [0-9]+\\)\\)")
  grown <- plan_frame(frame$parts, c(40, 12) / 25.4 * 72, grow = TRUE)
  expect_equal(grown$layout$panels[[1]][4], hl_tokens()$spacing$min_plot_height * hl_settings()$base_size)
})

departments <- function(count) {
  data.frame(department = c("Cardiology", "Neurology", "Oncology", "Orthopaedics", "Paediatrics", "Psychiatry",
                            "Radiology", "Urology")[seq_len(count)], n = c(120, 95, 80, 70, 64, 40, 33, 20)[seq_len(count)])
}

lies_down <- function(plot) inherits(ggplot2::ggplot_build(plot)@layout$panel_scales_y[[1]], "ScaleDiscrete")

test_that("bars lie down when their labels do not fit the figure width", {
  # Seven department names collided under upright bars at 85 mm, though fewer than horizontal_count.
  hl_use(brand = FALSE)
  expect_false(lies_down(hl_bars(departments(3), "department", "n")))
  local_host_width(85)
  expect_true(lies_down(hl_bars(departments(7), "department", "n")))
  expect_false(lies_down(hl_bars(departments(3), "department", "n")))
})

test_that("raincloud brackets keep room for their p labels in one column", {
  hl_use(brand = FALSE)
  local_host_width(75)
  set.seed(5)
  data <- data.frame(arm = rep(c("Placebo", "Low", "High", "Both"), each = 30), v = stats::rnorm(120, 10, 3))
  plot <- hl_raincloud(data, "arm", "v", comparisons = "all")
  expect_gt(plot@meta$hairline_min_plot, hl_tokens()$spacing$min_plot_height)
  report <- hl_layout_report(plot)
  expect_equal(report$panels[[1]][4], plot@meta$hairline_min_plot * 9, tolerance = 0.01)
  expect_null(hl_raincloud(data, "arm", "v")@meta$hairline_min_plot)
})

test_that("scatter points at the axis limit are drawn whole", {
  plot <- hl_scatter(data.frame(x = c(0, 5, 10), y = c(0, 5, 10)), "x", "y", fit = NULL)
  expect_equal(plot@coordinates$clip, "off")
})

test_that("very large numbers are written in one short-scale unit", {
  # 1.2e12 printed thirteen digits per tick and bar value, wider than the bars and past the figure.
  expect_null(number_unit(999999999))
  expect_equal(format_compact(1.2e12, 1, number_unit(c(1.2e12, 3e11), "en"), "en"), "1.2 tn")
  expect_equal(format_compact(8e11, 1, number_unit(1.2e12, "de"), "de"), "0,8 Bio.")
  expect_equal(format_compact(2.5e9, 1, number_unit(2.5e9, "en"), "en"), "2.5 bn")
  expect_equal(format_compact(0, 2, number_unit(1e12), "en"), "0.00")
  expect_equal(axis_labels(FALSE)(c(0, 0.25e12, 0.5e12, 0.75e12, 1e12, 1.25e12))[c(1, 6)], c("0.00", "1.25 tn"))
  hl_use(brand = FALSE)
  local_host_width(75)
  plot <- hl_bars(data.frame(c = c("Alpha", "Beta", "Gamma"), v = c(1.2e12, 8e11, 3e11)), "c", "v")
  layers <- lapply(seq_along(plot@layers), function(index) ggplot2::layer_data(plot, index)$label)
  labels <- unlist(Filter(Negate(is.null), layers))
  expect_equal(labels, c("1.2 tn", "0.8 tn", "0.3 tn"))
  expect_false(lies_down(plot))
})

yearly_cases <- function() {
  # Cases per year in two groups; the second has no 2023.
  data.frame(group = rep(c("A", "B"), c(3, 2)), year = c(2022, 2023, 2024, 2022, 2024), cases = c(5, 7, 9, 2, 4))
}

test_that("a facet may lack a category the others have", {
  # Years are ordered over all facets; a facet without 2023 was refused for an order nobody gave.
  hl_use(brand = FALSE)
  expect_no_error(hl_check_layout(hl_bars(yearly_cases(), "year", "cases", facet = "group")))
  expect_no_error(hl_check_layout(hl_bars(yearly_cases(), "year", "cases", facet = "group",
                                          order = c(2024, 2023, 2022))))
  expect_error(hl_bars(yearly_cases(), "year", "cases", facet = "group", order = c(2024, 1999)),
               "order names '1999', which is not a group in 'year'")
  expect_error(hl_bars(yearly_cases(), "year", "cases", facet = "group", order = 2023),
               "order leaves no 'year' to draw in the panel 'B'")
})

test_that("empty data is named, not crashed on", {
  times <- data.frame(row = "A", start = "2026-01-05 07:20", end = "2026-01-05 09:00")[0, ]
  ratings <- data.frame(item = "A", rating = NA_real_)
  expect_error(hl_likert(ratings, "item", "rating"), "hairline: likert: no values to draw")
  expect_error(hl_lanes(times, "row", "start", "end"), "hairline: lanes: no values to draw")
  expect_error(hl_levels(times, "start", end = "end"), "hairline: levels: no values to draw")
  expect_error(hl_swimlanes(times, "row", "start", "end"), "hairline: swimlanes: no values to draw")
})

test_that("swimlanes need a name in every row", {
  data <- data.frame(row = c("A", NA), start = c(7, 8), end = c(8, 9))
  expect_error(hl_swimlanes(data, "row", "start", "end"), "hairline: swimlanes: 'row' is missing in row 2")
})

test_that("errors name the chart that was called", {
  rates <- data.frame(unit = c("A", "B"), rate = c(0.2, 0.2), low = c(0.1, 0.3), high = c(0.3, 0.1))
  expect_error(hl_dotplot(rates, "unit", "rate", "low", "high"),
               "hairline: dotplot: 'B' has a lower limit above its upper limit")
  shares <- data.frame(route = c("Home", "Ward"), n = c(-4, 6))
  expect_error(hl_waffle(shares, "route", "n"), "hairline: waffle: 'Home' has a negative value")
  expect_error(hl_partition(shares, "route", "n"), "hairline: partition: 'Home' has a negative value")
})

test_that("a misspelt colour is named", {
  data <- data.frame(c = c("a", "b"), g = c("x", "y"), v = c(1, 2))
  expect_error(hl_bars(data, "c", "v", by = "g", colors = c(x = "notacolor")),
               "colors gives 'x' the colour 'notacolor'")
})

test_that("labels cannot end or swallow the targets script", {
  # '<!--<script' in a label put the HTML parser into a state the block's own </script> does not leave, so the
  # page's script was swallowed and no tooltip worked.
  hl_use(brand = FALSE)
  data <- data.frame(c = c("a", "b"), g = c("x <!--<script> </script>", "y"), v = c(1, 2))
  targets <- interactive_targets(hl_bars(data, "c", "v", by = "g"), size = "onehalf")
  html <- figure_html("<svg></svg>", targets, hl_settings()$font_family)
  after <- strsplit(html, 'class="hairline-targets">', fixed = TRUE)[[1]][2]
  block <- strsplit(after, "</script>", fixed = TRUE)[[1]][1]
  expect_false(grepl("<", block, fixed = TRUE))
  names <- vapply(jsonlite::fromJSON(block, simplifyVector = FALSE)$series, `[[`, character(1), "name")
  expect_true("x <!--<script> </script>" %in% names)
})

test_that("points under a fit header are not named after the fit", {
  hl_use(brand = FALSE)
  data <- data.frame(x = c(1, 2, 3, 4), y = c(2, 3, 5, 4))
  series <- interactive_targets(hl_scatter(data, "x", "y", title = "Dose and effect"), size = "onehalf")$series
  expect_equal(vapply(series, `[[`, character(1), "name"), "Dose and effect")
})

test_that("a study refuses data with two columns of one name", {
  data <- data.frame(arm = c("A", "B"), age = c(60, 70), other = c(61, 71))
  names(data)[3] <- "age"
  expect_error(hl_study(data, group = "arm"), "two columns named 'age'")
  expect_error(hl_study(list(arm = "A")), "data must be a data frame")
})

test_that("a comparison's text and test name follow the locale", {
  hl_use(brand = FALSE, locale = "de")
  on.exit(hl_use(brand = FALSE, locale = "en"))
  data <- data.frame(arm = rep(c("A", "B"), each = 12), age = c(50:61, 58:69))
  result <- hl_compare(suppressWarnings(hl_study(data, group = "arm")), "age")
  expect_false(grepl("median (IQR)", result$text, fixed = TRUE))
  expect_equal(result$values$test, word("test_rank_sum"))
})

test_that("a saved background reaches the plot", {
  # The frame drew its own surface over the device's: a colour was ignored and "transparent" stayed opaque.
  skip_if_not_installed("png")
  hl_use(brand = FALSE)
  plot <- hl_bars(data.frame(c = c("a", "b"), g = c("x", "y"), v = c(1, 2)), "c", "v", by = "g")
  base <- file.path(withr::local_tempdir(), "tinted")
  hl_save(plot, base, formats = "png", background = "#ffeecc", dpi = 80)
  image <- png::readPNG(paste0(base, ".png"))
  expect_false(any(image[, , 1] == 1 & image[, , 2] == 1 & image[, , 3] == 1))
  hl_save(plot, base, formats = "png", background = "transparent", dpi = 80)
  image <- png::readPNG(paste0(base, ".png"))
  expect_gt(mean(image[, , 4] == 0), 0.5)
})

test_that("an HTML page takes its background and its plot's language", {
  skip_if_not_installed("svglite")
  hl_use(brand = FALSE, locale = "de")
  plot <- hl_bars(data.frame(c = c("a", "b"), g = c("x", "y"), v = c(1, 2)), "c", "v", by = "g")
  hl_use(brand = FALSE, locale = "en")
  base <- file.path(withr::local_tempdir(), "page")
  hl_save(plot, base, formats = "html", background = "#ffeecc")
  page <- paste(readLines(paste0(base, ".html"), warn = FALSE), collapse = "\n")
  expect_match(page, "--hl-surface:#ffeecc", fixed = TRUE)
  expect_match(page, '<html lang="de">', fixed = TRUE)
})

test_that("unnamed series merge into one", {
  entry <- function(mark) list(name = "", color = "#000000", marks = list(mark), tips = list())
  expect_length(merge_targets(list(entry("a"), entry("b"))), 1)
})

test_that("whole numbers from 1e15 stay apart as levels", {
  expect_equal(level_text(c(1234567890123456, 1234567890123457, 0.1 + 0.2, 2)),
               c("1234567890123456", "1234567890123457", "0.3", "2"))
})

test_that("Egger is undefined on a fit that is perfect but for float noise", {
  expect_true(is.na(egger_p(c(0.1, 0.2, 0.3, 0.4), c(0.1, 0.2, 0.3, 0.4))))
  expect_true(egger_p(c(0.1, 0.25, 0.2, 0.5, 0.3), c(0.1, 0.2, 0.3, 0.4, 0.25)) > 0)
})

test_that("venn and risk of bias read a table without naming its columns", {
  hl_use(brand = FALSE)
  members <- data.frame(diabetes = c(1, 0, 1, 1), obesity = c(0, 1, 1, 0))
  expect_equal(hl_venn(members)@labels$title, hl_venn(members, c("diabetes", "obesity"))@labels$title)
  wide <- data.frame(study = c("A", "B"), Randomisation = c("Low", "High"), Reporting = c("Low", "Low"))
  expect_equal(risk_of_bias_spec(wide, "study"),
               risk_of_bias_spec(wide, "study", domains = c("Randomisation", "Reporting")))
})

test_that("table headers say what they head", {
  hl_use(brand = FALSE)
  html <- table_html(hl_table(data.frame(Unit = "A", Rate = 0.2)))
  expect_equal(lengths(regmatches(html, gregexpr('<th scope="col"', html, fixed = TRUE))), 2)
})

test_that("a sparse table warns that chi-squared is unreliable", {
  # More than a fifth of the expected counts below 5 (Cochran's rule); only a 2 x 2 table had another test.
  sparse <- data.frame(arm = rep(c("A", "B"), 30), site = rep(letters[1:12], 5))
  study <- suppressWarnings(hl_study(sparse, group = "arm"))
  expect_warning(expect_warning(hl_compare(study, "site"), "24 of the 24 expected counts of Site are below 5"),
                 "need more colours")
  dense <- data.frame(arm = rep(c("A", "B"), 60), site = rep(c("a", "b", "c", "c", "a", "b"), 20))
  expect_no_warning(hl_compare(suppressWarnings(hl_study(dense, group = "arm")), "site"))
})

# The studies of gallery/data/meta.csv, written out because the built package holds no gallery.
meta_trials <- function() {
  data.frame(study = c("Adams 2019", "Baker 2020", "Chen 2021", "Diaz 2022", "Evans 2023"),
             or = c(0.62, 0.81, 0.47, 1.05, 0.69), low = c(0.41, 0.55, 0.25, 0.7, 0.38),
             high = c(0.94, 1.19, 0.88, 1.58, 1.25), weight = c(31, 27, 12, 22, 8))
}

test_that("pooling matches metafor", {
  # metafor::rma(yi = log(or), sei = (log(high) - log(low)) / (2 * qnorm(0.975)), method = "FE" / "REML")
  trials <- meta_trials()
  fixed <- pool_studies(trials$or, trials$low, trials$high, "fixed", TRUE)
  expect_equal(c(fixed$estimate, fixed$low, fixed$high, fixed$tau2, fixed$p),
               c(0.75081462683984, 0.611944285884548, 0.921199228230072, 0, 0.216138533777189), tolerance = 1e-8)
  random <- pool_studies(trials$or, trials$low, trials$high, "random", TRUE)
  expect_equal(c(random$estimate, random$low, random$high, random$tau2),
               c(0.738553424338999, 0.574766850081869, 0.949012909365192, 0.0248939403477346), tolerance = 1e-8)
  expect_equal(random$weights, c(0.234799612106142, 0.257070227509736, 0.127888769857203, 0.240568395244122,
                                 0.139672995282797), tolerance = 1e-8)
})

test_that("REML takes a maximum at zero", {
  effects <- c(-0.772, 0.249, -0.728)
  spread <- qnorm(0.975) * c(0.281, 0.483, 0.213)
  random <- pool_studies(effects, effects - spread, effects + spread, "random", FALSE)
  fixed <- pool_studies(effects, effects - spread, effects + spread, "fixed", FALSE)
  expect_equal(random$tau2, 0)
  expect_equal(random$estimate, fixed$estimate)
})

test_that("a forest pools its studies and names the heterogeneity", {
  hl_use(brand = FALSE)
  plot <- hl_forest(meta_trials(), "study", "or", "low", "high", pooled = "random")
  expect_equal(plot@labels$caption, "Heterogeneity: I\u00b2 = 31%, \u03c4\u00b2 = 0.025, p = 0.22.")
  own <- hl_forest(meta_trials(), "study", "or", "low", "high", weight = "weight", pooled = "fixed",
                   heterogeneity = "Own")
  expect_equal(own@labels$caption, "Own.")
  expect_error(hl_forest(meta_trials(), "study", "or", "low", "high", pooled = "REML"),
               "pooled 'REML' must be 'fixed', 'random' or a list")
  expect_error(hl_forest(meta_trials()[1, ], "study", "or", "low", "high", pooled = "random"),
               "pooling needs at least two studies")
})

test_that("a dot plot leaves out rows without a value and names them", {
  hl_use(brand = FALSE)
  rates <- data.frame(unit = c("A", "B", "C", "D"), rate = c(0.2, NA, 0.3, 0.25), low = c(0.1, 0.1, NA, 0.2),
                      high = c(0.3, 0.3, 0.4, 0.3))
  plot <- hl_dotplot(rates, "unit", "rate", "low", "high", order = c("D", "B", "A", "C"), highlight = c("B", "A"))
  expect_equal(plot@labels$caption, "Not shown (no value): B, C.")
  expect_error(hl_dotplot(rates, "unit", "rate", "low", "high", order = c("A", "Z")), "order names 'Z'")
  expect_error(hl_dotplot(transform(rates, rate = NA_real_), "unit", "rate", "low", "high"), "no values to draw")
})

test_that("a name ending in a format writes that format", {
  hl_use(brand = FALSE)
  plot <- hl_bars(data.frame(c = c("a", "b"), v = c(1, 2)), "c", "v")
  folder <- withr::local_tempdir()
  expect_equal(basename(hl_save(plot, file.path(folder, "one.png"), dpi = 72)), "one.png")
  expect_equal(basename(hl_save(plot, file.path(folder, "two.SVG"))), "two.svg")
  expect_equal(basename(hl_save(plot, file.path(folder, "three.png"), formats = "svg")), "three.svg")
  expect_equal(sort(list.files(folder)), c("one.png", "three.svg", "two.svg"))
})

test_that("tips carry the values and names of the data download", {
  hl_use(brand = FALSE)
  bars <- interactive_targets(hl_bars(data.frame(c = c("a", "b"), g = c("x", "y"), v = c(1, 2)), "c", "v", by = "g",
                                      title = "Cases: per/unit"), size = "onehalf")
  expect_equal(bars$csv, list(series = "Series", value = "Value", download = "Download data (CSV)",
                              file = "Cases- per-unit.csv", decimal = ".", separator = ","))
  expect_equal(unlist(bars$series[[1]]$columns), c("Category", "Value"))
  expect_equal(unlist(bars$series[[1]]$tips[[1]]$values), c("a", "1"))
  points <- interactive_targets(hl_scatter(data.frame(x = c(1, 2, 3, 4), y = c(2, 3, 5, 4)), "x", "y",
                                           x_title = "Dose", y_title = "Effect"), size = "onehalf")
  expect_equal(unlist(points$series[[1]]$columns), c("Dose", "Effect"))
  expect_equal(unlist(points$series[[1]]$tips[[1]]$values), c("1", "2"))
  hl_use(brand = FALSE, locale = "de")
  on.exit(hl_use(brand = FALSE, locale = "en"))
  german <- interactive_targets(hl_bars(data.frame(c = "a", v = 1.5), "c", "v"), size = "onehalf")$csv
  expect_equal(c(german$separator, german$decimal), c(";", ","))
  expect_equal(c(german$series, german$download), c("Reihe", "Daten herunterladen (CSV)"))
})

test_that("a download is named after its title", {
  expect_equal(csv_file('A/B: "x" <y>'), "A-B- -x- -y.csv")
  expect_equal(csv_file(NULL), "data.csv")
  expect_equal(csv_file("..."), "data.csv")
  expect_equal(csv_file(strrep("x", 100)), paste0(strrep("x", 80), ".csv"))
  expect_equal(csv_file("\u00dcberleben nach Arm"), "\u00dcberleben nach Arm.csv")
})

test_that("the download link can be left out", {
  skip_if_not_installed("svglite")
  hl_use(brand = FALSE)
  plot <- hl_bars(data.frame(c = c("a", "b"), v = c(1, 2)), "c", "v")
  folder <- withr::local_tempdir()
  targets <- function(path) {
    html <- paste(readLines(path, warn = FALSE, encoding = "UTF-8"), collapse = "\n")
    block <- strsplit(strsplit(html, 'class="hairline-targets">', fixed = TRUE)[[1]][2], "</script>", fixed = TRUE)
    jsonlite::fromJSON(gsub("\\u003c", "<", block[[1]][1], fixed = TRUE), simplifyVector = FALSE)
  }
  expect_false(is.null(targets(hl_save(plot, file.path(folder, "with.html")))$csv))
  expect_null(targets(hl_save(plot, file.path(folder, "without.html"), download = FALSE))$csv)
  report <- hl_report_add(hl_report("Two"), plot)
  expect_null(targets(hl_report_write(report, file.path(folder, "report.html"), download = FALSE))$csv)
  expect_false(is.null(targets(hl_report_write(report, file.path(folder, "report.html")))$csv))
})

test_that("a report speaks the language of its figures", {
  # A German report written while the session was English was marked English.
  skip_if_not_installed("svglite")
  hl_use(brand = FALSE, locale = "de")
  plot <- hl_bars(data.frame(c = c("a", "b"), v = c(1, 2)), "c", "v")
  hl_use(brand = FALSE, locale = "en")
  path <- file.path(withr::local_tempdir(), "report.html")
  hl_report_write(hl_report_add(hl_report(), plot), path)
  html <- paste(readLines(path, warn = FALSE, encoding = "UTF-8"), collapse = "\n")
  expect_match(html, '<html lang="de">', fixed = TRUE)
  expect_match(html, "<title>Bericht</title>", fixed = TRUE)
  expect_match(report_html(hl_report()), '<html lang="en">', fixed = TRUE)
})

groups_in_panels <- function() {
  data.frame(g = rep(c("A", "A", "B", "B"), 3), v = as.numeric(0:11), f = rep(c("x", "y"), each = 6))
}

test_that("columns is the old name of panel_columns", {
  hl_use(brand = FALSE)
  fresh_deprecations()
  data <- groups_in_panels()
  draws <- list(
    bars = function(...) hl_bars(data, "g", "v", facet = "f", ...),
    scatter = function(...) hl_scatter(transform(data, w = v^2), "v", "w", facet = "f", ...),
    raincloud = function(...) hl_raincloud(data, "g", "v", facet = "f", ...),
    ridgeline = function(...) hl_ridgeline(data, "g", "v", facet = "f", show_n = FALSE, ...)
  )
  for (chart in names(draws)) {
    expect_no_warning(new <- draws[[chart]](panel_columns = 1))
    expect_warning(old <- draws[[chart]](columns = 1), sprintf("hairline: %s: columns = is now panel_columns =", chart),
                   class = "hairline_deprecation")
    expect_equal(hl_layout_report(old)$panels, hl_layout_report(new)$panels)
    expect_no_warning(draws[[chart]](columns = 1))
    expect_error(draws[[chart]](columns = 1, panel_columns = 2), "give panel_columns = alone")
  }
})

test_that("axis_title is the old name of x_title", {
  hl_use(brand = FALSE)
  fresh_deprecations()
  data <- groups_in_panels()
  expect_warning(old <- hl_spread(data, "g", "v", axis_title = "Days", show_n = FALSE),
                 "hairline: spread: axis_title = is now x_title =")
  expect_equal(hl_layout_report(old), hl_layout_report(hl_spread(data, "g", "v", x_title = "Days", show_n = FALSE)))
  expect_warning(hl_likert(data.frame(i = "a", r = c(1, 2, 4, 5)), "i", "r", axis_title = "Share"),
                 "hairline: likert: axis_title = is now x_title =")
})

test_that("spread and ridgeline announce that they will show n", {
  hl_use(brand = FALSE)
  fresh_deprecations()
  data <- groups_in_panels()
  expect_warning(hl_spread(data, "g", "v"), "from hairline 0.7 it writes each group's n by default")
  expect_warning(hl_ridgeline(data, "g", "v"), "from hairline 0.7 it writes each group's n by default")
  fresh_deprecations()
  expect_no_warning(hl_spread(data, "g", "v", show_n = FALSE))
  expect_no_warning(hl_spread(data, "g", "v", stats = c("median", "n")))
  expect_no_warning(hl_ridgeline(data, "g", "v", show_n = TRUE))
  study <- suppressWarnings(hl_study(transform(data, arm = g), group = "arm", variables = "v"))
  expect_no_warning(hl_compare(study, "v"))
})

test_that("a discrete spread counts its axis in whole steps", {
  hl_use(brand = FALSE)
  ratings <- data.frame(item = rep(c("a", "b"), 50), rating = (0:99) %% 10 + 1)
  axis <- spread_axis(1, 10, FALSE, FALSE, whole = TRUE)
  expect_true(all(axis$breaks == round(axis$breaks)))
  expect_no_error(hl_spread(ratings, "item", "rating", discrete = TRUE, show_n = FALSE))
})

test_that("a profile histogram never rises past its axis", {
  layer <- profile_count_reach(c(10, 73, 40))
  expect_equal(max(layer$data$y), 80)
  expect_equal(max(profile_count_reach(c(20))$data$y), 25)
})
