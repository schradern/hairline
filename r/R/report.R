# Reports: figures and tables in order, numbered in the locale ("Abbildung 1", "Tabelle 2"), written as one
# self-contained Markdown or HTML file with the images embedded; the R twin of the Python package's report(). In
# HTML the figures are interactive and answer each other: pointing at a group in one highlights it in all. The rest
# of the document belongs to the document tool; this only keeps the numbering and captions right.

#' Numbered figures and tables in one file
#'
#' `hl_report()` starts a report; `hl_report_add()` adds a plot or a table
#' ([hl_table()]) with the sentence after its number (without one a table
#' takes its title there, and a figure, which shows its title itself, stands
#' with its number alone);
#' `hl_report_write()` writes it as Markdown (`.md`) or HTML (`.html`),
#' everything embedded, so the file stands alone. Figures and tables are
#' numbered apart, in the order added and in each plot's locale ("Figure 2",
#' "Tabelle 1"). An HTML report keeps tables as real `<table>`s and draws the
#' figures as interactive SVG, as `hl_save(formats = "html")` does; pointing
#' at a group in one figure highlights the group of the same name and colour
#' in every other.
#'
#' @param title Heading of the report.
#' @param dpi Resolution of the images in Markdown.
#' @param report A report from `hl_report()`.
#' @param plot A hairline plot or table.
#' @param caption The sentence after the number; `NULL` for a table's title, or a figure's number alone.
#' @param path File to write, ending in `.md` or `.html`.
#' @param download `FALSE` leaves the "Download data (CSV)" link out of the HTML report's figures.
#' @return `hl_report()` and `hl_report_add()` return the report; `hl_report_write()` returns `path` invisibly.
#' @examples
#' counts <- data.frame(Year = c("2024", "2025"), Cases = c(1841, 2010))
#' report <- hl_report("Quality report")
#' report <- hl_report_add(report, hl_table(counts, "Cases per year"))
#' hl_report_write(report, tempfile(fileext = ".html"))
#' @export
hl_report <- function(title = NULL, dpi = 200) {
  check_positive(dpi, "dpi")
  structure(list(title = title, dpi = dpi, items = list()), class = "hairline_report")
}

#' @rdname hl_report
#' @export
hl_report_add <- function(report, plot, caption = NULL) {
  check_report(report, "hl_report_add()")
  if (!S7::S7_inherits(plot, hairline_plot)) {
    stop("hairline: report: hl_report_add() takes a hairline plot or table", call. = FALSE)
  }
  report$items[[length(report$items) + 1]] <- list(plot = plot, caption = caption)
  report
}

check_report <- function(report, caller) {
  if (!inherits(report, "hairline_report")) {
    stop(sprintf("hairline: %s needs a report from hl_report()", caller), call. = FALSE)
  }
}

# Each item with its label ("Figure 2", "Tabelle 1") in the plot's own locale, and the caption given.
report_numbered <- function(report) {
  counts <- c(figure = 0, table = 0)
  lapply(report$items, function(item) {
    kind <- if (is.null(item$plot@meta$hairline_tabular)) "figure" else "table"
    counts[[kind]] <<- counts[[kind]] + 1
    locale <- item$plot@meta$hairline_settings$locale
    list(plot = item$plot, kind = kind, label = paste(word(kind, locale), counts[[kind]]),
         caption = if (length(item$caption) && nzchar(item$caption)) item$caption)
  })
}

# The report's language: its first item's, as its plots write their numbers and words in it; the session's for an
# empty report. As Python's Report.locale().
report_locale <- function(report) {
  if (length(report$items)) report$items[[1]]$plot@meta$hairline_settings$locale %||% hl_settings()$locale else
    hl_settings()$locale
}

report_image <- function(plot, dpi) {
  base <- tempfile()
  on.exit(unlink(paste0(base, ".png")))
  hl_save(plot, base, formats = "png", dpi = dpi)
  path <- paste0(base, ".png")
  jsonlite::base64_enc(readBin(path, "raw", file.info(path)$size))
}

