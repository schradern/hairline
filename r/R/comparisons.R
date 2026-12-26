# compare =, mirroring the Python comparisons.py: each group against a reference group or the group before it, written
# as numbers beside the others (never over the data): the difference with its 95% CI and p, the test named in the
# caption. The test follows the chart's centre: with the median the Hodges-Lehmann shift (distribution-free CI) and
# the Wilcoxon rank-sum p, with the mean alone the difference in means and Welch's t-test.

compare_adjacent <- "adjacent"
# Pairwise differences the shift writes out at most (two groups of 3,000 values); beyond, it finds the few it needs.
compare_max_pairs <- 9e6
compare_halvings <- 100
# Decimals a difference may take beyond the chart's, and beyond those to show a limit near 0 as other than 0.
compare_most_more <- 6
compare_more_for_zero <- 2

# A group to compare against, or "adjacent"; NULL compares nothing.
check_compare <- function(compare, names, chart) {
  if (is.null(compare)) return(NULL)
  compare <- as.character(compare)
  if (identical(compare, "all")) {
    stop(sprintf(paste("hairline: %s: compare = \"all\" would need a number for every pair, which no row can hold;",
                       "compare against one group (compare = \"%s\") or \"adjacent\""), chart, names[1]), call. = FALSE)
  }
  if (!identical(compare, compare_adjacent) && !compare %in% names) {
    stop(sprintf("hairline: %s: compare names '%s', which is not a group; use 'adjacent' or one of: %s", chart,
                 compare, paste(names, collapse = ", ")), call. = FALSE)
  }
  compare
}

# "means" when the chart's centre is the mean alone, "shift" (rank-based) otherwise.
compare_method <- function(marks) if ("mean" %in% marks && !"median" %in% marks) "means" else "shift"

# The sample variance, exactly 0 for equal values. As Python's variance().
sample_variance <- function(values) if (max(values) > min(values)) stats::var(values) else 0

# Difference in means (first minus second) with Welch's 95% CI and two-sided p; NaN where a group has fewer than two
# values or neither varies. As stats::t.test().
welch_difference <- function(first, second) {
  difference <- mean(first) - mean(second)
  undefined <- list(estimate = difference, low = NaN, high = NaN, p = NaN)
  if (length(first) < 2 || length(second) < 2) return(undefined)
  share_x <- sample_variance(first) / length(first)
  share_y <- sample_variance(second) / length(second)
  error <- sqrt(share_x + share_y)
  if (error == 0) return(undefined)
  freedom <- (share_x + share_y)^2 / (share_x^2 / (length(first) - 1) + share_y^2 / (length(second) - 1))
  half <- stats::qt(0.975, freedom) * error
  list(estimate = difference, low = difference - half, high = difference + half,
       p = min(1, 2 * stats::pt(-abs(difference) / error, freedom)))
}

# The `rank`-th smallest of every pairwise difference first - second of two sorted samples, without writing them all
# out: the interval that holds it is halved, counting the differences up to the middle, and the result is the
# difference of two values that lies in it.
ranked_difference <- function(first, second, rank) {
  # The values of `second` below first - limit; the others give a difference up to the limit.
  below <- function(limit) findInterval(first - limit, second, left.open = TRUE)
  up_to <- function(limit) sum(as.numeric(length(second) - below(limit)))
  low <- first[1] - second[length(second)]
  high <- first[length(first)] - second[1]
  if (up_to(low) >= rank) return(low)
  for (halving in seq_len(compare_halvings)) {
    middle <- (low + high) / 2
    if (!(low < middle && middle < high)) break
    if (up_to(middle) >= rank) high <- middle else low <- middle
  }
  nearest <- below(low)
  found <- first[nearest > 0] - second[nearest]
  found <- found[found > low]
  if (length(found)) min(found) else high
}

# shift_difference() for two large samples: the middle difference and the interval's two, each found on its own.
large_shift <- function(first, second, p) {
  first <- sort(first)
  second <- sort(second)
  pairs <- as.numeric(length(first)) * length(second)
  rank <- floor(pairs / 2 - stats::qnorm(0.975) * sqrt(pairs * (length(first) + length(second) + 1) / 12))
  middles <- unique(c((pairs + 1) %/% 2, pairs %/% 2 + 1))
  list(estimate = mean(vapply(middles, function(middle) ranked_difference(first, second, middle), numeric(1))),
       low = if (rank >= 1) ranked_difference(first, second, rank) else NaN,
       high = if (rank >= 1) ranked_difference(first, second, pairs - rank + 1) else NaN, p = p)
}

# Hodges-Lehmann shift (first minus second): the median of every pairwise difference, its distribution-free 95% CI
# between two of those differences (Bauer 1972) and the rank-sum p. As wilcox.test(), the interval is exact for two
# samples below 50, else from the normal approximation; samples too small for a 95% interval have none.
shift_difference <- function(first, second) {
  # As doubles: the product of two large group sizes passes R's largest integer.
  pairs <- as.numeric(length(first)) * length(second)
  p <- rank_sum_p(first, second)
  if (pairs > compare_max_pairs) return(large_shift(first, second, p))
  differences <- sort(as.vector(outer(first, second, "-")))
  estimate <- stats::median(differences)
  exact <- exact_applies(length(first), length(second))
  if (exact && rank_sum_tied(first, second)) {
    limits <- tied_interval(first, second, differences)
    return(list(estimate = estimate, low = limits[1], high = limits[2], p = p))
  }
  rank <- if (exact) rank_sum_interval_rank(length(first), length(second)) else
    floor(pairs / 2 - stats::qnorm(0.975) * sqrt(pairs * (length(first) + length(second) + 1) / 12))
  if (rank < 1) return(list(estimate = estimate, low = NaN, high = NaN, p = p))
  list(estimate = estimate, low = differences[rank], high = differences[pairs - rank + 1], p = p)
}

