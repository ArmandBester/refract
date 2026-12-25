#!/usr/bin/env Rscript

base_dir <- "backend/tests/golden/nonlinear_regression"
out_path <- file.path(base_dir, "expected.json")

cases <- list(
  list(
    input = "input_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 1),
    interpolation_y = c(5.5)
  ),
  list(
    input = "input_exponential_growth.csv",
    equation = "exponential_growth",
    label = "exponential growth",
    formula = "Y = Y0 * exp(k * X)",
    formula_rhs = "Y0 * exp(k * x)",
    start = c(Y0 = 1, k = 0.2)
  ),
  list(
    input = "input_one_phase_decay.csv",
    equation = "one_phase_decay",
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    formula_rhs = "Plateau + Span * exp(-k * x)",
    start = c(Plateau = 1.5, Span = 8.5, k = 0.4)
  ),
  list(
    input = "input_michaelis_menten.csv",
    equation = "michaelis_menten",
    label = "Michaelis-Menten",
    formula = "Y = Vmax * X / (Km + X)",
    formula_rhs = "Vmax * x / (Km + x)",
    start = c(Vmax = 100, Km = 5)
  ),
  list(
    input = "input_four_parameter_logistic.csv",
    equation = "four_parameter_logistic",
    label = "four-parameter logistic",
    formula = "Y = Bottom + (Top - Bottom) / (1 + 10^((LogEC50 - X) * HillSlope))",
    formula_rhs = "Bottom + (Top - Bottom) / (1 + 10^((LogEC50 - x) * HillSlope))",
    start = c(Bottom = 10, Top = 100, LogEC50 = 0, HillSlope = 1.2),
    interpolation_y = c(30)
  ),
  list(
    input = "input_gaussian.csv",
    equation = "gaussian",
    label = "Gaussian",
    formula = "Y = Baseline + Amplitude * exp(-0.5 * ((X - Mean) / SD)^2)",
    formula_rhs = "Baseline + Amplitude * exp(-0.5 * ((x - Mean) / SD)^2)",
    start = c(Baseline = 2, Amplitude = 8, Mean = 1, SD = 2),
    interpolation_y = c(6)
  ),
  list(
    input = "input_one_phase_decay.csv",
    equation = "one_phase_decay",
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    formula_rhs = "Plateau + Span * exp(-k * x)",
    start = c(Plateau = 2, Span = 8.5, k = 0.4),
    fixed_values = list(Plateau = 2)
  ),
  list(
    input = "input_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 1.6),
    bounds = list(Slope = list(lower = 1.5, upper = 1.8))
  ),
  list(
    input = "input_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 2.1),
    bounds = list(Slope = list(lower = 2.0))
  ),
  list(
    input = "input_one_phase_decay.csv",
    equation = "one_phase_decay",
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    formula_rhs = "Plateau + Span * exp(-k * x)",
    start = c(Plateau = 2, Span = 8.5, k = 0.45),
    fixed_values = list(Plateau = 2),
    bounds = list(k = list(lower = 0.4, upper = 0.6))
  ),
  list(
    input = "input_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 2.453333333333334, Slope = 1.7175757575757578),
    fixed_values = list(
      Intercept = 2.453333333333334,
      Slope = 1.7175757575757578
    ),
    interpolation_y = c(10)
  ),
  list(
    input = "input_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 1),
    weight_by = "inverse_y_squared",
    interpolation_y = c(5.5)
  ),
  list(
    input = "input_gaussian.csv",
    equation = "gaussian",
    label = "Gaussian",
    formula = "Y = Baseline + Amplitude * exp(-0.5 * ((X - Mean) / SD)^2)",
    formula_rhs = "Baseline + Amplitude * exp(-0.5 * ((x - Mean) / SD)^2)",
    start = c(Baseline = 2, Amplitude = 8, Mean = 1, SD = 2),
    weight_by = "inverse_y",
    interpolation_y = c(6)
  ),
  list(
    input = "input_one_phase_decay.csv",
    equation = "one_phase_decay",
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    formula_rhs = "Plateau + Span * exp(-k * x)",
    start = c(Plateau = 1.5, Span = 8.5, k = 0.4),
    weight_by = "inverse_x_squared",
    interpolation_y = c(4)
  ),
  list(
    input = "input_two_phase_decay.csv",
    equation = "two_phase_decay",
    label = "two-phase decay",
    formula = "Y = Plateau + Span1*exp(-k1*X) + Span2*exp(-k2*X)",
    formula_rhs = "Plateau + Span1 * exp(-k1 * x) + Span2 * exp(-k2 * x)",
    start = c(Plateau = 2, Span1 = 4, k1 = 1.5, Span2 = 6, k2 = 0.2)
  ),
  list(
    input = "input_three_parameter_logistic.csv",
    equation = "three_parameter_logistic",
    label = "three-parameter logistic",
    formula = "Y = Top / (1 + 10^((LogEC50 - X) * HillSlope))",
    formula_rhs = "Top / (1 + 10^((LogEC50 - x) * HillSlope))",
    start = c(Top = 100, LogEC50 = 0.5, HillSlope = 1.3),
    interpolation_y = c(50)
  ),
  list(
    input = "input_logistic_growth.csv",
    equation = "logistic_growth",
    label = "logistic growth",
    formula = "Y = Bottom + (Top - Bottom) / (1 + exp(-k * (X - X0)))",
    formula_rhs = "Bottom + (Top - Bottom) / (1 + exp(-k * (x - X0)))",
    start = c(Bottom = 2, Top = 10, k = 0.8, X0 = 3),
    interpolation_y = c(6)
  ),
  list(
    input = "input_gompertz.csv",
    equation = "gompertz",
    label = "Gompertz",
    formula = "Y = Bottom + (Top - Bottom) * exp(-exp(-k * (X - X0)))",
    formula_rhs = "Bottom + (Top - Bottom) * exp(-exp(-k * (x - X0)))",
    start = c(Bottom = 1, Top = 10, k = 0.6, X0 = 4)
  ),
  list(
    input = "input_hill.csv",
    equation = "hill",
    label = "Hill",
    formula = "Y = Vmax * X^h / (Kh^h + X^h)",
    formula_rhs = "Vmax * x^h / (Kh^h + x^h)",
    start = c(Vmax = 50, Kh = 4, h = 1.5)
  ),
  list(
    input = "input_one_site_binding.csv",
    equation = "one_site_binding",
    label = "one-site binding",
    formula = "Y = Bmax * X / (Kd + X)",
    formula_rhs = "Bmax * x / (Kd + x)",
    start = c(Bmax = 80, Kd = 6)
  ),
  list(
    input = "input_power.csv",
    equation = "power",
    label = "power",
    formula = "Y = a * X^b",
    formula_rhs = "a * x^b",
    start = c(a = 2.5, b = 1.7)
  ),
  list(
    input = "input_logarithmic.csv",
    equation = "logarithmic",
    label = "logarithmic",
    formula = "Y = a + b * ln(X)",
    formula_rhs = "a + b * log(x)",
    start = c(a = 3, b = 2.5)
  ),
  list(
    input = "input_quadratic.csv",
    equation = "quadratic",
    label = "quadratic",
    formula = "Y = a + b*X + c*X^2",
    formula_rhs = "a + b * x + c * x^2",
    start = c(a = 1.5, b = -0.8, c = 0.35)
  ),
  list(
    input = "input_exponential_decay.csv",
    equation = "exponential_decay",
    label = "exponential decay",
    formula = "Y = Y0 * exp(-k * X)",
    formula_rhs = "Y0 * exp(-k * x)",
    start = c(Y0 = 5, k = 0.6)
  ),
  list(
    input = "input_weibull.csv",
    equation = "weibull",
    label = "Weibull",
    formula = "Y = Span * exp(-(X / Scale)^Shape)",
    formula_rhs = "Span * exp(-(x / Scale)^Shape)",
    start = c(Span = 12, Scale = 4, Shape = 2)
  ),
  list(
    input = "input_inhibitor_dose_response.csv",
    equation = "inhibitor_dose_response",
    label = "inhibitor dose-response",
    formula = "Y = Bottom + (Top - Bottom) / (1 + X / IC50)",
    formula_rhs = "Bottom + (Top - Bottom) / (1 + x / IC50)",
    start = c(Bottom = 10, Top = 90, IC50 = 4),
    interpolation_y = c(30)
  ),
  list(
    input = "input_inverse_x.csv",
    equation = "inverse_x",
    label = "inverse X",
    formula = "Y = a + b / X",
    formula_rhs = "a + b / x",
    start = c(a = 2, b = 10)
  ),
  list(
    input = "input_sine_wave.csv",
    equation = "sine_wave",
    label = "sine wave",
    formula = "Y = Baseline + Amplitude * sin(Frequency * X + Phase)",
    formula_rhs = "Baseline + Amplitude * sin(Frequency * x + Phase)",
    start = c(Baseline = 4, Amplitude = 3, Frequency = 1.2, Phase = 0.5)
  ),
  list(
    input = "input_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 1),
    ci_method = "profile"
  ),
  list(
    input = "input_one_phase_decay.csv",
    equation = "one_phase_decay",
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    formula_rhs = "Plateau + Span * exp(-k * x)",
    start = c(Plateau = 1.5, Span = 8.5, k = 0.4),
    ci_method = "profile"
  ),
  list(
    input = "input_logistic_growth.csv",
    equation = "logistic_growth",
    label = "logistic growth",
    formula = "Y = Bottom + (Top - Bottom) / (1 + exp(-k * (X - X0)))",
    formula_rhs = "Bottom + (Top - Bottom) / (1 + exp(-k * (x - X0)))",
    start = c(Bottom = 2, Top = 10, k = 0.8, X0 = 3),
    ci_method = "profile"
  ),
  list(
    input = "input_one_phase_decay.csv",
    equation = "one_phase_decay",
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    formula_rhs = "Plateau + Span * exp(-k * x)",
    start = c(Plateau = 2, Span = 8.5, k = 0.4),
    fixed_values = list(Plateau = 2),
    ci_method = "profile"
  ),
  list(
    input = "input_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 1),
    weight_by = "inverse_y_squared",
    ci_method = "profile"
  ),
  list(
    input = "input_rout_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 1),
    robust_method = "rout"
  ),
  list(
    input = "input_rout_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 1),
    robust_method = "rout",
    rout_q = 0.05
  ),
  list(
    input = "input_rout_decay.csv",
    equation = "one_phase_decay",
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    formula_rhs = "Plateau + Span * exp(-k * x)",
    start = c(Plateau = 1.5, Span = 8.5, k = 0.4),
    robust_method = "rout"
  ),
  list(
    input = "input_one_phase_decay.csv",
    equation = "one_phase_decay",
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    formula_rhs = "Plateau + Span * exp(-k * x)",
    start = c(Plateau = 1.5, Span = 8.5, k = 0.4),
    robust_method = "rout"
  ),
  list(
    input = "input_rout_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 1.6, Slope = 1),
    fixed_values = list(Intercept = 1.6),
    robust_method = "rout"
  ),
  list(
    input = "input_rout_linear.csv",
    equation = "linear",
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    formula_rhs = "Intercept + Slope * x",
    start = c(Intercept = 0, Slope = 0.5),
    bounds = list(Slope = list(lower = 0.4, upper = 0.6)),
    robust_method = "rout"
  )
)

