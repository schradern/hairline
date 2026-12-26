# Figures show the numbers their data support: shares, missing values, intervals and the tests behind a p value.
shares <- data.frame(ward = c("x", "x", "y", "y"), part = c("a", "b", "a", "b"), share = c(0.4, 0.6, 0.3, 0.5))
rates <- data.frame(unit = c("A", "B"), rate = c(0.21, 0.34))
stacked <- function(data) hl_bars(data, "ward", "share", by = "part", stacked = TRUE, percent = TRUE)

test_that("pooling matches the shared fixture", {
  for (case in read_fixture("statistics.json")$pooled) {
    found <- pool_studies(unlist(case$estimate), unlist(case$low), unlist(case$high), case$method, case$ratio)
    for (key in c("estimate", "low", "high", "tau2", "q", "p", "i2")) {
      expect_equal(found[[key]], case$pooled[[key]], tolerance = 1e-9, label = paste(case$method, key))
    }
  }
})

test_that("random effects agree with metafor", {
  skip_if_not_installed("metafor")
  for (case in Filter(function(case) case$method == "random", read_fixture("statistics.json")$pooled)) {
    to_scale <- if (case$ratio) log else identity
    back <- if (case$ratio) exp else identity
    ends <- lapply(case[c("estimate", "low", "high")], function(values) to_scale(unlist(values)))
    fit <- metafor::rma(yi = ends$estimate, sei = (ends$high - ends$low) / (2 * stats::qnorm(0.975)),
                        control = list(stepadj = 0.5, maxiter = 10000))
    expect_equal(case$pooled$tau2, fit$tau2, tolerance = 1e-4)
    expect_equal(case$pooled$i2, fit$I2 / 100, tolerance = 1e-4)
    expect_equal(c(case$pooled$estimate, case$pooled$low, case$pooled$high), back(c(fit$b, fit$ci.lb, fit$ci.ub)),
                 tolerance = 1e-5)
  }
})

test_that("a proportion's interval stays between zero and one", {
  for (case in read_fixture("statistics.json")$wilson) {
    found <- wilson_interval(case$events, case$count)
    expect_equal(as.numeric(found), as.numeric(unlist(case$interval)), tolerance = 1e-9)
    expect_true(all(found >= 0 & found <= 1))
  }
})

test_that("the rank-sum p of large groups does not overflow", {
  p <- rank_sum_p(seq_len(70000) %% 101, seq_len(60000) %% 103)
  expect_true(is.finite(p) && p >= 0 && p <= 1)
})

test_that("given shares are written as given", {
  expect_true(all(c("21%", "34%") %in% drawn_texts(hl_bars(rates, "unit", "rate", percent = TRUE))))
})

test_that("percent bars refuse percentages and repeated rows", {
  expect_error(hl_bars(transform(rates, rate = c(21, 34)), "unit", "rate", percent = TRUE),
               "percent = TRUE draws shares from 0 to 1, and 'A' has 21")
  expect_error(hl_bars(rbind(rates, rates), "unit", "rate", percent = TRUE),
               "'A' has 2 rows in 'rate', which would be added up")
})

test_that("stacked shares that leave a gap are named", {
  warned <- caught(stacked(shares))$warned
  expect_length(warned, 1)
  expect_match(warned, "the shares of 'y' add up to 0.80, not 1", fixed = TRUE)
  expect_length(caught(stacked(transform(shares, share = c(0.4, 0.6, 0.33, 0.66))))$warned, 0)
  expect_length(caught(stacked(transform(shares, share = c(4, 6, 3, 5))))$warned, 0)
})

test_that("a missing part is not filled by the others", {
  expect_error(stacked(transform(shares, share = c(0.4, 0.6, 0.3, NA))),
               "'share' is missing for 'y', 'b', so the shares of the others")
})

test_that("a percent reference is a share like the values", {
  drawn <- function(reference) caught(hl_dotplot(rates, "unit", "rate", percent = TRUE, reference = reference))
  expect_length(drawn(0.3)$warned, 0)
  expect_match(drawn(30)$warned[1], "write 0.3 for 30%", fixed = TRUE)
})

test_that("values far above one are questioned as percent", {
  warned <- caught(hl_dotplot(transform(rates, rate = c(45, 60)), "unit", "rate", percent = TRUE))$warned
  expect_match(warned[1], "percent = TRUE reads 'rate' as shares (0.12 is 12%), but its median is 52.5", fixed = TRUE)
})

