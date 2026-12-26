# How the charts write their numbers: every number of a figure agrees with the others and with the data. The same
# cases as python/tests/test_written_numbers.py.

tips_of <- function(plot) {
  unlist(lapply(interactive_targets(plot)$series, function(series) vapply(series$tips, `[[`, "", "text")),
         use.names = FALSE)
}

description_of <- function(plot) plot@meta$hairline_description

stats_of <- function(plot) lapply(unname(plot@meta$hairline_headers), function(header) header$stats)

values_frame <- function(values) {
  data.frame(arm = rep(names(values), lengths(values)), v = unlist(values, use.names = FALSE))
}

# The rules

test_that("a number is written as given", {
  expect_equal(vapply(c(12.5, 25, 0.125, 1 / 3, 8.1e-12, 0), given_places, numeric(1)), c(1, 0, 3, 3, 13, 0))
})

test_that("whole numbers with float noise are whole", {
  expect_true(is_whole(c(0.35 * 60, 30)))
  expect_false(is_whole(c(0.35 * 61, 30)))
  expect_false(is_whole(numeric()))
  expect_false(is_whole(c(1, NA)))
  expect_true(takes_halves(c(5, 7)))
  expect_false(takes_halves(c(5.5, 7)))
  # Whole percentages keep a decimal only below 10%, where other percentages have one too.
  expect_true(takes_halves(c(5, 7, 8), coarse = TRUE))
  expect_false(takes_halves(c(15, 17, 18), coarse = TRUE))
})

test_that("a part never reads as nothing or all", {
  written <- mapply(part_text, c(0.004, 0.996, 0.0004, 0.9997, 0, 1, 0.083), c(0, 0, 1, 1, 1, 1, 1),
                    MoreArgs = list(locale = "en"))
  expect_equal(written, c("<1%", ">99%", "0.04%", "99.97%", "0.0%", "100.0%", "8.3%"))
})

test_that("a sum that cancels is zero", {
  expect_equal(settled(0.1 + 0.2 - 0.3, 0.6), 0)
  expect_equal(settled(c(0.05, NA), c(240, NA)), c(0.05, NA))
})

# Bars

test_that("bars draw values near nothing", {
  plot <- hl_bars(data.frame(g = c("A", "B"), v = c(4.1e-10, 3.2e-10)), "g", "v")
  expect_match(description_of(plot), "Highest: A (0.00000000041); lowest: B (0.00000000032)", fixed = TRUE)
})

test_that("a panel total is never a false zero", {
  data <- data.frame(site = rep(c("Ear", "Eye"), each = 2), g = rep(c("A", "B"), 2), v = c(0.03, 0.02, 120.4, 260.1))
  expect_equal(unlist(stats_of(hl_bars(data, "g", "v", facet = "site", scales = "shared")), use.names = FALSE),
               c("0.05", "381"))
})

test_that("a stack that cancels totals zero", {
  data <- data.frame(w = rep(c("A", "B"), each = 3), g = rep(c("x", "y", "z"), 2),
                     v = c(0.1, 0.2, -0.3, 0.4, 0.5, -0.2))
  plot <- hl_bars(data, "w", "v", by = "g", stacked = TRUE)
  expect_match(description_of(plot), "lowest: A (0.00)", fixed = TRUE)
  labels <- unlist(lapply(ggplot2::ggplot_build(plot)@data, function(layer) as.character(layer$label)))
  expect_true(all(c("0.00", "0.70") %in% labels))
})

test_that("percent tooltips never read nothing or all", {
  data <- data.frame(g = c(rep("A", 499), "B"), one = 1)
  expect_setequal(tips_of(hl_bars(data, "g", percent = TRUE)), c("Count by g: A, >99%", "Count by g: B, <1%"))
  given <- data.frame(g = c("A", "B", "C"), v = c(0.083, 0.041, 0.0004))
  expect_setequal(tips_of(hl_bars(given, "g", "v", percent = TRUE)),
                  c("V by g: A, 8.3%", "V by g: B, 4.1%", "V by g: C, 0.04%"))
})