confidence_level <- 0.95
alpha <- 0.05
case_entries <- character(length(cases))

json_number_map <- function(values) {
  if (length(values) == 0) return("null")
  inner <- paste(
    sprintf('"%s": %.17g', names(values), as.numeric(values)),
    collapse = ", "
  )
  paste0("{", inner, "}")
}

json_bounds <- function(bounds) {
  if (length(bounds) == 0) return("null")
  parts <- vapply(
    names(bounds),
    function(name) {
      bound <- bounds[[name]]
      lower <- if (is.null(bound$lower)) "null" else sprintf("%.17g", bound$lower)
      upper <- if (is.null(bound$upper)) "null" else sprintf("%.17g", bound$upper)
      sprintf('"%s": {"lower": %s, "upper": %s}', name, lower, upper)
    },
    character(1)
  )
  paste0("{", paste(parts, collapse = ", "), "}")
}

central_difference_gradient <- function(fn, x, theta) {
  gradient <- matrix(0, nrow = length(x), ncol = length(theta))
  for (j in seq_along(theta)) {
    step <- 1e-6 * max(1, abs(theta[[j]]))
    plus <- theta
    minus <- theta
    plus[[j]] <- plus[[j]] + step
    minus[[j]] <- minus[[j]] - step
    gradient[, j] <- (fn(x, plus) - fn(x, minus)) / (2 * step)
  }
  gradient
}

json_band <- function(grid, lower, upper) {
  paste(
    sprintf(
      '{"x": %.17g, "lower": %.17g, "upper": %.17g}',
      grid, lower, upper
    ),
    collapse = ", "
  )
}

