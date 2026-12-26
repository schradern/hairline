# Pooling the studies of a forest plot by inverse variance: a fixed effect, or random effects with tau^2 by REML (as
# metafor's rma() estimates it by default). Each study's standard error comes from its 95% interval, on the log scale
# for ratios. Heterogeneity is Cochran's Q with its p and Higgins' I^2 = (Q - df) / Q. As Python's stats/pooling.py.

pooling_methods <- c("fixed", "random")
# The grid tau^2 is searched on: up to `reach` times the largest variance at hand, over so many powers of ten.
pooling_grid <- list(reach = 10, decades = 10, steps = 200, halvings = 60)

reml_likelihood <- function(tau2, effects, variances) {
  weights <- 1 / (variances + tau2)
  centre <- sum(weights * effects) / sum(weights)
  -0.5 * (sum(log(variances + tau2)) + log(sum(weights)) + sum(weights * (effects - centre)^2))
}

# The slope of the restricted log-likelihood at tau^2.
reml_score <- function(tau2, effects, variances) {
  weights <- 1 / (variances + tau2)
  total <- sum(weights)
  centre <- sum(weights * effects) / total
  0.5 * (sum(weights^2 * (effects - centre)^2) - total + sum(weights^2) / total)
}

# The between-study variance by restricted maximum likelihood, never below zero. The likelihood can have a second,
# lower peak at zero, so it is read on a grid from zero to well past any plausible value, and the peak beside the best
# point is found by halving the interval in which its slope changes sign.
reml_tau2 <- function(effects, variances) {
  top <- pooling_grid$reach * max(stats::var(effects), variances)
  steps <- seq_len(pooling_grid$steps) - 1
  grid <- c(0, top * 10^(-pooling_grid$decades * (1 - steps / (pooling_grid$steps - 1))))
  heights <- vapply(grid, reml_likelihood, numeric(1), effects = effects, variances = variances)
  best <- which.max(heights)
  rising <- reml_score(grid[best], effects, variances) > 0
  low <- if (rising) grid[best] else grid[max(best - 1, 1)]
  high <- if (rising) grid[min(best + 1, length(grid))] else grid[best]
  for (halving in seq_len(pooling_grid$halvings)) {
    middle <- (low + high) / 2
    if (reml_score(middle, effects, variances) > 0) low <- middle else high <- middle
  }
  found <- (low + high) / 2
  if (reml_likelihood(found, effects, variances) > heights[1]) found else 0
}

# The pooled estimate and 95% interval (back on the ratio scale for ratios), tau^2 (0 for a fixed effect), Q with its
# degrees of freedom and p, I^2, and each study's share of the weight.
pool_studies <- function(estimates, lows, highs, method, ratio) {
  if (!(is.character(method) && length(method) == 1 && method %in% pooling_methods)) {
    stop(sprintf("hairline: forest: pooled '%s' must be 'fixed', 'random' or a list of estimate, low and high",
                 paste(format(method), collapse = ", ")), call. = FALSE)
  }
  to_scale <- if (ratio) log else identity
  effects <- to_scale(as.numeric(estimates))
  variances <- ((to_scale(as.numeric(highs)) - to_scale(as.numeric(lows))) / (2 * stats::qnorm(0.975)))^2
  if (length(effects) < 2) stop("hairline: forest: pooling needs at least two studies", call. = FALSE)
  if (!all(variances > 0)) {
    stop(paste("hairline: forest: pooling needs an interval of some width for every study; one has its low and",
               "high limits equal"), call. = FALSE)
  }
  fixed <- 1 / variances
  q <- sum(fixed * (effects - sum(fixed * effects) / sum(fixed))^2)
  df <- length(effects) - 1
  tau2 <- if (method == "random") reml_tau2(effects, variances) else 0
  weights <- 1 / (variances + tau2)
  centre <- sum(weights * effects) / sum(weights)
  error <- sqrt(1 / sum(weights))
  back <- if (ratio) exp else identity
  z <- stats::qnorm(0.975)
  list(estimate = back(centre), low = back(centre - z * error), high = back(centre + z * error), tau2 = tau2, q = q,
       df = df, p = stats::pchisq(q, df, lower.tail = FALSE), i2 = i_squared(fixed, tau2, q, df, method),
       weights = weights / sum(weights), method = method)
}

# The share of the variation that lies between the studies: (Q - df) / Q for a fixed effect, and for random effects
# tau^2 over itself plus the studies' typical variance, so it agrees with the tau^2 beside it (as metafor).
i_squared <- function(fixed, tau2, q, df, method) {
  if (method == "random") return(tau2 / (tau2 + df * sum(fixed) / (sum(fixed)^2 - sum(fixed^2))))
  if (q > 0) max(0, (q - df) / q) else 0
}

# Decimals that show tau^2 with two significant digits (at least two, at most six); 0 for none at all.
tau2_digits <- function(tau2) if (tau2 <= 0) 0 else min(6, max(2, ceiling(-log10(tau2)) + 1))

heterogeneity_text <- function(method, i2, tau2, p) {
  word(paste0("heterogeneity_", method), i2 = hl_format_percent(i2, 0), p = format_p(p),
       tau2 = hl_format_number(tau2, tau2_digits(tau2)))
}

# The pooled row hairline computes (pooled = "fixed" or "random"), the data with the model's weights unless `weight`
# gives the study's own, and the heterogeneity for the caption. As Python's pooled_by_model().
pooled_by_model <- function(data, study, estimate, low, high, weight, method, ratio) {
  check_columns(data, c(study, estimate, low, high))
  forest_check_rows(data, study, estimate, low, high, weight, ratio)
  found <- pool_studies(data[[estimate]], data[[low]], data[[high]], method, ratio)
  if (is.null(weight)) {
    data$.weight <- found$weights
    weight <- ".weight"
  }
  list(data = data, weight = weight,
       pooled = list(estimate = found$estimate, low = found$low, high = found$high,
                     label = word(paste0("pooled_", method))),
       heterogeneity = heterogeneity_text(method, found$i2, found$tau2, found$p))
}