test_that("small and nearly whole parts keep their side", {
  texts <- drawn_texts(hl_donut(data.frame(route = c("Home", "Rare"), n = c(1000, 1)), "route", "n"))
  expect_true(all(c("<1%", ">99%") %in% texts) && !any(c("0%", "100%") %in% texts))
})

test_that("a total names the values it lacks", {
  partial <- data.frame(unit = c("ICU", "ICU", "Ward", "Ward"), `next` = c("Home", "Home", "Home", "Away"),
                        n = c(5, NA, 3, 4), check.names = FALSE)
  draws <- list(function(data) hl_bars(data, "unit", "n"), function(data) hl_donut(data, "unit", "n"),
                function(data) hl_waffle(data, "unit", "n"),
                function(data) hl_partition(data, c("unit", "next"), "n"),
                function(data) hl_sankey(data, c("unit", "next"), "n"),
                function(data) hl_arcs(data, "unit", "next", "n"))
  for (draw in draws) {
    expect_match(caption_of(draw(partial)), "ICU")
    expect_identical(caption_of(draw(stats::na.omit(partial))), "")
  }
})

test_that("a group without values is named", {
  data <- data.frame(unit = rep(c("a", "b", "c"), c(10, 10, 3)), days = c(0:19, NA, NA, NA))
  for (draw in list(hl_raincloud, hl_spread, hl_ridgeline)) {
    expect_identical(caption_of(draw(data, "unit", "days", show_n = TRUE)), "Not shown (no value): c.")
  }
})

test_that("brackets name their test once", {
  data <- data.frame(unit = rep(c("A", "B", "C"), each = 10), days = 0:29 %% 7 + rep(c(0, 1, 3), each = 10))
  note <- function(...) caption_of(hl_raincloud(..., "unit", "days", comparisons = "all"))
  expect_identical(note(data), "p from the Wilcoxon rank-sum test. Not adjusted for multiple comparisons.")
  expect_identical(note(data[data$unit < "C", ]), "p from the Wilcoxon rank-sum test.")
  own <- hl_raincloud(data, "unit", "days", comparisons = list(c("A", "B", "p = 0.1")))
  expect_identical(caption_of(own), "")
})

test_that("survival bands name a level other than 95%", {
  skip_if_not_installed("survival")
  data <- data.frame(months = 1:8, died = c(1, 0, 1, 1, 0, 1, 1, 0))
  bands <- function(level) hl_kaplan_meier(survival::survfit(survival::Surv(months, died) ~ 1, data, conf.int = level))
  expect_identical(caption_of(bands(0.95)), "")
  expect_match(bands(0.95)@meta$hairline_description, "Bands: 95% CI.", fixed = TRUE)
  expect_identical(caption_of(bands(0.5)), "Bands: 50% CI.")
  expect_identical(caption_of(bands(0.975)), "Bands: 97.5% CI.")
})

test_that("PRISMA counts reports and studies apart", {
  counts <- list(identified = 110, screened = 110, excluded = 0, assessed = 110, excluded_reasons = list(a = 85),
                 reports = 25, included = 20)
  drawn <- function(...) caught(hl_prisma(utils::modifyList(counts, list(...))))$warned
  expect_length(drawn(), 0)
  expect_identical(drawn(reports = 24), "hairline: prisma: reports 24 is not assessed 110 minus excluded 85")
  expect_match(drawn(included = 30)[1], "included 30 studies cannot come from only 25 reports")
})

test_that("correlations from fewer rows say so", {
  data <- withr::with_seed(2, data.frame(age = rnorm(40), lactate = rnorm(40), sofa = c(rnorm(10), rep(NA, 30))))
  expect_match(caption_of(caught(hl_correlation(data))$result), "of 40")
  expect_no_match(caption_of(hl_correlation(data[c("age", "lactate")])), "of 40")
})

test_that("shown decimals can be set", {
  data <- data.frame(arm = rep(c("Iron", "Placebo"), each = 5),
                     hb = c(12.1, 12.4, 12.6, 12.9, 13.1, 11.2, 11.5, 11.6, 11.8, 12.0))
  expect_true(any(grepl("12.6", drawn_texts(hl_raincloud(data, "arm", "hb", stats = "median", digits = 1)),
                        fixed = TRUE)))
  expect_error(hl_raincloud(data, "arm", "hb", digits = -1), "digits must be a whole number of 0 or more")
})