json_targets <- function(targets) {
  if (is.null(targets)) return("null")
  paste0(
    "[",
    paste(sprintf("%.17g", as.numeric(targets)), collapse = ", "),
    "]"
  )
}

find_roots <- function(fn, x_min, x_max, target) {
  grid <- seq(x_min, x_max, length.out = 1001)
  vals <- fn(grid) - target
  roots <- numeric(0)
  for (k in seq_along(grid)) {
    if (is.finite(vals[k]) && vals[k] == 0) roots <- c(roots, grid[k])
  }
  for (k in seq_len(length(grid) - 1)) {
    a <- vals[k]
    b <- vals[k + 1]
    if (is.finite(a) && is.finite(b) && a != 0 && b != 0 && a * b < 0) {
      root <- tryCatch(
        uniroot(
          function(xv) fn(xv) - target,
          lower = grid[k],
          upper = grid[k + 1],
          tol = 1e-12
        )$root,
        error = function(e) NA_real_
      )
      if (is.finite(root)) roots <- c(roots, root)
    }
  }
  roots <- sort(roots)
  unique_roots <- numeric(0)
  for (r in roots) {
    if (
      length(unique_roots) == 0 ||
        abs(r - unique_roots[[length(unique_roots)]]) > 1e-9 * max(1, abs(r))
    ) {
      unique_roots <- c(unique_roots, r)
    }
  }
  unique_roots
}

interpolation_interval <- function(
  fn, fn_theta, root, theta, covariance, t_critical
) {
  if (is.null(covariance) || length(theta) == 0) {
    return(c(NA_real_, NA_real_))
  }
  x_step <- 1e-6 * max(1, abs(root))
  slope <- (fn(root + x_step) - fn(root - x_step)) / (2 * x_step)
  gradient <- central_difference_gradient(fn_theta, root, theta)
  if (!is.finite(slope) || slope == 0) return(c(NA_real_, NA_real_))
  variance <- rowSums((gradient %*% covariance) * gradient)
  width <- t_critical * sqrt(max(0, variance)) / abs(slope)
  if (!is.finite(width)) return(c(NA_real_, NA_real_))
  c(root - width, root + width)
}

json_interpolations <- function(
  targets, fn, x_min, x_max, fn_theta, theta, covariance, t_critical
) {
  if (is.null(targets) || length(targets) == 0) return("[]")
  entries <- character(0)
  for (target in targets) {
    roots <- find_roots(fn, x_min, x_max, target)
    for (root in roots) {
      ci <- interpolation_interval(
        fn, fn_theta, root, theta, covariance, t_critical
      )
      lower <- if (is.na(ci[1])) "null" else sprintf("%.17g", ci[1])
      upper <- if (is.na(ci[2])) "null" else sprintf("%.17g", ci[2])
      entries <- c(
        entries,
        sprintf(
          '{"target_y": %.17g, "x": %.17g, "ci_lower": %s, "ci_upper": %s}',
          target, root, lower, upper
        )
      )
    }
  }
  if (length(entries) == 0) return("[]")
  paste0("[", paste(entries, collapse = ", "), "]")
}

