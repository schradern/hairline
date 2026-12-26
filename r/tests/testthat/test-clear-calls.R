# A call that cannot work says what to change, and one that works in part says what it left out.
patients <- data.frame(ward = c("A", "B"), n = c(3, 4), days = c(2, 5))
parts <- data.frame(ward = c("x", "x", "y", "y"), part = c("a", "b", "a", "b"), n = c(4, 6, 3, 5))

test_that("data in another shape is told how to change", {
  expect_error(hl_bars(patients, c("ward", "n")), "takes one column's name; got ward, n.*pivot_longer")
  expect_error(hl_bars(table(patients$ward), "ward"), "must be a data frame")
  expect_error(hl_bars(patients, "wrd"), "wrd")
})

test_that("a missing column lists only the reader's own", {
  message <- conditionMessage(expect_error(hl_donut(patients, "wrd"), "columns: ward, n, days"))
  expect_no_match(message, "Count")
})

test_that("decimal commas are recognised", {
  expect_error(hl_raincloud(data.frame(unit = c("A", "B"), days = c("1,2", "3,4")), "unit", "days"), "decimal comma")
})

test_that("a misspelled order names the groups", {
  for (chart in list(hl_donut, hl_waffle)) {
    expect_error(chart(patients, "ward", "n", order = c("AA", "B")),
                 "order names 'AA', which is not a group in 'ward'; groups: A, B")
  }
})

test_that("a highlight needs groups", {
  expect_error(hl_bars(patients, "ward", "n", highlight = "A"),
               "highlight picks one of the groups, and this chart has none")
  expect_error(hl_bars(parts, "ward", "n", by = "part", highlight = "c"),
               "highlight names 'c', which is not a group; groups: a, b")
})

test_that("colours for no group are named", {
  warned <- caught(hl_bars(parts, "ward", "n", by = "part", colors = c(aa = "#0a6ddd")))$warned
  expect_identical(warned, "hairline: colors names aa, none of which is a group here (a, b), so it changes nothing")
})

test_that("one colour colours a chart without groups", {
  drawn <- ggplot2::layer_data(hl_bars(patients, "ward", "n", colors = "#a03e2d"))
  expect_true(any(tolower(drawn$fill) == "#a03e2d"))
})

test_that("labels is a switch", {
  expect_error(hl_bars(patients, "ward", "n", labels = c(A = "Ward A")), "labels must be TRUE or FALSE")
})

test_that("text on a time axis says how to read it", {
  expect_error(hl_timeseries(data.frame(month = c("Jan", "Feb"), n = 1:2), "month", "n"),
               "'month' has 'Jan', which is neither a number nor an ISO date")
})

test_that("a Likert scale read from the answers is said aloud", {
  answers <- data.frame(question = "Q", rating = c(2, 3, 4, 4))
  expect_match(caught(hl_likert(answers, "question", "rating"))$warned[1], "the scale is read from the answers, 2 to 4")
  expect_length(caught(hl_likert(answers, "question", "rating", levels = 1:5))$warned, 0)
})

test_that("intervals need both ends", {
  stays <- data.frame(place = "A", start = "2026-01-05 08:00", end = c("2026-01-05 10:00", NA))
  expect_error(hl_lanes(stays, "place", "start", "end"), "row 2 has no 'end'")
  expect_error(hl_levels(stays, "start", end = "end"), "row 2 has no 'end'")
})

test_that("a place has one position", {
  places <- data.frame(name = "St. Mary", lon = c(13.4, 8.7), lat = c(52.5, 50.1), n = c(30, 40))
  expect_error(hl_map(points = places, value = "n"), "St. Mary")
  expect_error(hl_map(points = transform(places, lon = c(13.4, NA)), value = "n"), "St. Mary")
})

test_that("levels draws without groups", {
  staff <- data.frame(start = c("2026-01-05 08:00", "2026-01-05 09:00"),
                      end = c("2026-01-05 12:00", "2026-01-05 10:00"))
  expect_true("2" %in% drawn_texts(hl_levels(staff, "start", end = "end")))
})

test_that("a header shows for a series without groups", {
  texts <- drawn_texts(hl_timeseries(data.frame(x = 1:3, y = c(1, 2, 9)), "x", "y"))
  expect_true(any(startsWith(texts, "Mean")))
})

test_that("effects above zero ask whether they are ratios", {
  made <- caught(hl_study(data.frame(age = c(61, 72, 55, 48))))
  study <- made$result
  expect_equal(made$warned, "hairline: study: 1 warning; print the study to read it")
  table <- data.frame(study = c("Age", "Sex"), estimate = c(1.4, 0.8), low = c(1.1, 0.5), high = c(1.8, 1.3))
  asked <- caught(hl_effects(study, table))
  expect_match(asked$warned, "no measure says whether these are ratios", fixed = TRUE, all = FALSE)
  expect_equal(asked$result$numbers$scale, "difference")
  expect_match(caught(hl_effects(study, table, measure = "effect"))$warned,
               "measure 'effect' does not say whether these are ratios", fixed = TRUE, all = FALSE)
  for (ratio in c(TRUE, FALSE)) {
    told <- caught(hl_effects(study, table, ratio = ratio))
    expect_length(told$warned, 0)
    expect_equal(told$result$numbers$scale, if (ratio) "ratio" else "difference")
  }
})
