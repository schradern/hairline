# PRISMA 2020 flow diagram, mirroring the Python prisma(): main boxes outlined, exclusions to
# their right in the band colour, arrows, phases as rotated labels on brackets.

prisma_removals <- c("duplicates", "automation", "other_removed")

# A box's text in the session's locale (Records screened, Gesichtete Datensätze). As Python's box().
prisma_box <- function(key) word(paste0("prisma_box_", key))

prisma_counted <- function(label, value) sprintf("%s (n = %s)", label, hl_format_number(value, 0))

prisma_check <- function(counts) {
  number <- function(value) hl_format_number(value, 0)
  removed <- sum(unlist(counts[intersect(prisma_removals, names(counts))]))
  found <- counts[["identified"]] + (counts[["registers"]] %||% 0)
  checks <- list(list("screened", found - removed, sprintf("identified %s minus removed %s", number(found),
                                                           number(removed))))
  if (!is.null(counts[["excluded"]])) {
    step <- if (!is.null(counts[["sought"]])) "sought" else "assessed"
    checks[[length(checks) + 1]] <- list(step, counts[["screened"]] - counts[["excluded"]],
                                         sprintf("screened %s minus excluded %s", number(counts[["screened"]]),
                                                 number(counts[["excluded"]])))
  }
  if (!is.null(counts[["sought"]]) && !is.null(counts[["assessed"]])) {
    lost <- counts[["not_retrieved"]] %||% 0
    checks[[length(checks) + 1]] <- list("assessed", counts[["sought"]] - lost,
                                         sprintf("sought %s minus not retrieved %s", number(counts[["sought"]]),
                                                 number(lost)))
  }
  if (!is.null(counts[["assessed"]]) && !is.null(counts[["excluded_reasons"]])) {
    reasons <- sum(unlist(counts[["excluded_reasons"]]))
    # Reports are assessed; several can belong to one included study, so the studies only follow without them.
    ended <- if (!is.null(counts[["reports"]])) "reports" else "included"
    checks[[length(checks) + 1]] <- list(ended, counts[["assessed"]] - reasons,
                                         sprintf("assessed %s minus excluded %s", number(counts[["assessed"]]),
                                                 number(reasons)))
  }
  for (check in checks) {
    value <- counts[[check[[1]]]]
    if (!is.null(value) && value != check[[2]]) {
      warning(sprintf("hairline: prisma: %s %s is not %s", check[[1]], number(value), check[[3]]), call. = FALSE)
    }
  }
  studies <- counts[["included"]]
  reports <- counts[["reports"]]
  if (!is.null(studies) && !is.null(reports) && studies > reports) {
    warning(sprintf("hairline: prisma: included %s studies cannot come from only %s reports", number(studies),
                    number(reports)), call. = FALSE)
  }
}

prisma_rows <- function(counts) {
  present <- intersect(prisma_removals, names(counts))
  removed <- vapply(present, function(key) prisma_counted(prisma_box(key), counts[[key]]), character(1),
                    USE.NAMES = FALSE)
  found <- prisma_counted(prisma_box("databases"), counts[["identified"]])
  if (!is.null(counts[["registers"]])) {
    found <- c(found, prisma_counted(prisma_box("registers"), counts[["registers"]]))
  }
  rows <- list(list(main = found, exclusion = if (length(removed)) c(prisma_box("removed"), removed)),
               list(main = prisma_counted(prisma_box("screened"), counts[["screened"]]),
                    exclusion = if (!is.null(counts[["excluded"]])) {
                      prisma_counted(prisma_box("excluded"), counts[["excluded"]])
                    }))
  if (!is.null(counts[["sought"]])) {
    rows[[length(rows) + 1]] <- list(main = prisma_counted(prisma_box("sought"), counts[["sought"]]),
                                     exclusion = if (!is.null(counts[["not_retrieved"]])) {
                                       prisma_counted(prisma_box("not_retrieved"), counts[["not_retrieved"]])
                                     })
  }
  if (!is.null(counts[["assessed"]])) {
    reasons <- unlist(counts[["excluded_reasons"]])
    lines <- vapply(names(reasons), function(reason) prisma_counted(reason, reasons[[reason]]), character(1),
                    USE.NAMES = FALSE)
    rows[[length(rows) + 1]] <- list(main = prisma_counted(prisma_box("assessed"), counts[["assessed"]]),
                                     exclusion = if (length(lines)) c(prisma_box("reports_excluded"), lines))
  }
  included <- prisma_counted(prisma_box("included"), counts[["included"]])
  if (!is.null(counts[["reports"]])) {
    included <- c(included, prisma_counted(prisma_box("reports"), counts[["reports"]]))
  }
  c(rows, list(list(main = included, exclusion = NULL)))
}

# Every count is a whole number of zero or more: records and reports cannot be negative or fractional.
prisma_check_counts <- function(counts) {
  reasons <- unlist(counts[["excluded_reasons"]])
  named <- c(counts[setdiff(names(counts), "excluded_reasons")],
             stats::setNames(as.list(reasons), sprintf("excluded_reasons['%s']", names(reasons))))
  for (key in names(named)) {
    value <- named[[key]]
    if (!is.numeric(value) || length(value) != 1 || !is.finite(value) || value < 0 || value != round(value)) {
      stop(sprintf("hairline: prisma: %s is %s; counts must be whole numbers of 0 or more", key,
                   paste(format(value), collapse = ", ")), call. = FALSE)
    }
  }
}

prisma_spec <- function(counts) {
  counts <- as.list(counts)
  missing <- setdiff(c("identified", "screened", "included"), names(counts))
  if (length(missing)) {
    stop(sprintf("hairline: prisma needs identified, screened and included; missing %s",
                 paste(missing, collapse = ", ")), call. = FALSE)
  }
  prisma_check_counts(counts)
  prisma_check(counts)
  rows <- prisma_rows(counts)
  list(rows = rows, phases = list(list(prisma_box("identification"), 0, 0),
                                  list(prisma_box("screening"), 1, length(rows) - 2),
                                  list(prisma_box("phase_included"), length(rows) - 1, length(rows) - 1)))
}