json_residual_points <- function(
  x, y, residuals_values, residual_se, diagnostic_residuals = NULL
) {
  fitted <- y - residuals_values
  source <- if (is.null(diagnostic_residuals)) residuals_values else diagnostic_residuals
  standardized <- if (residual_se > 0) source / residual_se else source * 0
  paste(
    sprintf(
      '{"x": %.17g, "fitted": %.17g, "residual": %.17g, "standardized_residual": %.17g}',
      x, fitted, residuals_values, standardized
    ),
    collapse = ", "
  )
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

json_position_points <- function(rows, x, y, residuals, flags, test) {
  entries <- character(length(x))
  for (pos in seq_along(x)) {
    optional_number <- function(value) {
      if (is.na(value)) "null" else sprintf("%.17g", value)
    }
    entries[pos] <- sprintf(
      '{"row_index": %d, "x": %.17g, "y": %.17g, "robust_residual": %.17g, "tested": %s, "t_ratio": %s, "p_value": %s, "threshold": %s, "is_outlier": %s}',
      rows[pos], x[pos], y[pos], residuals[pos],
      tolower(as.character(test$tested[pos])),
      optional_number(test$t_ratio[pos]),
      optional_number(test$p_values[pos]),
      optional_number(test$thresholds[pos]),
      tolower(as.character(flags[pos]))
    )
  }
  paste(entries, collapse = ", ")
}

json_residual_guides <- function(standardized) {
  finite_index <- which(is.finite(standardized))
  order_json <- if (length(finite_index) == 0) {
    "[]"
  } else {
    paste0(
      "[",
      paste(
        sprintf(
          '{"order": %d, "standardized_residual": %.17g}',
          finite_index, standardized[finite_index]
        ),
        collapse = ", "
      ),
      "]"
    )
  }
  qq_values <- sort(standardized[finite_index])
  qq_json <- if (length(qq_values) == 0) {
    "[]"
  } else {
    paste0(
      "[",
      paste(
        sprintf(
          '{"theoretical": %.17g, "standardized_residual": %.17g}',
          qnorm(ppoints(length(qq_values))), qq_values
        ),
        collapse = ", "
      ),
      "]"
    )
  }
  list(order = order_json, qq = qq_json)
}

weight_vector <- function(weight_by, x, y) {
  if (weight_by == "none") {
    return(list(valid = rep(TRUE, length(x)), weights = rep(1, length(x))))
  }
  if (weight_by == "inverse_x_squared") {
    valid <- is.finite(x) & x != 0
    weights <- rep(1, length(x))
    weights[valid] <- 1 / (x[valid]^2)
  } else if (weight_by == "inverse_y") {
    valid <- is.finite(y) & y > 0
    weights <- rep(1, length(x))
    weights[valid] <- 1 / y[valid]
  } else if (weight_by == "inverse_y_squared") {
    valid <- is.finite(y) & y > 0
    weights <- rep(1, length(x))
    weights[valid] <- 1 / (y[valid]^2)
  } else {
    stop("unknown weight_by")
  }
  valid <- valid & is.finite(weights) & weights > 0
  list(valid = valid, weights = weights)
}

for (i in seq_along(cases)) {
  case <- cases[[i]]
  data <- read.csv(file.path(base_dir, case$input), check.names = FALSE)
  x <- as.numeric(data[["X"]])
  y <- as.numeric(data[["Y"]])
  n_pairs <- length(x)
  weight_by <- if (is.null(case$weight_by)) "none" else case$weight_by
  weighted <- weight_vector(weight_by, x, y)
  valid_weight <- weighted$valid
  weights <- weighted$weights
  weighted_out_pairs <- sum(!valid_weight)
  x <- x[valid_weight]
  y <- y[valid_weight]
  weights <- weights[valid_weight]
  n <- length(x)
  parameter_names <- names(case$start)
  p <- length(parameter_names)
  fixed <- if (is.null(case$fixed_values)) list() else case$fixed_values
  bounds <- if (is.null(case$bounds)) list() else case$bounds
  fixed_names <- names(fixed)
  free_names <- parameter_names[!(parameter_names %in% fixed_names)]
  fitted_count <- length(free_names)
  df <- n - fitted_count
  rhs <- case$formula_rhs
  for (name in fixed_names) {
    replacement <- sprintf("(%.17g)", fixed[[name]])
    rhs <- gsub(paste0("\\b", name, "\\b"), replacement, rhs, perl = TRUE)
  }

  fit <- NULL
  residuals_values <- NULL
  if (fitted_count > 0) {
    free_start <- case$start[free_names]
    arguments <- list(
      formula = as.formula(paste("y ~", rhs)),
      data = data.frame(x = x, y = y),
      start = free_start,
      weights = weights,
      control = nls.control(maxiter = 200, minFactor = 1e-12)
    )
    if (length(bounds) > 0) {
      lower <- stats::setNames(rep(-Inf, fitted_count), free_names)
      upper <- stats::setNames(rep(Inf, fitted_count), free_names)
      for (name in names(bounds)) {
        if (!is.null(bounds[[name]]$lower)) lower[[name]] <- bounds[[name]]$lower
        if (!is.null(bounds[[name]]$upper)) upper[[name]] <- bounds[[name]]$upper
      }
      arguments$algorithm <- "port"
      arguments$lower <- lower
      arguments$upper <- upper
    }
    fit <- do.call(nls, arguments)
    s <- summary(fit)
    coef_matrix <- coef(s)
    residuals_values <- residuals(fit)
  } else {
    predicted <- eval(str2lang(rhs), envir = list(x = x))
    residuals_values <- y - predicted
  }

  robust_method <- if (is.null(case$robust_method)) "none" else case$robust_method
  rout_q <- if (is.null(case$rout_q)) 0.01 else case$rout_q
  rout_json <- "null"
  if (robust_method == "rout" && !is.null(fit) && fitted_count > 0) {
    robust_control <- nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-6)
    robust_fit <- fit
    current_theta <- coef(fit)[free_names]
    converged <- FALSE
    for (iteration in seq_len(200)) {
      robust_residuals <- residuals(robust_fit)
      spread <- rsdr_value(robust_residuals, n, fitted_count)
      if (!is.finite(spread) || spread <= 0) {
        stop("zero robust spread in golden case")
      }
      robust_weights <- 1 / (1 + (robust_residuals / spread)^2)
      step_args <- list(
        formula = as.formula(paste("y ~", rhs)),
        data = data.frame(x = x, y = y),
        start = current_theta,
        weights = robust_weights,
        control = robust_control
      )
      if (length(bounds) > 0) {
        step_args$algorithm <- "port"
        step_args$lower <- lower
        step_args$upper <- upper
      }
      next_fit <- do.call(nls, step_args)
      next_theta <- coef(next_fit)[free_names]
      if (max(abs(next_theta - current_theta)) <= 1e-9 * max(1, max(abs(next_theta)))) {
        robust_fit <- next_fit
        converged <- TRUE
        break
      }
      robust_fit <- next_fit
      current_theta <- next_theta
    }
    if (!converged) stop("robust fit did not converge in golden case")
    robust_residuals <- residuals(robust_fit)
    robust_spread <- rsdr_value(robust_residuals, n, fitted_count)
    rout_df <- n - fitted_count
    test <- rout_test(robust_residuals, robust_spread, rout_q, rout_df)
    flags <- test$flags
    outlier_count <- sum(flags)
    kept <- !flags
    kept_n <- sum(kept)
    row_ids <- seq_along(x) - 1L
    points_json <- json_position_points(
      row_ids, x, y, robust_residuals, flags, test
    )
    robust_param_json <- paste(
      vapply(
        free_names,
        function(name) sprintf('{"name": "%s", "estimate": %.17g}', name, coef(robust_fit)[[name]]),
        character(1)
      ),
      collapse = ", "
    )
    rout_json <- sprintf(
      '{"q": %.17g, "df": %d, "rsdr": %.17g, "tested_count": %d, "outlier_count": %d, "kept_n": %d, "robust_parameters": [%s], "points": [%s]}',
      rout_q,
      as.integer(rout_df),
      robust_spread,
      as.integer(test$tested_count),
      as.integer(outlier_count),
      as.integer(kept_n),
      robust_param_json,
      points_json
    )
    if (outlier_count > 0) {
      x <- x[kept]
      y <- y[kept]
      weights <- weights[kept]
      n <- length(x)
      df <- n - fitted_count
      refit_args <- list(
        formula = as.formula(paste("y ~", rhs)),
        data = data.frame(x = x, y = y),
        start = case$start[free_names],
        weights = weights,
        control = robust_control
      )
      if (length(bounds) > 0) {
        refit_args$algorithm <- "port"
        refit_args$lower <- lower
        refit_args$upper <- upper
      }
      fit <- do.call(nls, refit_args)
      s <- summary(fit)
      coef_matrix <- coef(s)
      residuals_values <- residuals(fit)
    }
  }

  estimates <- stats::setNames(numeric(p), parameter_names)
  standard_errors <- stats::setNames(rep(NA_real_, p), parameter_names)
  t_values <- stats::setNames(rep(NA_real_, p), parameter_names)
  p_values <- stats::setNames(rep(NA_real_, p), parameter_names)
  ci_lower <- stats::setNames(rep(NA_real_, p), parameter_names)
  ci_upper <- stats::setNames(rep(NA_real_, p), parameter_names)
  t_critical <- qt((1 + confidence_level) / 2, df)
  ci_method <- if (is.null(case$ci_method)) "wald" else case$ci_method
  for (name in parameter_names) {
    if (name %in% fixed_names) {
      estimates[[name]] <- fixed[[name]]
    } else {
      estimates[[name]] <- coef_matrix[name, "Estimate"]
      standard_errors[[name]] <- coef_matrix[name, "Std. Error"]
      t_values[[name]] <- coef_matrix[name, "t value"]
      p_values[[name]] <- coef_matrix[name, "Pr(>|t|)"]
      ci_lower[[name]] <- estimates[[name]] - t_critical * standard_errors[[name]]
      ci_upper[[name]] <- estimates[[name]] + t_critical * standard_errors[[name]]
    }
  }
  if (ci_method == "profile" && !is.null(fit)) {
    for (name in free_names) {
      profile_ci <- tryCatch(
        confint(fit, parm = name, level = confidence_level),
        error = function(e) NULL
      )
      if (is.null(profile_ci)) {
        ci_lower[[name]] <- NA_real_
        ci_upper[[name]] <- NA_real_
      } else {
        ci_lower[[name]] <- profile_ci[[1]]
        ci_upper[[name]] <- profile_ci[[2]]
      }
    }
  }

  format_optional_number <- function(value) {
    if (is.na(value)) "null" else sprintf("%.17g", value)
  }
  parameter_json <- paste(
    vapply(
      parameter_names,
      function(name) {
        if (name %in% fixed_names) {
          sprintf(
            '{"name": "%s", "estimate": %.17g, "standard_error": null, "t": null, "p_value": null, "ci_lower": null, "ci_upper": null, "fixed": true}',
            name,
            estimates[[name]]
          )
        } else {
          sprintf(
            '{"name": "%s", "estimate": %.17g, "standard_error": %.17g, "t": %.17g, "p_value": %.17g, "ci_lower": %s, "ci_upper": %s, "fixed": false}',
            name,
            estimates[[name]],
            standard_errors[[name]],
            t_values[[name]],
            p_values[[name]],
            format_optional_number(ci_lower[[name]]),
            format_optional_number(ci_upper[[name]])
          )
        }
      },
      character(1)
    ),
    collapse = ", "
  )

  rss <- sum(weights * residuals_values^2)
  weighted_mean <- sum(weights * y) / sum(weights)
  tss <- sum(weights * (y - weighted_mean)^2)
  r_squared <- 1 - rss / tss
  adjusted_r_squared <- 1 - (1 - r_squared) * (n - 1) / df
  residual_se <- sqrt(rss / df)
  weighted_residuals <- sqrt(weights) * residuals_values

  sh <- shapiro.test(weighted_residuals)
  res_signs <- sign(weighted_residuals)
  res_signs <- res_signs[res_signs != 0]
  runs <- 1 + sum(diff(res_signs) != 0)
  n_pos <- sum(res_signs > 0)
  n_neg <- length(res_signs) - n_pos
  expected_runs <- (2 * n_pos * n_neg) / (n_pos + n_neg) + 1
  var_runs <- (2 * n_pos * n_neg * (2 * n_pos * n_neg - n_pos - n_neg)) /
    ((n_pos + n_neg)^2 * (n_pos + n_neg - 1))
  runs_z <- (runs - expected_runs) / sqrt(var_runs)
  runs_p <- 2 * pnorm(-abs(runs_z))

  grid <- seq(min(x), max(x), length.out = 100)
  if (!is.null(fit)) {
    curve_y <- as.numeric(predict(fit, newdata = data.frame(x = grid)))
  } else {
    curve_y <- as.numeric(eval(str2lang(rhs), envir = list(x = grid)))
  }
  curve_json <- paste(
    sprintf('{"x": %.17g, "y": %.17g}', grid, curve_y),
    collapse = ", "
  )
  residuals_json <- paste(sprintf("%.17g", weighted_residuals), collapse = ", ")
  single_fn <- function(x_value, theta) {
    if (length(theta) > 0) {
      values <- stats::setNames(as.list(theta), free_names)
      as.numeric(eval(str2lang(rhs), envir = c(list(x = x_value), values)))
    } else {
      as.numeric(eval(str2lang(rhs), envir = list(x = x_value)))
    }
  }
  theta <- if (!is.null(fit)) as.numeric(coef(fit)[free_names]) else numeric(0)
  covariance <- if (!is.null(fit) && length(free_names) > 0) vcov(fit) else NULL
  band_json <- ""
  prediction_json <- ""
  if (!is.null(fit)) {
    gradient <- central_difference_gradient(single_fn, grid, theta)
    variance <- rowSums((gradient %*% covariance) * gradient)
    half_width <- t_critical * sqrt(pmax(0, variance))
    band_json <- json_band(grid, curve_y - half_width, curve_y + half_width)
    if (weight_by == "none") {
      prediction_half <- t_critical * sqrt(residual_se^2 + pmax(0, variance))
      prediction_json <- json_band(
        grid, curve_y - prediction_half, curve_y + prediction_half
      )
    }
  }
  interpolation_targets <- if (is.null(case$interpolation_y)) NULL else case$interpolation_y
  interpolations_json <- json_interpolations(
    interpolation_targets,
    function(x_value) single_fn(x_value, theta),
    min(x),
    max(x),
    single_fn,
    theta,
    covariance,
    t_critical
  )
  residual_points_json <- json_residual_points(
    x, y, residuals_values, residual_se, weighted_residuals
  )
  standardized_values <- if (residual_se > 0) {
    weighted_residuals / residual_se
  } else {
    weighted_residuals * 0
  }
  residual_guides <- json_residual_guides(standardized_values)
  start_json <- paste(
    sprintf('"%s": %.17g', parameter_names, as.numeric(case$start)),
    collapse = ", "
  )
  free_start_json <- paste(
    sprintf('"%s": %.17g', free_names, as.numeric(case$start[free_names])),
    collapse = ", "
  )

  case_entries[i] <- sprintf(
    '{
    "input": "%s",
    "params": {
      "equation": "%s",
      "confidence_level": %g,
      "alpha": %g,
      "fixed_values": %s,
      "bounds": %s,
      "interpolation_y": %s,
      "weight_by": "%s",
      "ci_method": "%s",
      "robust_method": "%s",
      "rout_q": %g,
      "initial_values": {%s}
    },
    "x_column_index": 0,
    "x_column_title": "X",
    "y_results": [
      {
        "column_index": 1,
        "title": "Y",
        "n_pairs": %d,
        "missing_pairs": 0,
        "non_numeric_pairs": 0,
        "weighted_out_pairs": %d,
        "x_title": "X",
        "fit": {
          "available": true,
          "equation": "%s",
          "equation_label": "%s",
          "formula": "%s",
          "n": %d,
          "parameter_count": %d,
          "fitted_parameter_count": %d,
          "residual_degrees_of_freedom": %d,
          "initial_values": {%s},
          "parameters": [%s],
          "r_squared": %.17g,
          "adjusted_r_squared": %.17g,
          "residual_standard_error": %.17g,
          "curve": [%s],
          "confidence_band": [%s],
          "prediction_band": [%s],
          "rout": %s,
          "residual_points": [%s],
          "residual_order": %s,
          "normal_qq": %s,
          "interpolations": %s
        },
        "diagnostics": {
          "shapiro_wilk_statistic": %.17g,
          "shapiro_wilk_p_value": %.17g,
          "runs": %d,
          "expected_runs": %.17g,
          "runs_z": %.17g,
          "runs_p_value": %.17g,
          "residuals": [%s]
        }
      }
    ]
  }',
    case$input,
    case$equation,
    confidence_level,
    alpha,
    json_number_map(fixed),
    json_bounds(bounds),
    json_targets(interpolation_targets),
    weight_by,
    ci_method,
    robust_method,
    rout_q,
    free_start_json,
    n_pairs,
    weighted_out_pairs,
    case$equation,
    case$label,
    case$formula,
    n,
    p,
    fitted_count,
    as.integer(df),
    start_json,
    parameter_json,
    r_squared,
    adjusted_r_squared,
    residual_se,
    curve_json,
    band_json,
    prediction_json,
    rout_json,
    residual_points_json,
    residual_guides$order,
    residual_guides$qq,
    interpolations_json,
    as.numeric(sh$statistic),
    as.numeric(sh$p.value),
    as.integer(runs),
    expected_runs,
    runs_z,
    runs_p,
    residuals_json
  )
}

