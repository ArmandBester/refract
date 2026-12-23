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
    start = c(Intercept = 0, Slope = 1)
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
    start = c(Bottom = 10, Top = 100, LogEC50 = 0, HillSlope = 1.2)
  ),
  list(
    input = "input_gaussian.csv",
    equation = "gaussian",
    label = "Gaussian",
    formula = "Y = Baseline + Amplitude * exp(-0.5 * ((X - Mean) / SD)^2)",
    formula_rhs = "Baseline + Amplitude * exp(-0.5 * ((x - Mean) / SD)^2)",
    start = c(Baseline = 2, Amplitude = 8, Mean = 1, SD = 2)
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
    )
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

for (i in seq_along(cases)) {
  case <- cases[[i]]
  data <- read.csv(file.path(base_dir, case$input), check.names = FALSE)
  x <- as.numeric(data[["X"]])
  y <- as.numeric(data[["Y"]])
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

  estimates <- stats::setNames(numeric(p), parameter_names)
  standard_errors <- stats::setNames(rep(NA_real_, p), parameter_names)
  t_values <- stats::setNames(rep(NA_real_, p), parameter_names)
  p_values <- stats::setNames(rep(NA_real_, p), parameter_names)
  ci_lower <- stats::setNames(rep(NA_real_, p), parameter_names)
  ci_upper <- stats::setNames(rep(NA_real_, p), parameter_names)
  t_critical <- qt((1 + confidence_level) / 2, df)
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
            '{"name": "%s", "estimate": %.17g, "standard_error": %.17g, "t": %.17g, "p_value": %.17g, "ci_lower": %.17g, "ci_upper": %.17g, "fixed": false}',
            name,
            estimates[[name]],
            standard_errors[[name]],
            t_values[[name]],
            p_values[[name]],
            ci_lower[[name]],
            ci_upper[[name]]
          )
        }
      },
      character(1)
    ),
    collapse = ", "
  )

  rss <- sum(residuals_values^2)
  tss <- sum((y - mean(y))^2)
  r_squared <- 1 - rss / tss
  adjusted_r_squared <- 1 - (1 - r_squared) * (n - 1) / df
  residual_se <- sqrt(rss / df)

  sh <- shapiro.test(residuals_values)
  res_signs <- sign(residuals_values)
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
  residuals_json <- paste(sprintf("%.17g", residuals_values), collapse = ", ")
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
          "curve": [%s]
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
    free_start_json,
    n,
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
    as.numeric(sh$statistic),
    as.numeric(sh$p.value),
    as.integer(runs),
    expected_runs,
    runs_z,
    runs_p,
    residuals_json
  )
}

expected <- sprintf(
  '{\n  "cases": [\n    %s\n  ]\n}\n',
  paste(case_entries, collapse = ",\n    ")
)

writeLines(expected, out_path)
cat("wrote", out_path, "\n")
