# The phone layout of the HTML export (phone.R), as python/tests/test_phone.py.

sized_plot <- function(plot, size = "double") {
  plot <- plot_for_size(plot, size)
  list(plot = plot, size_mm = fitted_size_mm(plot, figure_size_mm(size, NULL, plot@meta$hairline_height_mm)))
}

phone_of <- function(plot, size = "double") {
  sized <- sized_plot(plot, size)
  phone_size_mm(sized$plot, sized$size_mm)
}

stays <- function() data.frame(unit = rep(c("A", "B"), each = 20), days = c(1:20, 3:22))

crowded_bars <- function() {
  names <- c("Pneumonia", "Sepsis", "Stroke", "Trauma", "Cardiac arrest", "Pancreatitis")
  frame <- data.frame(diagnosis = rep(names, each = 2), sex = rep(c("F", "M"), 6), n = 1:12)
  # The direction follows `size`: at this one the names stand side by side.
  hl_bars(frame, "diagnosis", "n", by = "sex", size = "double")
}

test_that("a wide figure gets the narrowest clean width and keeps its height", {
  hl_use(brand = FALSE)
  skip_if_not_installed("svglite")
  plot <- hl_raincloud(stays(), "unit", "days")
  expect_equal(phone_of(plot), c(90, sized_plot(plot)$size_mm[2]), tolerance = 0.01)
})

test_that("figures that are narrow already, refuse the width or place their labels have none", {
  hl_use(brand = FALSE)
  skip_if_not_installed("svglite")
  expect_null(phone_of(hl_raincloud(stays(), "unit", "days"), "single"))
  expect_null(phone_of(crowded_bars()))
  expect_null(phone_of(hl_map(center = c(10, 50), rings = 50)))
})

test_that("the export carries both layouts, saying the same, or the full one alone", {
  hl_use(brand = FALSE)
  skip_if_not_installed("svglite")
  written <- function(plot) {
    path <- hl_save(plot, tempfile(), formats = "html", size = "double")
    html <- paste(readLines(path, encoding = "UTF-8", warn = FALSE), collapse = "\n")
    block <- strsplit(strsplit(html, 'class="hairline-targets">', fixed = TRUE)[[1]][2], "</script>", fixed = TRUE)
    list(html = html, targets = jsonlite::fromJSON(block[[1]][1], simplifyVector = FALSE))
  }
  both <- written(hl_raincloud(stays(), "unit", "days"))$targets
  texts <- function(targets) lapply(targets$series, function(series) lapply(series$tips, `[[`, "text"))
  expect_lt(both$phone$width, both$width)
  expect_equal(texts(both$phone), texts(both))
  expect_null(both$phone$csv)
  expect_null(written(crowded_bars())$targets$phone)
})

test_that("the phone layout has ids of its own", {
  expect_equal(own_ids("<clipPath id='a'/><g clip-path='url(#a)'/><use href=\"#b\"/>"),
               "<clipPath id='phone-a'/><g clip-path='url(#phone-a)'/><use href=\"#phone-b\"/>")
})