global_data <- read.csv(file.path(base_dir, "input_global.csv"), check.names = FALSE)
global_groups <- c("Y1", "Y2")
equation_parameters <- list(
  linear = c("Intercept", "Slope"),
  one_phase_decay = c("Plateau", "Span", "k")
)
equation_formulas <- list(
  linear = "Y = Intercept + Slope * X",
  one_phase_decay = "Y = Plateau + Span * exp(-k * X)"
)
equation_rhs <- list(
  linear = "Intercept + Slope * x",
  one_phase_decay = "Plateau + Span * exp(-k * x)"
)
global_cases <- list(
  list(
    equation = "linear",
    label = "straight line",
    shared = c("Slope"),
    fixed = list(),
    bounds = list(),
    start = c(Intercept = 4, Slope = 0.1),
    r_map = list(Y1 = c(Intercept = "Intercept1"), Y2 = c(Intercept = "Intercept2")),
    interpolation_y = c(10)
  ),
  list(
    equation = "one_phase_decay",
    label = "one-phase decay",
    shared = c("Plateau"),
    fixed = list(),
    bounds = list(k = list(lower = 0.05, upper = 2)),
    start = c(Plateau = 3, Span = 5, k = 0.45),
    r_map = list(
      Y1 = c(Span = "Span1", k = "k1"),
      Y2 = c(Span = "Span2", k = "k2")
    ),
    interpolation_y = c(4)
  ),
  list(
    equation = "one_phase_decay",
    label = "one-phase decay",
    shared = c("Plateau", "Span", "k"),
    fixed = list(),
    bounds = list(),
    start = c(Plateau = 3, Span = 5, k = 0.5),
    r_map = list(),
    interpolation_y = c(4)
  ),
  list(
    equation = "one_phase_decay",
    label = "one-phase decay",
    shared = c("Span"),
    fixed = list(Plateau = 2),
    bounds = list(),
    start = c(Span = 5, k = 0.5),
    r_map = list(Y1 = c(k = "k1"), Y2 = c(k = "k2")),
    interpolation_y = c(4)
  ),
  list(
    equation = "linear",
    label = "straight line",
    shared = c("Slope"),
    fixed = list(),
    bounds = list(),
    start = c(Intercept = 4, Slope = 0.1),
    r_map = list(Y1 = c(Intercept = "Intercept1"), Y2 = c(Intercept = "Intercept2")),
    interpolation_y = c(10),
    weight_by = "inverse_y_squared"
  ),
  list(
    equation = "linear",
    label = "straight line",
    shared = c("Slope"),
    fixed = list(),
    bounds = list(),
    start = c(Intercept = 4, Slope = 0.1),
    r_map = list(Y1 = c(Intercept = "Intercept1"), Y2 = c(Intercept = "Intercept2")),
    ci_method = "profile"
  ),
  list(
    equation = "one_phase_decay",
    label = "one-phase decay",
    shared = c("Plateau"),
    fixed = list(),
    bounds = list(),
    start = c(Plateau = 3, Span = 5, k = 0.45),
    r_map = list(
      Y1 = c(Span = "Span1", k = "k1"),
      Y2 = c(Span = "Span2", k = "k2")
    ),
    ci_method = "profile"
  )
)

