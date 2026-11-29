# The base pdf() device, the default of Rscript and R CMD check, knows only the fonts in its own database.

test_that("a plot prints on the base pdf() device, in Helvetica, with one warning", {
  hl_use(brand = FALSE)
  hairline_state$base_device_warned <- NULL
  plot <- ggplot2::ggplot(datasets::mtcars, ggplot2::aes(wt, mpg)) + ggplot2::geom_point() +
    ggplot2::labs(title = "Fuel use by weight") + theme_hairline()
  grDevices::pdf(withr::local_tempfile(fileext = ".pdf"))
  on.exit(grDevices::dev.off(), add = TRUE)
  expect_warning(print(plot), "pdf\\(\\) device .*Helvetica.*hl_save\\(\\)")
  expect_no_warning(print(plot))
  expect_true(hl_settings()$font %in% names(grDevices::pdfFonts()))
})

test_that("outside a UTF-8 session the base devices draw minus signs and en dashes as hyphens", {
  tree <- grid::gTree(children = grid::gList(grid::textGrob("\u22120.85"), grid::gTree(children = grid::gList(
    grid::textGrob(c("59\u201373", "plain"))))))
  flat <- ascii_dashes(tree)
  expect_equal(flat$children[[1]]$label, "-0.85")
  expect_equal(flat$children[[2]]$children[[1]]$label, c("59-73", "plain"))
  expect_s3_class(flat$children, "gList")
  grDevices::pdf(withr::local_tempfile(fileext = ".pdf"))
  on.exit(grDevices::dev.off(), add = TRUE)
  expect_equal(needs_ascii_dashes(), !isTRUE(l10n_info()[["UTF-8"]]))
})