# A p as a key number's value: "0.004", "< 0.001"; a dash where the test is undefined.
p_text <- function(value) {
  if (is.na(value)) return("\u2013")
  sub("^= ", "", sub("^p ", "", format_p(value)))
}

# Whether an estimate (the first value) reads unlike each limit it differs from.
told_apart <- function(values, texts) all(texts[1] != texts[-1] | values[1] == values[-1])

# Whether no limit other than 0 reads as 0.
limits_off_zero <- function(values, texts, zero) all(values[-1] == 0 | texts[-1] != zero)

# An estimate and its limits as `write` writes them, or with the fewest decimals more that keep them apart and a limit
# near 0 from reading as 0: 0.6 [0.1; 1.2], not 1 [0; 1]. Without `closer` the decimals stay.
interval_texts <- function(values, write, closer = NULL) {
  written <- function(writer) vapply(values, writer, character(1))
  if (is.null(closer)) return(written(write))
  found <- NULL
  for (more in 0:compare_most_more) {
    writer <- if (more) closer(more) else write
    texts <- written(writer)
    if (is.null(found) && told_apart(values, texts)) {
      first <- more
      found <- texts
    }
    if (is.null(found)) next
    if (limits_off_zero(values, texts, writer(0))) return(texts)
    if (more - first == compare_more_for_zero) return(found)
  }
  found %||% written(write)
}

difference_text <- function(found, numbers, method) {
  means <- method == "means"
  write <- if (means) numbers$mean else numbers$quantile
  if (is.na(found$low)) return(write(found$estimate))
  values <- snap_noise(c(found$estimate, found$low, found$high))
  texts <- interval_texts(values, write, if (!is.null(numbers$closer)) function(more) numbers$closer(more, means))
  sprintf("%s [%s; %s]", texts[1], texts[2], texts[3])
}

# Each group's delta and p as key-number pairs, in the groups' order: against the reference ("Reference" on its own
# row) or against the group before it (a dash on the first). A reference absent here leaves dashes.
comparison_pairs <- function(groups, compare, method, numbers) {
  label <- word("difference")
  dash <- "\u2013"
  names <- names(groups)
  stats::setNames(lapply(seq_along(groups), function(index) {
    name <- names[index]
    other <- if (identical(compare, compare_adjacent)) {
      if (index > 1) names[index - 1]
    } else {
      compare
    }
    if (!identical(compare, compare_adjacent) && name == compare) {
      return(list(c(label, word("reference_group")), c("p", dash)))
    }
    if (is.null(other) || !other %in% names || !length(groups[[index]]) || !length(groups[[other]])) {
      return(list(c(label, dash), c("p", dash)))
    }
    test <- (if (method == "means") welch_difference else shift_difference)(as.numeric(groups[[index]]),
                                                                            as.numeric(groups[[other]]))
    list(c(label, difference_text(test, numbers, method)), c("p", p_text(test$p)))
  }), names)
}

# The test named for the caption, and that several p values are not adjusted.
compare_caption <- function(compare, method, comparisons) {
  adjacent <- identical(compare, compare_adjacent)
  against <- if (adjacent) word("against_previous") else word("against_group", name = compare)
  text <- word(paste0("compare_", method), against = against)
  if (comparisons > 1) paste(text, word("unadjusted")) else text
}

# Rows drawn in sections (spread, dot plot blocks, ridgeline panels): each section's groups compared within it, in row
# order, their delta and p added to each row's pairs; the caption note naming the test, NULL without compare.
# `group_names` names a row's group where its key differs (a facet's "2025 . Unit A" is the group "Unit A").
section_comparisons <- function(rows, values, compare, marks, numbers, chart, group_names = NULL) {
  shown <- function(key) if (!is.null(group_names) && key %in% names(group_names)) group_names[[key]] else key
  keys <- vapply(rows, `[[`, character(1), "name")
  compare <- check_compare(compare, unique(vapply(keys, shown, character(1))), chart)
  if (is.null(compare)) return(list(rows = rows, note = NULL))
  method <- compare_method(marks)
  sections <- vapply(rows, function(row) as.character(row$section %||% ""), character(1))
  count <- 0
  for (section in unique(sections)) {
    members <- which(sections == section)
    groups <- stats::setNames(lapply(keys[members], function(key) values[[key]]),
                              vapply(keys[members], shown, character(1)))
    found <- comparison_pairs(groups, compare, method, numbers)
    for (position in seq_along(members)) {
      index <- members[position]
      rows[[index]]$pairs <- c(rows[[index]]$pairs, found[[position]])
      text <- found[[position]][[1]][2]
      count <- count + (text != "\u2013" && text != word("reference_group"))
    }
  }
  list(rows = rows, note = compare_caption(compare, method, count))
}
