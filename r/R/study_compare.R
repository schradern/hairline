# hl_distribution() and hl_compare(): one variable by group, mirroring the Python package.

study_present_rows <- function(study, variable) {
  data <- study$data[!study_is_missing(study$data[[variable]]), , drop = FALSE]
  group <- study$roles$group
  if (is.null(group)) {
    data[[study_group_key(study)]] <- rep(study_overall(study), nrow(data))
    return(data)
  }
  data <- data[!study_is_missing(data[[group]]), , drop = FALSE]
  data[[study_group_key(study)]] <- level_text(data[[group]])
  data
}

study_require_values <- function(names, variable, endpoint) {
  if (!length(names)) {
    stop(sprintf("hairline: %s: '%s' has no values in any group of the study", endpoint, variable), call. = FALSE)
  }
}

# Per part (group, or Overall) the summary numbers of a numeric variable.
study_part_summaries <- function(parts, variable, stats) {
  stats::setNames(lapply(parts, function(part) {
    values <- part$rows[[variable]]
    summary_numbers(study_numbers(values), stats, sum(study_is_missing(values)))
  }), study_part_names(parts))
}

numeric_test <- function(samples) {
  if (length(samples) == 2) return(c(list(method = "Wilcoxon rank-sum"), rank_sum_test(samples[[1]], samples[[2]])))
  if (length(samples) > 2) return(c(list(method = "Kruskal\u2013Wallis"), kruskal_test(samples)))
  NULL
}

study_test_methods <- c("Wilcoxon rank-sum", "Kruskal\u2013Wallis", "Fisher's exact test", "Chi-squared")
# A chi-squared test on a table with more than a fifth of its expected counts below 5 (Cochran's rule) is unreliable;
# a 2 x 2 table takes Fisher's exact test instead, a larger one gets this warning.
warn_sparse <- function(test, counts, label) {
  if (is.null(test) || test$method != "Chi-squared") return(invisible())
  sparse <- sparse_cells(counts)
  if (sparse[["below"]] > 0.2 * sparse[["cells"]]) {
    warning(sprintf(paste("hairline: compare: %d of the %d expected counts of %s are below 5, where the chi-squared",
                          "test is unreliable; combine sparse categories or read its p with care"),
                    sparse[["below"]], sparse[["cells"]], label), call. = FALSE)
  }
}

study_test_words <- c("test_rank_sum", "test_kruskal", "test_fisher", "test_chi_squared")

# The test's name in the session's locale; `method` itself stays the English name the numbers carry. As Python's
# test_name().
test_name <- function(test) {
  found <- match(test$method, study_test_methods)
  if (is.na(found)) test$method else word(study_test_words[found])
}

test_text <- function(test) paste0(test_name(test), ", ", format_p(test$p))

study_by_title <- function(study, label) {
  if (is.null(study$roles$group)) label else
    titled("by", value = label, group = study_in_sentence(study, study$roles$group))
}

