# Shared helpers for the R gallery scripts.

gallery_dir <- normalizePath(".")
out_dir <- file.path(gallery_dir, "out", "r")
frame_keys <- c("left", "right", "title_baselines", "subtitle_baselines", "legend_row_centers", "panels",
                "panel_header_baselines", "panel_header_lines", "y_title_left", "y_title_baseline",
                "x_title_baseline", "caption_baselines", "plot_boxes", "drawing_texts",
                "table_baselines", "table_value_xs", "header_run_xs", "x_title_row_baselines")

gallery_data <- function(name) utils::read.csv(file.path(gallery_dir, "data", paste0(name, ".csv")))

# The size a phone layout takes, as hl_save() finds it for the HTML file.
phone_mm <- function(plot, size) {
  sized <- hairline:::plot_for_size(plot, size)
  if (!is.null(sized@meta$hairline_tabular)) return(NULL)
  whole <- hairline:::fitted_size_mm(sized, hairline:::figure_size_mm(size, NULL, sized@meta$hairline_height_mm))
  hairline:::phone_size_mm(sized, whole)
}

finish <- function(plot, name, size) {
  formats <- if (nzchar(Sys.getenv("HAIRLINE_GALLERY_HTML"))) c("pdf", "png", "html") else c("pdf", "png")
  hairline::hl_save(plot, file.path(out_dir, name), formats = formats, size = size)
  targets <- c(hairline:::interactive_targets(plot, size = size), list(alt = hairline:::figure_alt(plot)))
  targets["phone_mm"] <- list(phone_mm(plot, size))
  jsonlite::write_json(targets, file.path(out_dir, paste0(name, ".targets.json")), auto_unbox = TRUE, digits = NA,
                       null = "null", pretty = TRUE)
  jsonlite::write_json(hairline::hl_check_layout(plot, size = size), file.path(out_dir, paste0(name, ".audit.json")),
                       auto_unbox = TRUE, digits = NA, pretty = TRUE)
  report <- hairline::hl_layout_report(plot, size = size)
  jsonlite::write_json(report[frame_keys], file.path(out_dir, paste0(name, ".layout.json")), auto_unbox = TRUE,
                       digits = NA, null = "null", pretty = TRUE)
}