test_that("a missing combination has no tooltip and a counted one is zero", {
  given <- data.frame(u = c("ICU", "Ward", "Ward"), s = c("F", "F", "M"), v = c(3, 4, 5))
  expect_setequal(tips_of(hl_bars(given, "u", "v", by = "s")), c("F: ICU, 3", "F: Ward, 4", "M: Ward, 5"))
  counted <- data.frame(u = c("A", "A", "B"), s = c("x", "y", "x"))
  expect_match(description_of(hl_bars(counted, "u", by = "s")), "lowest: B · y (0)", fixed = TRUE)
})

test_that("shares of respondents need no facet", {
  data <- data.frame(id = c(1, 1, 2, 3), answer = c("A", "B", "A", "A"))
  expect_match(description_of(hl_bars(data, "answer", respondents = "id")), "Highest: A (100%); lowest: B (33%)",
               fixed = TRUE)
})

test_that("lying bars reach billions, and names given to a number axis still wrap", {
  skip_if_not_installed("svglite")
  data <- data.frame(g = c("A", "B"), v = c(1.2e9, 2.4e9))
  path <- withr::local_tempfile(fileext = ".svg")
  expect_no_error(hl_save(hl_bars(data, "g", "v", horizontal = TRUE), path))
  expect_true(file.exists(path))
  named <- ggplot2::ggplot(data.frame(x = 0:1, y = 1:2), ggplot2::aes(x, y)) + ggplot2::geom_point() +
    ggplot2::labs(title = "Named") + theme_hairline() +
    scale_x_hairline(breaks = 0:1, labels = c(strrep("Unbreakable", 12), "B"))
  expect_error(hl_save(named, path), "do not fit side by side")
})

# Dot plot

sites <- function() {
  data.frame(site = rep(c("North", "East"), each = 2), arm = rep(c("A", "B"), 2), rate = c(0.41, 0.32, 0.27, 0.36),
             size = c(20, 15, 18, 8))
}

test_that("each row has its own n", {
  shown <- drawn_texts(hl_dotplot(sites(), "arm", "rate", n = "size", facet = "site"))
  expect_true(all(c("A (n = 20)", "B (n = 15)", "A (n = 18)", "B (n = 8)") %in% shown))
})

test_that("min_n looks at each row", {
  plot <- hl_dotplot(sites(), "arm", "rate", n = "size", facet = "site", min_n = 10)
  expect_match(caption_of(plot), "Not shown (under 10): East · B.", fixed = TRUE)
  shown <- drawn_texts(plot)
  expect_true("B (n = 15)" %in% shown)
  expect_false("B (n = 8)" %in% shown)
})

# Clip captions

test_that("a clip caption states its limit", {
  cases <- list(list(1:10, c(-Inf, 9.55), 0.95, FALSE, "1 value above 9.6 not drawn"),
                list(1:10, c(-Inf, 7.5), c(NA, 7.5), FALSE, "3 values above 7.5 not drawn"),
                list(c(12.5, 40.2, 71.9), c(-Inf, 30.25), c(NA, 30.25), FALSE, "2 values above 30.25 not drawn"),
                list(c(2e-12, 5e-12, 9e-12), c(-Inf, 8.1e-12), 0.9, FALSE,
                     "1 value above 0.0000000000081 not drawn"),
                list(c(0.21, 0.35, 0.62), c(0.25, 0.55), c(0.25, 0.55), TRUE, "2 values outside 25%–55% not drawn"))
  for (case in cases) {
    written <- clip_caption(case[[1]], case[[2]], case[[3]], FALSE, "en", percent = case[[4]])
    expect_match(written, case[[5]], fixed = TRUE)
    expect_null(clip_caption(case[[1]], c(-Inf, Inf), case[[3]], FALSE, "en", percent = case[[4]]))
  }
})

test_that("a clip caption counts only the groups drawn", {
  data <- values_frame(list(a = c(12.1, 12.9, 13.4, 14.8), b = c(12.5, 13.1, 13.9, 14.2),
                            c = c(30.5, 31.2, 32.8, 33.1)))
  data$day <- rep(1:4, 3)
  expected <- "1 value above 14.5 not drawn"
  expect_match(caption_of(hl_raincloud(data, "arm", "v", order = c("a", "b"), clip = c(NA, 14.5))), expected)
  series <- hl_timeseries(data, "day", "v", by = "arm", order = c("a", "b"), clip = c(NA, 14.5))
  expect_match(caption_of(series), expected)
  expect_equal(sum(is.na(series@data$.y)), 1)
})