#' Distribution of one numeric variable by group
#'
#' @param study A study from [hl_study()].
#' @param variable A numeric variable.
#' @param stats Statistics as in [hl_describe()].
#' @return A `hairline_result`; the figure is a raincloud, or a ridgeline from five groups.
#' @examples
#' set.seed(1)
#' cohort <- data.frame(arm = rep(c("Standard care", "Early mobilisation"), each = 40),
#'                      age = round(stats::rnorm(80, 64, 12)),
#'                      sex = sample(c("Female", "Male"), 80, TRUE),
#'                      months = round(stats::rexp(80, 0.05), 1), died = stats::rbinom(80, 1, 0.4))
#' study <- hl_study(cohort, group = "arm", time = "months", event = "died",
#'                   units = c(age = "years", months = "months"))
#' hl_distribution(study, "age", stats = c("median_iqr", "range"))$values
#' @export
hl_distribution <- function(study, variable, stats = "median_iqr") {
  check_study_stats(stats)
  kind <- study_kind(study, variable, "distribution")
  study_require(study, c(study$roles$group, variable), "distribution")
  if (!identical(kind, "numeric")) {
    stop(sprintf("hairline: distribution: '%s' is categorical; use hl_compare() for its shares", variable),
         call. = FALSE)
  }
  study_require_one_row(study, "distribution")
  writing <- study_writing(study, variable)
  label <- study_label_unit(study, variable)
  found <- study_part_summaries(study_subsets(study), variable, stats)
  rows <- lapply(names(found), function(name) {
    c(name, hl_format_number(found[[name]]$n, 0),
      vapply(stats, summary_text, character(1), found = found[[name]], digits = writing$digits, whole = writing$whole,
             halves = writing$halves))
  })
  table <- as.data.frame(do.call(rbind, rows), stringsAsFactors = FALSE)
  names(table) <- c(word("study_group"), "n", vapply(stats, study_stat_label, "", USE.NAMES = FALSE))
  data <- study_present_rows(study, variable)
  data[[variable]] <- study_as_number(data[[variable]])
  names <- if (is.null(study$roles$group)) study_overall(study) else
    Filter(function(name) found[[name]]$n > 0, names(found)[-length(found)])
  figure <- study_figure("distribution", names, "groups", function() {
    hl_spread(data, study_group_key(study), variable, order = names,
              title = study_by_title(study, study_label(study, variable)), x_title = study_measure(study, variable),
              show_n = FALSE, digits = study$digits[[variable]])
  })
  shown <- if (is.null(study$roles$group)) rows else rows[-length(rows)]
  counted <- study_counted_rows(study, c(list(variable = variable), study_group_role(study)), in_overall = TRUE)
  text <- paste0(sprintf("%s, %s: %s.", label, study_stat_label(stats[1]),
                         listed_text(vapply(shown, function(row) paste(row[1], row[3]), character(1)))),
                 left_out_text(counted, study_nouns(study), in_overall = TRUE),
                 overall_only_text(counted, study_overall(study)))
  values <- list(groups = stats::setNames(lapply(rows, `[[`, 3), vapply(rows, `[[`, character(1), 1)))
  study_result(figure, table, values, text, list(rows = counted, groups = found))
}

#' Compare one variable between groups
#'
#' Numeric variables: median (IQR) per group with the Wilcoxon rank-sum test
#' (two groups) or Kruskal–Wallis (more), shown as a raincloud. Categorical
#' variables: n (%) per group with the chi-squared test (Fisher's exact test for a 2 x 2 table with an
#' expected count below 5), shown as 100 % bars.
#'
#' @param study A study from [hl_study()] with a group.
#' @param variable The variable to compare.
#' @return A `hairline_result`.
#' @examples
#' set.seed(1)
#' cohort <- data.frame(arm = rep(c("Standard care", "Early mobilisation"), each = 40),
#'                      age = round(stats::rnorm(80, 64, 12)),
#'                      sex = sample(c("Female", "Male"), 80, TRUE),
#'                      months = round(stats::rexp(80, 0.05), 1), died = stats::rbinom(80, 1, 0.4))
#' study <- hl_study(cohort, group = "arm", time = "months", event = "died",
#'                   units = c(age = "years", months = "months"))
#' hl_compare(study, "age")$text
#' hl_compare(study, "sex")$table
#' @export
hl_compare <- function(study, variable) {
  if (is.null(study$roles$group)) stop("hairline: compare needs a group; set group = in hl_study()", call. = FALSE)
  kind <- study_kind(study, variable, "compare")
  if (kind == "date") {
    stop(sprintf("hairline: compare: '%s' holds dates; follow a measure over it with hl_over_time()", variable),
         call. = FALSE)
  }
  study_require(study, c(study$roles$group, variable), "compare")
  study_require_one_row(study, "compare")
  if (identical(kind, "numeric")) compare_numeric(study, variable) else compare_categorical(study, variable)
}

study_group_parts <- function(study) utils::head(study_subsets(study), -1)