# The image's alt text: its number and the plot's own description, on one line and with square brackets escaped,
# since they would end it. As Python's markdown_alt().
markdown_alt <- function(plot, label) {
  text <- trimws(gsub("[[:space:]]+", " ", paste0(label, ". ", figure_alt(plot))))
  gsub("([][\\\\])", "\\\\\\1", text)
}

# The figure's width in percent of the report's column, which is as wide as the `double` size: so the text of every
# figure is equally large, whatever its size. As Python's width_share().
width_share <- function(width_mm) round(min(width_mm / hl_tokens()$sizes$double$width_mm, 1) * 100, 1)

report_markdown <- function(report) {
  lines <- if (!is.null(report$title)) c(paste("#", report$title), "") else character()
  for (item in report_numbered(report)) {
    lines <- c(lines, sprintf("![%s](data:image/png;base64,%s)", markdown_alt(item$plot, item$label),
                              gsub("\n", "", report_image(item$plot, report$dpi))), "",
               paste(c(sprintf("**%s.**", item$label), item$caption), collapse = " "), "")
  }
  paste(lines, collapse = "\n")
}

# A plot as interactive HTML at the size hl_save() gives it, without the fonts and scripts the report shares.
report_figure <- function(plot, download = TRUE) {
  size <- plot_size(plot)
  sized <- plot_for_size(plot, size)
  size_mm <- fitted_size_mm(sized, figure_size_mm(size, NULL, sized@meta$hairline_height_mm))
  drawn <- interactive_figure(sized, size, size_mm, saved_settings(sized, size)$neutral$surface, assets = FALSE,
                              download = download)
  c(drawn, list(share = width_share(size_mm[[1]])))
}

# Tables as real <table>s; figures interactive, sharing one copy of the fonts, styles and scripts.
report_html <- function(report, download = TRUE) {
  parts <- if (!is.null(report$title)) sprintf("<h1>%s</h1>", html_escaped(report$title)) else character()
  figures <- list()
  for (item in report_numbered(report)) {
    said <- item$caption %||% if (item$kind == "table") item$plot@labels$title
    caption <- sprintf("<figcaption><b>%s.</b>%s</figcaption>", html_escaped(item$label),
                       if (is.null(said)) "" else paste0(" ", html_escaped(said)))
    if (item$kind == "table") {
      parts <- c(parts, sprintf('<section class="hl-item">%s%s</section>', caption,
                                table_html(item$plot, titled = !is.null(item$caption))))
    } else {
      figure <- report_figure(item$plot, download)
      figures[[length(figures) + 1]] <- figure
      parts <- c(parts, sprintf('<figure class="hl-item" style="max-width:%s%%">%s%s</figure>',
                                css_number(figure$share), figure$html, caption))
    }
  }
  assets <- if (length(figures)) {
    shared_assets(vapply(figures, `[[`, "", "font"), any(vapply(figures, `[[`, FALSE, "scenes")))
  } else {
    ""
  }
  locale <- report_locale(report)
  paste0('<!doctype html>\n<html lang="', locale, '"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1"><title>',
         html_escaped(report$title %||% word("title_report", locale)),
         "</title><style>body{margin:0 auto;max-width:760px;padding:24px;font-family:sans-serif}",
         ".hl-item{margin:0 0 32px}figcaption{font-size:0.9em;margin-top:6px}@media(max-width:",
         hl_tokens()$phone$below_px, "px){body{padding:12px 4px}.hl-item{max-width:none!important}",
         "h1,.hl-item>figcaption{margin-left:22px}}</style>",
         assets, "</head><body>",
         paste(parts, collapse = ""), "</body></html>\n")
}

#' @rdname hl_report
#' @export
hl_report_write <- function(report, path, download = TRUE) {
  check_report(report, "hl_report_write()")
  kind <- tolower(tools::file_ext(path))
  if (!kind %in% c("md", "html")) {
    stop(sprintf("hairline: report: hl_report_write() makes .md or .html files; got '%s'", basename(path)),
         call. = FALSE)
  }
  dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
  writeLines(if (kind == "md") report_markdown(report) else report_html(report, download), path, useBytes = TRUE)
  invisible(path)
}
