# The exact Wilcoxon rank-sum test for two small samples, as wilcox.test() computes it (R 4.6 with ties): the
# distribution of W over every way to split the pooled ranks, the two-sided p and the interval of the shift. Written
# out here so that every supported R version and the Python package give the same numbers.

rank_sum_exact_below <- 50
rank_sum_tail <- 0.025
rank_sum_tolerance <- 10 * .Machine$double.eps

# Both samples hold values and fewer than 50 of them: the rule of wilcox.test().
exact_applies <- function(count_x, count_y) {
  count_x > 0 && count_y > 0 && count_x < rank_sum_exact_below && count_y < rank_sum_exact_below
}

rank_sum_tied <- function(first, second) anyDuplicated(c(first, second)) > 0

# Without ties: the rank of the pairwise differences that bounds the exact 95% interval of the shift, the smallest W
# whose lower tail is above 2.5%. 0 when even W = 0 is more likely than that: the samples are too small for a 95%
# interval.
rank_sum_interval_rank <- function(count_x, count_y) {
  rank <- stats::qwilcox(rank_sum_tail, count_x, count_y)
  if (stats::pwilcox(rank, count_x, count_y) <= rank_sum_tail + rank_sum_tolerance) rank + 1 else rank
}

# P(W <= w) and P(W >= w) for the rank sum of the first `count_x` of the `pooled` ranks, among every choice of
# `count_x` of them: exact given the ties. Ranks are doubled to whole numbers (a tie's average rank ends in .5); row
# j + 1 of the table counts the choices of j ranks by their doubled sum.
conditional_tails <- function(pooled, count_x) {
  doubled <- as.integer(round(2 * pooled))
  observed <- sum(doubled[seq_len(count_x)])
  size <- sum(sort(doubled, decreasing = TRUE)[seq_len(count_x)]) + 1
  table <- matrix(0, count_x + 1, size)
  table[1, 1] <- 1
  # Only the cells the ranks taken so far can reach are added up: the first `taken` rows, sums up to `reach`.
  reach <- 0
  for (taken in seq_along(doubled)) {
    rank <- doubled[taken]
    reach <- min(size - 1, reach + rank)
    rows <- seq_len(min(count_x, taken))
    columns <- (rank + 1):(reach + 1)
    table[rows + 1, columns] <- table[rows + 1, columns, drop = FALSE] + table[rows, columns - rank, drop = FALSE]
  }
  chosen <- cumsum(table[count_x + 1, ])
  below <- if (observed > 0) chosen[observed] else 0
  c(chosen[observed + 1], chosen[size] - below) / chosen[size]
}

# The exact two-sided p: twice the smaller tail, at most 1.
exact_p <- function(first, second) {
  count_x <- length(first)
  count_y <- length(second)
  pooled <- rank(c(first, second))
  if (rank_sum_tied(first, second)) return(min(1, 2 * min(conditional_tails(pooled, count_x))))
  statistic <- sum(pooled[seq_len(count_x)]) - count_x * (count_x + 1) / 2
  min(1, 2 * stats::pwilcox(min(statistic, count_x * count_y - statistic), count_x, count_y))
}

# The first of `count` positions whose tail is above 2.5%, by bisection (the tail grows along them); `count` + 1 when
# none is.
first_above <- function(tail, count) {
  low <- 1
  high <- count + 1
  while (low < high) {
    middle <- (low + high) %/% 2
    if (tail(middle) > rank_sum_tail + rank_sum_tolerance) high <- middle else low <- middle + 1
  }
  low
}

# With ties: the exact 95% interval of the shift, the sorted pairwise `differences` between which the test of that
# shift is not rejected in either tail. NaN on both sides when the samples are too small for one.
tied_interval <- function(first, second, differences) {
  count_x <- length(first)
  last <- length(differences)
  tail <- function(shift, upper) conditional_tails(rank(c(first - shift, second)), count_x)[if (upper) 2 else 1]
  limit <- rank_sum_tail + rank_sum_tolerance
  if (tail(differences[1] - 1, TRUE) > limit || tail(differences[last] + 1, FALSE) > limit) return(c(NaN, NaN))
  middles <- (differences[-last] + differences[-1]) / 2
  low <- first_above(function(k) tail(middles[k], TRUE), last - 1)
  high <- last + 1 - first_above(function(k) tail(middles[last - k], FALSE), last - 1)
  c(differences[low], differences[high])
}
