cases <- function() read_fixture("statistics.json")
numbers <- function(values) as.numeric(unlist(values))

test_that("rank-sum, log-rank, fit and correlation match the shared fixture", {
  fixture <- cases()
  expect_equal(rank_sum_p(numbers(fixture$rank_sum$x), numbers(fixture$rank_sum$y)), fixture$rank_sum$p,
               tolerance = 1e-9)
  lr <- fixture$logrank
  result <- logrank_test(numbers(lr$time), numbers(lr$event), unlist(lr$group))
  expect_equal(result$chisq, lr$chisq, tolerance = 1e-9)
  expect_equal(result$p, lr$p, tolerance = 1e-9)
  fit <- linear_fit(numbers(fixture$fit$x), numbers(fixture$fit$y))
  for (key in c("slope", "intercept", "slope_se", "t")) expect_equal(fit[[key]], fixture$fit[[key]], tolerance = 1e-9)
  band <- fit_band(fit, c(0, 5, 10))
  expect_equal(c(band$centre, band$low, band$high), numbers(fixture$fit$band), tolerance = 1e-9)
  expect_equal(pearson_test(numbers(fixture$fit$x), numbers(fixture$fit$y)), numbers(fixture$pearson),
               tolerance = 1e-7)
  expect_equal(pearson_test(numbers(fixture$fit$x), numbers(fixture$fit$y), "spearman"), numbers(fixture$spearman),
               tolerance = 1e-7)
  expect_equal(egger_p(numbers(fixture$egger$estimate), numbers(fixture$egger$se)), fixture$egger$p, tolerance = 1e-9)
})

test_that("p values are formatted like the Python package", {
  for (case in cases()$format_p) expect_equal(format_p(case$value, case$locale), case$text)
})

test_that("the log-rank test matches survival::survdiff", {
  skip_if_not_installed("survival")
  lr <- cases()$logrank
  data <- data.frame(time = numbers(lr$time), event = numbers(lr$event), group = unlist(lr$group))
  expected <- survival::survdiff(survival::Surv(time, event) ~ group, data)
  expect_equal(logrank_test(data$time, data$event, data$group)$chisq, expected$chisq, tolerance = 1e-9)
})

test_that("the rank-sum test is exact for small samples without ties", {
  expect_equal(rank_sum_p(c(1, 2), c(3, 4)), stats::wilcox.test(c(1, 2), c(3, 4))$p.value)
  expect_equal(rank_sum_p(1:6, 7:9), 0.0238095238095238)
  expect_equal(rank_sum_p(1:5, 6:11), 0.00432900432900433)
  expect_equal(rank_sum_p(c(1, 2), c(3, 4)), rank_sum_p(c(3, 4), c(1, 2)))
  expect_equal(rank_sum_interval_rank(8, 7), 11)
  expect_equal(rank_sum_interval_rank(2, 2), 0)
  expect_true(is.nan(shift_difference(c(1, 2), c(3, 4))$low))
})

test_that("the rank-sum test is exact given ties", {
  # R 4.6: wilcox.test(..., conf.int = TRUE) on small samples with ties; written out, as older R approximates here.
  expect_equal(rank_sum_p(c(1, 2, 2, 3), c(2, 5, 6)), 8 / 35)
  expect_equal(rank_sum_p(c(2, 5, 6), c(1, 2, 2, 3)), 8 / 35)
  expect_equal(rank_sum_p(c(11, 12, 12), c(12, 12, 12)), 1)
  found <- shift_difference(c(3, 5, 5, 6, 8, 9, 9, 11), c(1, 2, 2, 4, 5, 5, 7))
  expect_equal(c(found$p, found$low, found$high), c(0.0245532245532247, 1, 6))
  small <- shift_difference(c(1, 2, 2, 3), c(2, 5, 6))
  expect_true(is.nan(small$low) && is.nan(small$high))
})

test_that("the rank-sum test keeps the normal approximation for large samples", {
  expect_equal(rank_sum_p(0:49, 50:52), stats::wilcox.test(0:49, 50:52, exact = FALSE)$p.value)
})