# Set decimals and series

test_that("set decimals reach every number of a raincloud", {
  found <- tips_of(hl_raincloud(values_frame(list(A = c(12.1, 12.4, 12.6, 12.9, 13.1))), "arm", "v", digits = 0))
  expect_match(found[1], "A: Median 13, IQR 12–13, n 5", fixed = TRUE)
  expect_equal(found[-1], c("A: 12", "A: 12", "A: 13", "A: 13", "A: 13"))
})

test_that("set decimals reach every number of a time series", {
  plot <- hl_timeseries(data.frame(day = 1:3, v = c(12.1, 12.4, 12.6)), "day", "v", window = 1, digits = 0)
  expect_match(description_of(plot), "From 12 (1) to 13 (3)", fixed = TRUE)
  expect_true(all(c("V over time: 1, 12", "V over time: 2, 12", "V over time: 3, 13") %in% tips_of(plot)))
})

test_that("a flat series with a threshold at its value is drawn", {
  skip_if_not_installed("svglite")
  plot <- hl_timeseries(data.frame(day = 1:4, v = 0.3), "day", "v", window = 2, threshold = 0.3)
  expect_true(all(c("0.20", "0.40") %in% drawn_texts(plot)))
  expect_equal(nice_breaks(13, 13.000000000000004), nice_breaks(13, 13))
})

test_that("a threshold is written as given", {
  data <- data.frame(day = 1:5, v = c(12.1, 12.4, 12.6, 12.9, 13.1))
  plot <- hl_timeseries(data, "day", "v", threshold = 12.5, stats = "share_above")
  expect_equal(stats_of(plot)[[1]], c("≥ 12.5" = "60%"))
  shares <- transform(data, v = v / 100)
  plot <- hl_timeseries(shares, "day", "v", threshold = 0.125, percent = TRUE, stats = "share_above")
  expect_equal(stats_of(plot)[[1]], c("≥ 12.5%" = "60%"))
})

test_that("clipped series keep the decimals of every value", {
  data <- data.frame(day = 1:8, v = c(13, 14, 15, 16, 13, 14, 15, 30.5))
  plot <- hl_timeseries(data, "day", "v", clip = c(NA, 20), clip_stats = TRUE, stats = "median")
  expect_equal(stats_of(plot)[[1]], c(Median = "14.0"))
})

spread_pairs <- function(data, ...) {
  pairs <- spread_spec(data, "arm", "v", ...)$rows[[1]]$pairs
  stats::setNames(vapply(pairs, `[`, "", 2), vapply(pairs, `[`, "", 1))
}

test_that("float noise does not take the half from a median", {
  data <- values_frame(list(A = c(0.05 * 100, 0.06 * 100, 0.07 * 100, 0.08 * 100)))
  expect_equal(spread_pairs(data)[["Median"]], "6.5")
})

test_that("small whole percentages keep a decimal in their mean", {
  data <- values_frame(list(A = c(0.05, 0.06, 0.07, 0.08, 0.07)))
  expect_equal(spread_pairs(data, percent = TRUE, stats = c("median", "mean")), c(Median = "7%", Mean = "6.6%"))
})

# Grids and flows

test_that("a value axis writes the decimals its step needs", {
  texts <- function(breaks, percent) {
    vapply(surface_height_ticks(breaks, range(breaks), 1, percent), `[[`, "", "text")
  }
  expect_equal(texts(c(0.10, 0.125, 0.15, 0.175, 0.20), TRUE), c("10.0%", "12.5%", "15.0%", "17.5%", "20.0%"))
  expect_equal(texts(c(1, 1.25, 1.5, 1.75, 2), FALSE), c("1.00", "1.25", "1.50", "1.75", "2.00"))
  expect_equal(texts(c(0, 5, 10), FALSE), c("0", "5", "10"))
})