compare_numeric <- function(study, variable) {
  data <- study_present_rows(study, variable)
  label <- study_label_unit(study, variable)
  parts <- study_group_parts(study)
  found <- study_part_summaries(parts, variable, "median_iqr")
  names <- Filter(function(name) found[[name]]$n > 0, study$groups)
  study_require_values(names, variable, "compare")
  test <- numeric_test(lapply(parts[study$groups %in% names], function(part) study_numbers(part$rows[[variable]])))
  writing <- study_writing(study, variable)
  summaries <- vapply(found[names], summary_text, character(1), stat = "median_iqr", digits = writing$digits,
                      whole = writing$whole, halves = writing$halves, USE.NAMES = FALSE)
  rows <- lapply(seq_along(names), function(index) {
    c(names[index], hl_format_number(found[[names[index]]]$n, 0), summaries[index])
  })
  if (!is.null(test)) rows[[length(rows) + 1]] <- c(word("study_test"), "", test_text(test))
  table <- as.data.frame(do.call(rbind, rows), stringsAsFactors = FALSE)
  names(table) <- c(word("study_group"), "n", study_stat_label("median_iqr"))
  values <- c(list(groups = stats::setNames(as.list(summaries), names)),
              if (!is.null(test)) list(test = test_name(test), p = format_p(test$p)))
  data[[variable]] <- study_as_number(data[[variable]])
  figure <- study_figure("compare", names, "groups", function() {
    hl_spread(data, study_group_key(study), variable, order = names,
              title = study_by_title(study, study_label(study, variable)),
              subtitle = if (!is.null(test)) test_text(test), x_title = study_measure(study, variable), show_n = FALSE,
              digits = study$digits[[variable]])
  })
  counted <- study_counted_rows(study, c(list(variable = variable), study_group_role(study)))
  text <- paste0(label, ", ", study_stat_label("median_iqr"), ": ", listed_text(paste(names, summaries)),
                 if (!is.null(test)) sprintf(" (%s).", test_text(test)) else ".",
                 left_out_text(counted, study_nouns(study)))
  study_result(figure, table, values, text,
               c(list(rows = counted, groups = found), if (!is.null(test)) list(test = test)))
}

compare_categorical <- function(study, variable) {
  data <- study_present_rows(study, variable)
  label <- study_label(study, variable)
  values <- data[[variable]]
  data[[variable]] <- level_text(values)
  # Categories of the compared groups only (one seen only in a group left out of the study's order is no row), in
  # a factor's own order.
  kinds <- study_levels(values[data[[study_group_key(study)]] %in% study$groups])
  parts <- study_group_parts(study)
  found <- stats::setNames(lapply(parts, function(part) level_numbers(part$rows[[variable]], kinds)),
                           study_part_names(parts))
  names <- Filter(function(name) found[[name]]$n > 0, study$groups)
  study_require_values(names, variable, "compare")
  kinds <- Filter(function(kind) any(vapply(found[names], function(part) part$counts[[kind]] > 0, logical(1))),
                  kinds)
  counts <- matrix(unlist(lapply(found[names], function(part) unlist(part$counts[kinds]))), nrow = length(kinds))
  rows <- lapply(kinds, function(kind) {
    c(kind, vapply(found[names], function(part) count_share(part$counts[[kind]], part$n), character(1),
                   USE.NAMES = FALSE))
  })
  test <- if (length(names) > 1 && length(kinds) > 1) contingency_test(counts)
  warn_sparse(test, counts, label)
  values <- list(groups = stats::setNames(lapply(seq_along(names), function(column) {
    stats::setNames(lapply(rows, function(row) row[column + 1]), kinds)
  }), names))
  if (!is.null(test)) {
    rows[[length(rows) + 1]] <- c(word("study_test"), test_text(test), rep("", length(names) - 1))
    values <- c(values, list(test = test_name(test), p = format_p(test$p)))
  }
  table <- as.data.frame(do.call(rbind, rows), stringsAsFactors = FALSE)
  names(table) <- c(label, names)
  figure <- study_figure("compare", kinds, sprintf("categories of '%s'", variable), function() {
    hl_bars(data, study_group_key(study), by = variable, stacked = TRUE, percent = TRUE, horizontal = TRUE,
            order = names, title = study_by_title(study, label))
  })
  counted <- study_counted_rows(study, c(list(variable = variable), study_group_role(study)))
  text <- paste0(study_by_title(study, label), if (!is.null(test)) sprintf(": %s.", test_text(test)) else ".",
                 left_out_text(counted, study_nouns(study)))
  study_result(figure, table, values, text,
               c(list(rows = counted, groups = found), if (!is.null(test)) list(test = test)))
}
