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
  )
)

confidence_level <- 0.95
alpha <- 0.05
case_entries <- character(length(cases))

for (i in seq_along(cases)) {
  case <- cases[[i]]
  data <- read.csv(file.path(base_dir, case$input), check.names = FALSE)
  x <- as.numeric(data[["X"]])
  y <- as.numeric(data[["Y"]])
  n <- length(x)
  parameter_names <- names(case$start)
  p <- length(parameter_names)

  fit <- nls(
    as.formula(paste("y ~", case$formula_rhs)),
    data = data.frame(x = x, y = y),
    start = case$start,
    control = nls.control(maxiter = 200, minFactor = 1e-12)
  )
  s <- summary(fit)
  coef_matrix <- coef(s)
  df <- n - p
  t_critical <- qt((1 + confidence_level) / 2, df)
  ci_lower <- coef_matrix[parameter_names, "Estimate"] - t_critical * coef_matrix[parameter_names, "Std. Error"]
  ci_upper <- coef_matrix[parameter_names, "Estimate"] + t_critical * coef_matrix[parameter_names, "Std. Error"]

  parameter_json <- paste(
    sprintf(
      '{"name": "%s", "estimate": %.17g, "standard_error": %.17g, "t": %.17g, "p_value": %.17g, "ci_lower": %.17g, "ci_upper": %.17g}',
      parameter_names,
      coef_matrix[parameter_names, "Estimate"],
      coef_matrix[parameter_names, "Std. Error"],
      coef_matrix[parameter_names, "t value"],
      coef_matrix[parameter_names, "Pr(>|t|)"],
      ci_lower,
      ci_upper
    ),
    collapse = ", "
  )

  residuals_values <- residuals(fit)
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
  curve_y <- as.numeric(predict(fit, newdata = data.frame(x = grid)))
  curve_json <- paste(
    sprintf('{"x": %.17g, "y": %.17g}', grid, curve_y),
    collapse = ", "
  )
  residuals_json <- paste(sprintf("%.17g", residuals_values), collapse = ", ")
  start_json <- paste(
    sprintf('"%s": %.17g', parameter_names, as.numeric(case$start)),
    collapse = ", "
  )

  case_entries[i] <- sprintf(
    '{
    "input": "%s",
    "params": {
      "equation": "%s",
      "confidence_level": %g,
      "alpha": %g,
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
          "residual_degrees_of_freedom": %d,
          "initial_values": {%s},
          "parameters": [%s],
          "r_squared": %.17g,
          "adjusted_r_squared": %.17g,
          "residual_standard_error": %.17g,
          "residuals": [%s],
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
    start_json,
    n,
    case$equation,
    case$label,
    case$formula,
    n,
    p,
    as.integer(df),
    start_json,
    parameter_json,
    r_squared,
    adjusted_r_squared,
    residual_se,
    residuals_json,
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