test_that("grid axes write places as given or round ones", {
  ticks <- function(values) vapply(grid_inner_ticks(values, identity), `[[`, "", "text")
  expect_equal(ticks(c(1.25, 2.5, 3.75)), c("1.25", "2.50", "3.75"))
  expect_equal(ticks(c(0.00125, 0.0025, 0.00375)), c("0.002", "0.003"))
  expect_equal(ticks(c(0.333333, 0.666667, 1)), c("0.4", "0.6", "0.8", "1.0"))
  expect_equal(grid_place_texts(c(1e-10, 2e-10, 3e-10)), c("0.00000000010", "0.00000000020", "0.00000000030"))
})

test_that("margins of cells of both signs keep their value", {
  rows <- function(grid) unlist(heatmap_margin_spec(grid, "mean", FALSE, "heatmap")$texts$rows)
  expect_equal(rows(abs(rbind(c(60.5, -41.2, 12.1), c(-58.9, 42.4, -10.7)))), c("38", "37"))
  expect_equal(rows(rbind(c(60.5, -59.2, 0.1), c(-60.1, 60.4, 0.2))), c("0.47", "0.17"))
})

test_that("a small flow is no zero at its node", {
  layers <- data.frame(s = c("a", "b", "c"), t = c("x", "y", "z"), n = c(12.4, 13.1, 0.04))
  expect_true("c: 0.04" %in% tips_of(hl_sankey(layers, c("s", "t"), "n")))
  data <- data.frame(s = c("m", "k", "v"), t = c("k", "v", "m"), n = c(12.4, 13.1, 0.04))
  expect_true("v → m: 0.04" %in% tips_of(hl_arcs(data, "s", "t", "n")))
})

test_that("an arc key rounds half of its largest link up", {
  spec <- arcs_spec(data.frame(s = c("A", "B"), t = c("B", "C"), v = c(12.4, 13.1)), "s", "t", "v")
  expect_equal(vapply(spec$key, `[[`, "", "text"), c("6.6", "12.4", "13.1"))
})

test_that("map rings are written as given", {
  plot <- hl_map(center = c(9.48, 51.31), center_name = "Kassel", rings = c(12.5, 25, 50))
  expect_match(description_of(plot), "12.5, 25, 50 km", fixed = TRUE)
})

# Study

test_that("a study writes set decimals everywhere", {
  data <- data.frame(arm = rep(c("A", "B"), each = 4), pain = c(1, 2, 3, 4, 2, 3, 4, 6))
  study <- suppressWarnings(hl_study(data, group = "arm", digits = c(pain = 0)))
  found <- hl_distribution(study, "pain")
  expect_match(found$text, "A 3 (2–3) and B 4 (3–5)", fixed = TRUE)
  expect_match(description_of(found$figure), "A (3)", fixed = TRUE)
  expect_error(hl_study(data, group = "arm", digits = 0), "study: digits names each variable's decimals")
})

test_that("a profile tile and its table agree", {
  data <- data.frame(arm = rep(c("A", "B", "C"), each = 4), pain = c(1, 2, 4, 5, 2, 3, 4, 6, 2.5, 3.5, 4.5, 1.5))
  study <- suppressWarnings(hl_study(data, group = "arm", order = c("A", "B")))
  tile <- hl_profile(study)$figure@meta$hairline_rows$plots[[1]]
  written <- stats_of(tile)[[1]]
  expect_equal(unname(written), hl_describe(study)$table[["Overall"]][2])
})

test_that("a profile names bins apart", {
  expect_equal(profile_bin_text(10.75, 0.25, FALSE, 0), "10.75 to under 11.00")
  expect_equal(profile_bin_text(60, 5, TRUE, 0), "60 to under 65")
  expect_equal(profile_bin_text(3.5, 1, TRUE, 0), "4")
})

test_that("rows without a date do not decide the decimals", {
  data <- data.frame(arm = "A", day = c("2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04", NA),
                     pain = c(3, 4, 4, 6, 2.5))
  table <- hl_over_time(suppressWarnings(hl_study(data, group = "arm")), "day", "pain")$table
  expect_equal(unname(unlist(table[1, 3:4])), c("4.3 (1.3)", "4 (3.8–4.5)"))
})

# Tables

test_that("a table takes decimals for some columns", {
  spec <- table_spec(data.frame(hb = c(12.1, 13.4), bmi = c(22.1, 25.6)), digits = c(hb = 0))
  expect_equal(lapply(spec$rows, unname), list(c("12", "22.1"), c("13", "25.6")))
})
