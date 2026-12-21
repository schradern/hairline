# Pooling the studies of a forest plot by inverse variance: a fixed effect, or random effects with tau^2 by REML (as
# metafor's rma() estimates it by default). Each study's standard error comes from its 95% interval, on the log scale
# for ratios. Heterogeneity is Cochran's Q with its p and Higgins' I^2 = (Q - df) / Q. As Python's stats/pooling.py.

pooling_methods <- c("fixed", "random")
pooling_iterations <- 100
pooling_converged <- 1e-10

reml_likelihood <- function(tau2, effects, variances) {
  weights <- 1 / (variances + tau2)
  centre <- sum(weights * effects) / sum(weights)
  -0.5 * (sum(log(variances + tau2)) + log(sum(weights)) + sum(weights * (effects - centre)^2))
}

# Fisher scoring from the DerSimonian-Laird value, never below zero, each step halved until the likelihood grows; a
# maximum at zero is taken as soon as the steps head for it.
reml_tau2 <- function(effects, variances) {
  weights <- 1 / variances
  centre <- sum(weights * effects) / sum(weights)
  q <- sum(weights * (effects - centre)^2)
  tau2 <- max(0, (q - (length(effects) - 1)) / (sum(weights) - sum(weights^2) / sum(weights)))
  likelihood <- reml_likelihood(tau2, effects, variances)
  for (iteration in seq_len(pooling_iterations)) {
    weights <- 1 / (variances + tau2)
    total <- sum(weights)
    centre <- sum(weights * effects) / total
    score <- 0.5 * (sum(weights^2 * (effects - centre)^2) - total + sum(weights^2) / total)
    information <- 0.5 * sum(weights^2) - sum(weights^3) / total + 0.5 * (sum(weights^2) / total)^2
    candidate <- max(0, tau2 + score / information)
    found <- reml_likelihood(candidate, effects, variances)
    if (score < 0 && reml_likelihood(0, effects, variances) >= found) return(0)
    while (found < likelihood && abs(candidate - tau2) > pooling_converged * max(1, tau2)) {
      candidate <- (candidate + tau2) / 2
      found <- reml_likelihood(candidate, effects, variances)
    }
    step <- candidate - tau2
    if (found >= likelihood) tau2 <- candidate
    likelihood <- max(likelihood, found)
    if (abs(step) < pooling_converged * max(1, tau2)) break
  }
  tau2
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
       df = df, p = stats::pchisq(q, df, lower.tail = FALSE), i2 = if (q > 0) max(0, (q - df) / q) else 0,
       weights = weights / sum(weights), method = method)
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
