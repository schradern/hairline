# R Markdown and Quarto: a figure shows at its own size, as it does in a Python notebook. knitr's own route draws every
# plot onto the chunk's 7 x 7 in device, where a long table or forest plot loses its lower rows.

mm_per_inch <- 25.4
css_pixels_per_inch <- 96

# The size the chunk sets itself (`fig.width`, `fig.height`), in mm; NULL where it only has the document's.
chunk_size_mm <- function(options, side) {
  own <- options[[side]]
  if (is.null(own) || identical(own, knitr::opts_chunk$get(side))) return(NULL)
  own * mm_per_inch
}

chunk_format <- function(options) {
  if (knitr::is_latex_output()) return("pdf")
  if (length(options$dev) && options$dev[1] %in% c("svg", "svglite")) "svg" else "png"
}

# knitr's path for this chunk's next hairline figure, numbered apart from the plots knitr draws itself. The count starts
# again with every chunk and every document: knit()'s own frame tells one run from the next.
chunk_figure_path <- function(options) {
  runs <- Filter(function(index) identical(sys.function(index), knitr::knit), seq_len(sys.nframe()))
  run <- if (length(runs)) sys.frame(runs[1])
  last <- hairline_state$knit
  same <- !is.null(last) && identical(last$run, run) && identical(last$label, options$label)
  number <- if (same) last$number + 1 else 1
  hairline_state$knit <- list(run = run, label = options$label, number = number)
  knitr::fig_path("", options, number = paste0("hairline-", number))
}

# knitr works out a width from the chunk's device for screens with twice the pixels; it is the wrong one here.
width_is_knitr_own <- function(options) {
  given <- options$out.width
  if (is.null(given)) return(TRUE)
  is.numeric(given) && is.numeric(options$fig.retina) &&
    isTRUE(all.equal(given, options$fig.width * options$dpi / options$fig.retina))
}

# The figure written beside the document and the Markdown, HTML or LaTeX that shows it.
chunk_figure <- function(plot, options) {
  width_mm <- chunk_size_mm(options, "fig.width")
  format <- chunk_format(options)
  dpi <- max(hl_tokens()$notebook$dpi, options$dpi * (options$fig.retina %||% 1))
  path <- hl_save(plot, chunk_figure_path(options), formats = format, width_mm = width_mm,
                  height_mm = chunk_size_mm(options, "fig.height"), dpi = dpi)
  if (width_is_knitr_own(options)) {
    shown_mm <- width_mm %||% figure_size_mm(plot_size(plot), NULL, NULL)[1]
    options["out.width"] <- list(if (knitr::is_html_output()) round(shown_mm / mm_per_inch * css_pixels_per_inch))
  }
  # Only HTML: elsewhere knitr writes alt text in a form Word loses and older LaTeX refuses.
  if (knitr::is_html_output()) options$fig.alt <- options$fig.alt %||% hl_description(plot)
  paste(knitr::sew(knitr::include_graphics(path, dpi = dpi), options), collapse = "")
}

#' Show figures and results in R Markdown and Quarto
#'
#' A figure takes its own size (`size =` of the chart, as [hl_save()] writes it) and grows with its content, whatever
#' the document's `fig.width` and `fig.height` say; a chunk that sets one of them itself is followed. In HTML its
#' description ([hl_description()]) becomes the alt text unless the chunk has `fig.alt`. A chunk that ends with a
#' result shows its figure, then its sentence, then its table (as [knitr::kable()] writes it for the document's
#' format), as the Python package shows a result in a notebook.
#'
#' @param x A figure or a `hairline_result`.
#' @param options The chunk's options, from knitr.
#' @param ... Unused.
#' @return Output for knitr.
#' @name knit_print
#' @exportS3Method knitr::knit_print
knit_print.hairline_result <- function(x, ..., options = knitr::opts_current$get()) {
  figure <- if (!is.null(x$figure)) chunk_figure(x$figure, options)
  table <- paste(knitr::kable(x$table, row.names = FALSE), collapse = "\n")
  knitr::asis_output(paste0(figure, "\n\n", x$text, "\n\n", table, "\n\n"))
}

#' @rdname knit_print
#' @rawNamespace S3method(knitr::knit_print, "hairline::hairline_plot", knit_print_figure)
knit_print_figure <- function(x, ..., options = knitr::opts_current$get()) {
  knitr::asis_output(chunk_figure(x, options))
}
