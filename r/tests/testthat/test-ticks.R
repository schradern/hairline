seconds_since_1970 <- function(text) as.numeric(as.POSIXct(text, tz = "UTC", tryFormats = c(
  "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d")))

test_that("date ticks and their labels match the shared fixture", {
  for (case in read_fixture("date_ticks.json")) {
    ticks <- date_breaks(seconds_since_1970(case$low), seconds_since_1970(case$high), case$daily)
    expect_equal(ticks, as.numeric(unlist(case$ticks)), label = case$low)
    for (locale in names(case$labels)) {
      expect_equal(date_labels(ticks, locale), as.character(unlist(case$labels[[locale]])), label = case$low)
    }
  }
})

test_that("years are whole numbers of this age", {
  expect_true(are_years(c(2019, 2020, 2021)))
  expect_true(are_years(c(1994, NA, 2024)))
  expect_false(are_years(c(2020, 2020)))
  expect_false(are_years(c(2019.5, 2021)))
  expect_false(are_years(c(12, 2021)))
  expect_false(are_years(c("2019", "2020")))
})