global_entries <- character(length(global_cases))
for (i in seq_along(global_cases)) {
  case <- global_cases[[i]]
  parameter_names <- equation_parameters[[case$equation]]
  shared <- case$shared
  fixed <- case$fixed
  bounds <- case$bounds
  r_map <- case$r_map
  fixed_names <- names(fixed)
  free_names <- parameter_names[!(parameter_names %in% fixed_names)]

  long <- rbind(
    data.frame(x = global_data$X, y = global_data$Y1, g = 1),
    data.frame(x = global_data$X, y = global_data$Y2, g = 2)
  )
  long <- long[!is.na(long$y), ]
  original_n_by_group <- c(
    sum(long$g == 1),
    sum(long$g == 2)
  )
  weight_by <- if (is.null(case$weight_by)) "none" else case$weight_by
  weighted <- weight_vector(weight_by, long$x, long$y)
  valid_weight <- weighted$valid
  long$weight <- weighted$weights
  weighted_out_by_group <- c(
    original_n_by_group[1] - sum(valid_weight & long$g == 1),
    original_n_by_group[2] - sum(valid_weight & long$g == 2)
  )
  long <- long[valid_weight, ]
  n <- nrow(long)

  start <- numeric(0)
  for (name in free_names) {
    if (name %in% shared) {
      start[[name]] <- case$start[[name]]
    } else {
      for (g in 1:2) {
        r_name <- r_map[[paste0("Y", g)]][[name]]
        start[[r_name]] <- case$start[[name]]
      }
    }
  }

  rhs <- equation_rhs[[case$equation]]
  for (name in parameter_names) {
    if (name %in% fixed_names) {
      replacement <- sprintf("(%.17g)", fixed[[name]])
    } else if (name %in% shared) {
      replacement <- name
    } else {
      terms <- vapply(
        1:2,
        function(g) sprintf("%s * I(g == %d)", r_map[[paste0("Y", g)]][[name]], g),
        character(1)
      )
      replacement <- paste0("(", paste(terms, collapse = " + "), ")")
    }
    rhs <- gsub(paste0("\\b", name, "\\b"), replacement, rhs, perl = TRUE)
  }

  arguments <- list(
    formula = as.formula(paste("y ~", rhs)),
    data = long,
    start = start,
    weights = long$weight,
    control = nls.control(maxiter = 200, minFactor = 1e-12)
  )
  if (length(bounds) > 0) {
    lower <- stats::setNames(rep(-Inf, length(start)), names(start))
    upper <- stats::setNames(rep(Inf, length(start)), names(start))
    for (name in names(bounds)) {
      r_names <- if (name %in% shared) name else {
        unlist(lapply(1:2, function(g) r_map[[paste0("Y", g)]][[name]]))
      }
      for (r_name in r_names) {
        if (!is.null(bounds[[name]]$lower)) lower[[r_name]] <- bounds[[name]]$lower
        if (!is.null(bounds[[name]]$upper)) upper[[r_name]] <- bounds[[name]]$upper
      }
    }
    arguments$algorithm <- "port"
    arguments$lower <- lower
    arguments$upper <- upper
  }
  fit <- do.call(nls, arguments)
  s <- summary(fit)
  coef_matrix <- coef(s)
  fit_coef <- coef(fit)
  fitted_count <- length(start)
  df <- n - fitted_count
  t_critical <- qt((1 + confidence_level) / 2, df)
  ci_method <- if (is.null(case$ci_method)) "wald" else case$ci_method
  profile_ci <- list()
  if (ci_method == "profile") {
    for (r_name in names(start)) {
      profile_ci[[r_name]] <- tryCatch(
        confint(fit, parm = r_name, level = confidence_level),
        error = function(e) NULL
      )
    }
  }
  format_optional_number <- function(value) {
    if (is.na(value)) "null" else sprintf("%.17g", value)
  }

  free_param_json <- function(name, r_name) {
    estimate <- fit_coef[[r_name]]
    se <- coef_matrix[r_name, "Std. Error"]
    lower <- estimate - t_critical * se
    upper <- estimate + t_critical * se
    if (ci_method == "profile") {
      ci <- profile_ci[[r_name]]
      if (is.null(ci)) {
        lower <- NA_real_
        upper <- NA_real_
      } else {
        lower <- ci[[1]]
        upper <- ci[[2]]
      }
    }
    sprintf(
      '{"name": "%s", "estimate": %.17g, "standard_error": %.17g, "t": %.17g, "p_value": %.17g, "ci_lower": %s, "ci_upper": %s, "fixed": false}',
      name,
      estimate,
      se,
      coef_matrix[r_name, "t value"],
      coef_matrix[r_name, "Pr(>|t|)"],
      format_optional_number(lower),
      format_optional_number(upper)
    )
  }
  fixed_param_json <- function(name, value) {
    sprintf(
      '{"name": "%s", "estimate": %.17g, "standard_error": null, "t": null, "p_value": null, "ci_lower": null, "ci_upper": null, "fixed": true}',
      name,
      value
    )
  }

  global_param_entries <- character(0)
  for (name in parameter_names) {
    if (name %in% fixed_names) {
      global_param_entries <- c(global_param_entries, fixed_param_json(name, fixed[[name]]))
    } else if (name %in% shared) {
      global_param_entries <- c(global_param_entries, free_param_json(name, name))
    }
  }
  global_param_json <- paste(global_param_entries, collapse = ", ")

  global_init_names <- parameter_names[parameter_names %in% c(fixed_names, shared)]
  global_init_parts <- vapply(
    global_init_names,
    function(name) {
      value <- if (name %in% fixed_names) fixed[[name]] else case$start[[name]]
      sprintf('"%s": %.17g', name, value)
    },
    character(1)
  )
  global_start_json <- paste(global_init_parts, collapse = ", ")

  residuals_all <- residuals(fit)
  weighted_all <- sqrt(long$weight) * residuals_all
  rss <- sum(long$weight * residuals_all^2)
  weighted_mean <- sum(long$weight * long$y) / sum(long$weight)
  tss <- sum(long$weight * (long$y - weighted_mean)^2)
  r_squared <- 1 - rss / tss
  adjusted_r_squared <- 1 - (1 - r_squared) * (n - 1) / df
  residual_se <- sqrt(rss / df)
  joint_names <- character(0)
  for (name in free_names) {
    if (name %in% shared) joint_names <- c(joint_names, name)
  }
  for (g in 1:2) {
    for (name in free_names) {
      if (!(name %in% shared)) {
        joint_names <- c(joint_names, r_map[[paste0("Y", g)]][[name]])
      }
    }
  }
  joint_theta <- as.numeric(fit_coef[joint_names])
  joint_covariance <- vcov(fit)[joint_names, joint_names, drop = FALSE]
  global_predict <- function(x_value, group, theta) {
    values <- stats::setNames(as.list(theta), joint_names)
    as.numeric(eval(str2lang(rhs), envir = c(list(x = x_value, g = group), values)))
  }

  y_entries <- character(2)
  for (g in 1:2) {
    title <- global_groups[[g]]
    y_group <- long$y[long$g == g]
    x_group <- long$x[long$g == g]
    weight_group <- long$weight[long$g == g]
    res_group <- residuals_all[long$g == g]
    weighted_res_group <- weighted_all[long$g == g]
    rss_group <- sum(weight_group * res_group^2)
    group_mean <- sum(weight_group * y_group) / sum(weight_group)
    tss_group <- sum(weight_group * (y_group - group_mean)^2)
    r2_group <- 1 - rss_group / tss_group
    grid <- seq(min(x_group), max(x_group), length.out = 100)
    curve_y <- as.numeric(predict(fit, newdata = data.frame(x = grid, g = g)))
    curve_json <- paste(sprintf('{"x": %.17g, "y": %.17g}', grid, curve_y), collapse = ", ")
    grad_g <- central_difference_gradient(
      function(x_value, theta) global_predict(x_value, g, theta),
      grid,
      joint_theta
    )
    variance_g <- rowSums((grad_g %*% joint_covariance) * grad_g)
    half_g <- t_critical * sqrt(pmax(0, variance_g))
    band_json_g <- json_band(grid, curve_y - half_g, curve_y + half_g)
    prediction_json_g <- ""
    if (weight_by == "none") {
      prediction_half_g <- t_critical * sqrt(residual_se^2 + pmax(0, variance_g))
      prediction_json_g <- json_band(
        grid, curve_y - prediction_half_g, curve_y + prediction_half_g
      )
    }
    residual_points_json_g <- json_residual_points(
      x_group, y_group, res_group, residual_se, weighted_res_group
    )
    standardized_group <- if (residual_se > 0) {
      weighted_res_group / residual_se
    } else {
      weighted_res_group * 0
    }
    residual_guides_g <- json_residual_guides(standardized_group)
    global_interpolation_targets <- if (is.null(case$interpolation_y)) NULL else case$interpolation_y
    interpolations_json_g <- json_interpolations(
      global_interpolation_targets,
      function(x_value) global_predict(x_value, g, joint_theta),
      min(x_group),
      max(x_group),
      function(x_value, theta) global_predict(x_value, g, theta),
      joint_theta,
      joint_covariance,
      t_critical
    )
    sh_group <- shapiro.test(weighted_res_group)
    res_signs <- sign(weighted_res_group)
    res_signs <- res_signs[res_signs != 0]
    runs <- NULL
    expected_runs <- NA_real_
    runs_z <- NA_real_
    runs_p <- NA_real_
    if (length(res_signs) >= 2) {
      runs <- 1 + sum(diff(res_signs) != 0)
      n_pos <- sum(res_signs > 0)
      n_neg <- length(res_signs) - n_pos
      if (n_pos > 0 && n_neg > 0) {
        expected_runs <- (2 * n_pos * n_neg) / (n_pos + n_neg) + 1
        var_runs <- (2 * n_pos * n_neg * (2 * n_pos * n_neg - n_pos - n_neg)) /
          ((n_pos + n_neg)^2 * (n_pos + n_neg - 1))
        if (var_runs > 0) {
          runs_z <- (runs - expected_runs) / sqrt(var_runs)
          runs_p <- 2 * pnorm(-abs(runs_z))
        }
      }
    }
    optional_number <- function(value) {
      if (is.na(value)) "null" else sprintf("%.17g", value)
    }
    runs_json <- if (is.null(runs)) "null" else sprintf("%d", as.integer(runs))

    y_param_entries <- character(0)
    y_start_parts <- character(0)
    for (name in parameter_names) {
      if (name %in% fixed_names || name %in% shared) next
      r_name <- r_map[[paste0("Y", g)]][[name]]
      y_param_entries <- c(y_param_entries, free_param_json(name, r_name))
      y_start_parts <- c(y_start_parts, sprintf('"%s": %.17g', name, case$start[[name]]))
    }
    y_param_json <- paste(y_param_entries, collapse = ", ")
    y_start_json <- paste(y_start_parts, collapse = ", ")
    original_column <- global_data[[title]]
    y_entries[g] <- sprintf(
      '{
        "column_index": %d,
        "title": "%s",
        "n_pairs": %d,
        "missing_pairs": %d,
        "non_numeric_pairs": 0,
        "weighted_out_pairs": %d,
        "x_title": "X",
        "initial_values": {%s},
        "parameters": [%s],
        "r_squared": %.17g,
        "curve": [%s],
        "confidence_band": [%s],
        "prediction_band": [%s],
        "residual_points": [%s],
        "residual_order": %s,
        "normal_qq": %s,
        "interpolations": %s,
        "diagnostics": {
          "shapiro_wilk_statistic": %.17g,
          "shapiro_wilk_p_value": %.17g,
          "runs": %s,
          "expected_runs": %s,
          "runs_z": %s,
          "runs_p_value": %s,
          "residuals": [%s]
        }
      }',
      g,
      title,
      original_n_by_group[g],
      sum(is.na(original_column)),
      weighted_out_by_group[g],
      y_start_json,
      y_param_json,
      r2_group,
      curve_json,
      band_json_g,
      prediction_json_g,
      residual_points_json_g,
      residual_guides_g$order,
      residual_guides_g$qq,
      interpolations_json_g,
      as.numeric(sh_group$statistic),
      as.numeric(sh_group$p.value),
      runs_json,
      optional_number(expected_runs),
      optional_number(runs_z),
      optional_number(runs_p),
      paste(sprintf("%.17g", weighted_res_group), collapse = ", ")
    )
  }

  params_start_parts <- vapply(
    free_names,
    function(name) sprintf('"%s": %.17g', name, case$start[[name]]),
    character(1)
  )
  global_entries[i] <- sprintf(
    '{
    "input": "input_global.csv",
    "params": {
      "equation": "%s",
      "confidence_level": %g,
      "alpha": %g,
      "shared_parameters": [%s],
      "fixed_values": %s,
      "bounds": %s,
      "interpolation_y": %s,
      "weight_by": "%s",
      "ci_method": "%s",
      "robust_method": "none",
      "rout_q": 0.01,
      "initial_values": {%s}
    },
    "x_column_index": 0,
    "x_column_title": "X",
    "global_fit": {
      "available": true,
      "equation": "%s",
      "equation_label": "%s",
      "formula": "%s",
      "n": %d,
      "y_count": 2,
      "parameter_count": %d,
      "fitted_parameter_count": %d,
      "residual_degrees_of_freedom": %d,
      "initial_values": {%s},
      "parameters": [%s],
      "r_squared": %.17g,
      "adjusted_r_squared": %.17g,
      "residual_standard_error": %.17g
    },
    "global_y_results": [%s]
  }',
    case$equation,
    confidence_level,
    alpha,
    paste(sprintf('"%s"', shared), collapse = ", "),
    json_number_map(fixed),
    json_bounds(bounds),
    json_targets(global_interpolation_targets),
    weight_by,
    ci_method,
    paste(params_start_parts, collapse = ", "),
    case$equation,
    case$label,
    equation_formulas[[case$equation]],
    n,
    length(parameter_names),
    fitted_count,
    as.integer(df),
    global_start_json,
    global_param_json,
    r_squared,
    adjusted_r_squared,
    residual_se,
    paste(y_entries, collapse = ", ")
  )
}

expected <- sprintf(
  '{\n  "cases": [\n    %s\n  ],\n  "global_cases": [\n    %s\n  ]\n}\n',
  paste(case_entries, collapse = ",\n    "),
  paste(global_entries, collapse = ",\n    ")
)

writeLines(expected, out_path)
cat("wrote", out_path, "\n")
