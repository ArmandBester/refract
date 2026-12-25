# Shared ROUT helpers for nonlinear golden reference generators.

rout_control <- function() {
  nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-6)
}

p68_value <- function(residuals) {
  as.numeric(quantile(abs(residuals), 0.6827, type = 7))
}

rsdr_value <- function(residuals, n, k) {
  p68_value(residuals) * n / (n - k)
}

rout_test <- function(residuals, spread, q, df) {
  n <- length(residuals)
  absolute <- abs(residuals)
  order_abs <- order(absolute)
  tested_count <- max(1L, (3L * n) %/% 10L)
  start_rank <- n - tested_count + 1L
  flags <- rep(FALSE, n)
  tested <- rep(FALSE, n)
  t_ratio <- rep(NA_real_, n)
  p_values <- rep(NA_real_, n)
  thresholds <- rep(NA_real_, n)
  boundary <- NA_real_
  for (rank in start_rank:n) {
    pos <- order_abs[rank]
    threshold <- q * (n - (rank - 1)) / n
    ratio <- absolute[pos] / spread
    p_value <- 2 * pt(ratio, df = df, lower.tail = FALSE)
    tested[pos] <- TRUE
    t_ratio[pos] <- ratio
    p_values[pos] <- p_value
    thresholds[pos] <- threshold
    if (p_value <= threshold) {
      boundary <- absolute[pos]
      break
    }
  }
  if (!is.na(boundary)) flags <- absolute >= boundary
  list(
    flags = flags,
    tested = tested,
    t_ratio = t_ratio,
    p_values = p_values,
    thresholds = thresholds,
    tested_count = tested_count
  )
}

json_rout_points <- function(rows, x, y, residuals, flags, test) {
  entries <- character(length(x))
  optional <- function(value) if (is.na(value)) "null" else sprintf("%.17g", value)
  for (pos in seq_along(x)) {
    entries[pos] <- sprintf(
      '{"row_index": %d, "x": %.17g, "y": %.17g, "robust_residual": %.17g, "tested": %s, "t_ratio": %s, "p_value": %s, "threshold": %s, "is_outlier": %s}',
      rows[pos], x[pos], y[pos], residuals[pos],
      tolower(as.character(test$tested[pos])),
      optional(test$t_ratio[pos]),
      optional(test$p_values[pos]),
      optional(test$thresholds[pos]),
      tolower(as.character(flags[pos]))
    )
  }
  paste(entries, collapse = ", ")
}

rout_irls_fit <- function(formula, data, initial_fit, free_names, k, lower = NULL, upper = NULL) {
  n <- nrow(data)
  control <- rout_control()
  robust_fit <- initial_fit
  current_theta <- stats::coef(initial_fit)[free_names]
  converged <- FALSE
  for (iteration in seq_len(200)) {
    robust_residuals <- as.numeric(stats::residuals(robust_fit))
    spread <- rsdr_value(robust_residuals, n, k)
    if (!is.finite(spread) || spread <= 0) {
      stop("zero robust spread in golden case")
    }
    robust_weights <- 1 / (1 + (robust_residuals / spread)^2)
    step_args <- list(
      formula = formula,
      data = data,
      start = current_theta,
      weights = robust_weights,
      control = control
    )
    if (!is.null(lower)) {
      step_args$algorithm <- "port"
      step_args$lower <- lower
      step_args$upper <- upper
    }
    next_fit <- do.call(nls, step_args)
    next_theta <- stats::coef(next_fit)[free_names]
    if (max(abs(next_theta - current_theta)) <= 1e-9 * max(1, max(abs(next_theta)))) {
      robust_fit <- next_fit
      converged <- TRUE
      break
    }
    robust_fit <- next_fit
    current_theta <- next_theta
  }
  if (!converged) stop("robust fit did not converge in golden case")
  robust_fit
}
