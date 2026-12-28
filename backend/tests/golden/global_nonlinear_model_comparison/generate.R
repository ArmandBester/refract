#!/usr/bin/env Rscript

base_dir <- "backend/tests/golden/global_nonlinear_model_comparison"
out_path <- file.path(base_dir, "expected.json")

confidence_level <- 0.95
alpha <- 0.05
group_titles <- c("Y1", "Y2")

equation_meta <- list(
  linear = list(
    label = "straight line",
    formula = "Y = Intercept + Slope * X",
    rhs = "Intercept + Slope * x",
    parameters = c("Intercept", "Slope")
  ),
  one_phase_decay = list(
    label = "one-phase decay",
    formula = "Y = Plateau + Span * exp(-k * X)",
    rhs = "Plateau + Span * exp(-k * x)",
    parameters = c("Plateau", "Span", "k")
  ),
  exponential_growth = list(
    label = "exponential growth",
    formula = "Y = Y0 * exp(k * X)",
    rhs = "Y0 * exp(k * x)",
    parameters = c("Y0", "k")
  )
)

custom_line <- list(
  expression = "a + b * X",
  parameters = c("a", "b")
)

cases <- list(
  list(
    input = "input_main.csv",
    model_a = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Intercept = 4, Slope = -0.5)
    ),
    model_b = list(
      equation = "linear",
      shared_parameters = character(0),
      start = c(Intercept = 4, Slope = -0.5)
    ),
    nested = "a_in_b"
  ),
  list(
    input = "input_main.csv",
    model_a = list(
      equation = "linear",
      shared_parameters = character(0),
      start = c(Intercept = 4, Slope = -0.5)
    ),
    model_b = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Intercept = 4, Slope = -0.5)
    ),
    nested = "b_in_a"
  ),
  list(
    input = "input_main.csv",
    model_a = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Intercept = 8, Slope = -0.5)
    ),
    model_b = list(
      equation = "one_phase_decay",
      shared_parameters = c("Plateau"),
      start = c(Plateau = 3, Span = 5, k = 0.5)
    ),
    nested = "none"
  ),
  list(
    input = "input_bounded.csv",
    model_a = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Slope = 3),
      fixed_values = list(Intercept = 2),
      bounds = list(Slope = list(lower = 2.5, upper = 3.5))
    ),
    model_b = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Intercept = 2, Slope = 3),
      bounds = list(Slope = list(lower = 2.5, upper = 3.5))
    ),
    nested = "a_in_b"
  ),
  list(
    input = "input_weighted.csv",
    model_a = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Slope = 3.3),
      fixed_values = list(Intercept = 0)
    ),
    model_b = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Intercept = 3, Slope = 3.3)
    ),
    nested = "a_in_b",
    weight_by = "inverse_y_squared"
  ),
  list(
    input = "input_missing.csv",
    model_a = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Slope = 3.0),
      fixed_values = list(Intercept = 0)
    ),
    model_b = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Intercept = 3, Slope = 3.0)
    ),
    nested = "a_in_b"
  ),
  list(
    input = "input_tiny.csv",
    model_a = list(
      equation = "linear",
      shared_parameters = c("Intercept", "Slope"),
      start = c(Intercept = 2, Slope = 3.2)
    ),
    model_b = list(
      equation = "exponential_growth",
      shared_parameters = c("Y0", "k"),
      start = c(Y0 = 3, k = 0.5)
    ),
    nested = "none"
  ),
  list(
    input = "input_bounded.csv",
    model_a = list(
      equation = "custom",
      custom = custom_line,
      shared_parameters = c("b"),
      start = c(b = 3),
      fixed_values = list(a = 2)
    ),
    model_b = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Intercept = 2, Slope = 3)
    ),
    nested = "a_in_b"
  ),
  list(
    input = "input_weighted.csv",
    model_a = list(
      equation = "custom",
      custom = custom_line,
      shared_parameters = c("b"),
      start = c(a = 3, b = 3.3)
    ),
    model_b = list(
      equation = "custom",
      custom = custom_line,
      shared_parameters = c("b"),
      start = c(b = 3.3),
      fixed_values = list(a = 0)
    ),
    nested = "b_in_a",
    weight_by = "inverse_y_squared"
  ),
  list(
    input = "input_bounded.csv",
    model_a = list(
      equation = "custom",
      custom = custom_line,
      shared_parameters = c("b"),
      start = c(a = 2, b = 3),
      bounds = list(b = list(lower = 2.5, upper = 3.5))
    ),
    model_b = list(
      equation = "linear",
      shared_parameters = c("Slope"),
      start = c(Intercept = 2, Slope = 3),
      bounds = list(Slope = list(lower = 2.5, upper = 3.5))
    ),
    nested = "none"
  )
)

json_optional <- function(value) {
  if (is.null(value) || length(value) == 0 || is.na(value) || !is.finite(value)) {
    return("null")
  }
  sprintf("%.17g", as.numeric(value))
}

points_json <- function(xs, ys) {
  if (length(xs) == 0) return("[]")
  paste0(
    "[",
    paste(
      sprintf('{"x": %.17g, "y": %.17g}', as.numeric(xs), as.numeric(ys)),
      collapse = ", "
    ),
    "]"
  )
}

json_residual_points <- function(x, y, residuals_values, weights, residual_se) {
  if (length(x) == 0) return("[]")
  fitted <- y - residuals_values
  diagnostic <- sqrt(weights) * residuals_values
  standardized <- if (residual_se > 0) diagnostic / residual_se else diagnostic * 0
  paste(
    sprintf(
      '{"x": %.17g, "fitted": %.17g, "residual": %.17g, "standardized_residual": %.17g}',
      x, fitted, residuals_values, standardized
    ),
    collapse = ", "
  )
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

json_number_map <- function(values, empty = "null") {
  if (
    is.null(values) ||
      length(values) == 0 ||
      (length(names(values)) == 0)
  ) {
    return(empty)
  }
  inner <- paste(
    sprintf('"%s": %.17g', names(values), as.numeric(values)),
    collapse = ", "
  )
  paste0("{", inner, "}")
}

json_fixed_map <- function(values) {
  if (is.null(values) || length(values) == 0) return("null")
  json_number_map(values, "null")
}

json_bounds <- function(bounds) {
  if (is.null(bounds) || length(bounds) == 0) return("null")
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

fit_global_model <- function(spec, long, case, group_titles) {
  meta <- if (spec$equation == "custom") {
    list(
      label = "user-defined equation",
      formula = paste("Y =", spec$custom$expression),
      rhs = spec$custom$expression,
      parameters = spec$custom$parameters
    )
  } else {
    equation_meta[[spec$equation]]
  }
  parameter_names <- meta$parameters
  fixed <- if (is.null(spec$fixed_values)) list() else spec$fixed_values
  bounds <- if (is.null(spec$bounds)) list() else spec$bounds
  shared <- spec$shared_parameters
  fixed_names <- names(fixed)
  free_names <- parameter_names[!(parameter_names %in% fixed_names)]
  shared_names <- free_names[free_names %in% shared]
  per_y_names <- free_names[!(free_names %in% shared)]
  r_name <- function(g, name) paste0(name, g)

  start <- numeric(0)
  for (name in shared_names) {
    start[[name]] <- spec$start[[name]]
  }
  for (g in seq_along(group_titles)) {
    for (name in per_y_names) {
      start[[r_name(g, name)]] <- spec$start[[name]]
    }
  }

  rhs <- gsub("X", "x", meta$rhs, fixed = TRUE)
  for (name in parameter_names) {
    if (name %in% fixed_names) {
      replacement <- sprintf("(%.17g)", fixed[[name]])
    } else if (name %in% shared) {
      replacement <- name
    } else {
      terms <- vapply(
        seq_along(group_titles),
        function(g) sprintf("%s * I(g == %d)", r_name(g, name), g),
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
      r_names <- if (name %in% shared) {
        name
      } else {
        vapply(seq_along(group_titles), function(g) r_name(g, name), character(1))
      }
      for (r in r_names) {
        if (!is.null(bounds[[name]]$lower)) lower[[r]] <- bounds[[name]]$lower
        if (!is.null(bounds[[name]]$upper)) upper[[r]] <- bounds[[name]]$upper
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
  n <- nrow(long)
  df <- n - fitted_count
  t_critical <- qt((1 + confidence_level) / 2, df)

  free_param_json <- function(name, r) {
    estimate <- fit_coef[[r]]
    se <- coef_matrix[r, "Std. Error"]
    sprintf(
      '{"name": "%s", "estimate": %.17g, "standard_error": %.17g, "t": %.17g, "p_value": %.17g, "ci_lower": %.17g, "ci_upper": %.17g, "fixed": false}',
      name,
      estimate,
      se,
      coef_matrix[r, "t value"],
      coef_matrix[r, "Pr(>|t|)"],
      estimate - t_critical * se,
      estimate + t_critical * se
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
  global_init_parts <- character(0)
  for (name in parameter_names) {
    if (name %in% fixed_names) {
      global_param_entries <- c(
        global_param_entries, fixed_param_json(name, fixed[[name]])
      )
      global_init_parts <- c(
        global_init_parts, sprintf('"%s": %.17g', name, fixed[[name]])
      )
    } else if (name %in% shared) {
      global_param_entries <- c(
        global_param_entries, free_param_json(name, name)
      )
      global_init_parts <- c(
        global_init_parts, sprintf('"%s": %.17g', name, spec$start[[name]])
      )
    }
  }
  global_param_json <- paste(global_param_entries, collapse = ", ")
  global_start_json <- paste(global_init_parts, collapse = ", ")

  residuals_all <- residuals(fit)
  rss <- sum(long$weight * residuals_all^2)
  weighted_mean <- sum(long$weight * long$y) / sum(long$weight)
  tss <- sum(long$weight * (long$y - weighted_mean)^2)
  r_squared <- 1 - rss / tss
  adjusted_r_squared <- 1 - (1 - r_squared) * (n - 1) / df
  residual_se <- sqrt(rss / df)
  k <- fitted_count + 1
  aic <- as.numeric(AIC(fit))
  aicc <- if (n > k + 1 && is.finite(aic) && rss > 0) {
    aic + 2 * k * (k + 1) / (n - k - 1)
  } else {
    NA_real_
  }

  y_entries <- character(length(group_titles))
  for (g in seq_along(group_titles)) {
    title <- group_titles[[g]]
    group_mask <- long$g == g
    y_group <- long$y[group_mask]
    weight_group <- long$weight[group_mask]
    res_group <- residuals_all[group_mask]
    rss_group <- sum(weight_group * res_group^2)
    group_mean <- sum(weight_group * y_group) / sum(weight_group)
    tss_group <- sum(weight_group * (y_group - group_mean)^2)
    r2_group <- 1 - rss_group / tss_group

    y_param_entries <- character(0)
    y_start_parts <- character(0)
    for (name in per_y_names) {
      r <- r_name(g, name)
      y_param_entries <- c(y_param_entries, free_param_json(name, r))
      y_start_parts <- c(
        y_start_parts, sprintf('"%s": %.17g', name, spec$start[[name]])
      )
    }
    y_param_json <- paste(y_param_entries, collapse = ", ")
    y_start_json <- paste(y_start_parts, collapse = ", ")
    column_index <- g
    grid_x <- seq(min(long$x[group_mask]), max(long$x[group_mask]), length.out = 100)
    curve_values <- as.numeric(
      predict(fit, newdata = data.frame(x = grid_x, g = g))
    )
    curve_json <- points_json(grid_x, curve_values)
    residual_points_json <- json_residual_points(
      long$x[group_mask], y_group, res_group, weight_group, residual_se
    )
    diagnostic_group <- sqrt(weight_group) * res_group
    standardized_group <- if (residual_se > 0) {
      diagnostic_group / residual_se
    } else {
      diagnostic_group * 0
    }
    residual_guides <- json_residual_guides(standardized_group)
    sw_stat <- NA_real_
    sw_p <- NA_real_
    if (length(diagnostic_group) >= 3 && is.finite(sd(diagnostic_group)) && sd(diagnostic_group) > 0) {
      sw_group <- shapiro.test(diagnostic_group)
      sw_stat <- min(1, max(0, as.numeric(sw_group$statistic)))
      sw_p <- min(1, max(0, as.numeric(sw_group$p.value)))
    }
    signs <- sign(diagnostic_group)
    signs <- signs[signs != 0]
    runs <- NA_integer_
    expected_runs <- NA_real_
    runs_z <- NA_real_
    runs_p <- NA_real_
    if (length(signs) >= 2) {
      runs <- as.integer(1 + sum(diff(signs) != 0))
      n_pos <- sum(signs > 0)
      n_neg <- length(signs) - n_pos
      if (n_pos > 0 && n_neg > 0) {
        total <- n_pos + n_neg
        two_pn <- 2 * n_pos * n_neg
        expected_runs <- two_pn / total + 1
        variance <- two_pn * (two_pn - total) / (total^2 * (total - 1))
        if (variance > 0) {
          runs_z <- (runs - expected_runs) / sqrt(variance)
          runs_p <- 2 * pnorm(-abs(runs_z))
        }
      }
    }
    diagnostics_json <- sprintf(
      paste0(
        '{"shapiro_wilk_statistic": %s, "shapiro_wilk_p_value": %s, ',
        '"runs": %s, "expected_runs": %s, "runs_z": %s, "runs_p_value": %s, ',
        '"residuals": [%s]}'
      ),
      json_optional(sw_stat), json_optional(sw_p),
      if (is.na(runs)) "null" else sprintf("%d", runs),
      json_optional(expected_runs), json_optional(runs_z), json_optional(runs_p),
      paste(sprintf("%.17g", diagnostic_group), collapse = ", ")
    )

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
          "curve": %s,
          "residual_points": [%s],
          "residual_order": %s,
          "normal_qq": %s,
          "r_squared": %.17g,
          "diagnostics": %s
        }',
      column_index,
      title,
      case$y_n_pairs[[g]],
      case$y_missing[[g]],
      case$y_weighted_out[[g]],
      y_start_json,
      y_param_json,
      curve_json,
      residual_points_json,
      residual_guides$order,
      residual_guides$qq,
      r2_group,
      diagnostics_json
    )
  }

  list(
    json = sprintf(
      '{
      "available": true,
      "equation": "%s",
      "equation_label": "%s",
      "formula": "%s",
      "n": %d,
      "y_count": %d,
      "parameter_count": %d,
      "fitted_parameter_count": %d,
      "residual_degrees_of_freedom": %d,
      "initial_values": {%s},
      "parameters": [%s],
      "rss": %.17g,
      "r_squared": %.17g,
      "adjusted_r_squared": %.17g,
      "residual_standard_error": %.17g,
      "aic": %s,
      "aicc": %s,
      "y_results": [%s]
    }',
      spec$equation,
      meta$label,
      meta$formula,
      n,
      2,
      length(parameter_names),
      fitted_count,
      as.integer(df),
      global_start_json,
      global_param_json,
      rss,
      r_squared,
      adjusted_r_squared,
      residual_se,
      json_optional(aic),
      json_optional(aicc),
      paste(y_entries, collapse = ", ")
    ),
    fitted_count = fitted_count,
    n = n,
    rss = rss,
    aicc = aicc
  )
}

spec_params_json <- function(spec) {
  custom_json <- if (spec$equation == "custom") {
    sprintf(
      '{"expression": "%s", "parameters": [%s]}',
      spec$custom$expression,
      paste(sprintf('"%s"', spec$custom$parameters), collapse = ", ")
    )
  } else {
    "null"
  }
  paste0(
    "{\n",
    sprintf('        "equation": "%s",\n', spec$equation),
    sprintf(
      '        "shared_parameters": [%s],\n',
      paste(sprintf('"%s"', spec$shared_parameters), collapse = ", ")
    ),
    sprintf(
      '        "initial_values": %s,\n',
      json_number_map(spec$start)
    ),
    sprintf(
      '        "fixed_values": %s,\n',
      json_fixed_map(spec$fixed_values)
    ),
    sprintf('        "bounds": %s,\n', json_bounds(spec$bounds)),
    sprintf('        "custom_equation": %s\n', custom_json),
    "      }"
  )
}

case_entries <- character(length(cases))
for (i in seq_along(cases)) {
  case <- cases[[i]]
  data <- read.csv(file.path(base_dir, case$input), check.names = FALSE)
  weight_by <- if (is.null(case$weight_by)) "none" else case$weight_by
  y_n_pairs <- integer(length(group_titles))
  y_missing <- integer(length(group_titles))
  y_weighted_out <- integer(length(group_titles))
  long_parts <- list()
  for (g in seq_along(group_titles)) {
    title <- group_titles[[g]]
    y_raw <- suppressWarnings(as.numeric(data[[title]]))
    valid <- !is.na(y_raw)
    y_n_pairs[[g]] <- sum(valid)
    y_missing[[g]] <- sum(!valid)
    long_parts[[g]] <- data.frame(
      x = as.numeric(data[["X"]])[valid],
      y = y_raw[valid],
      g = g
    )
  }
  long <- do.call(rbind, long_parts)
  weighted <- weight_vector(weight_by, long$x, long$y)
  long$weight <- weighted$weights
  for (g in seq_along(group_titles)) {
    y_weighted_out[[g]] <- sum(!weighted$valid & long$g == g)
  }
  long <- long[weighted$valid, ]
  observation_entries <- vapply(
    seq_along(group_titles),
    function(g) {
      group_mask <- long$g == g
      sprintf(
        '{"column_index": %d, "title": "%s", "points": %s}',
        g,
        group_titles[[g]],
        points_json(long$x[group_mask], long$y[group_mask])
      )
    },
    character(1)
  )

  case$y_n_pairs <- y_n_pairs
  case$y_missing <- y_missing
  case$y_weighted_out <- y_weighted_out
  model_a <- fit_global_model(case$model_a, long, case, group_titles)
  model_b <- fit_global_model(case$model_b, long, case, group_titles)

  aicc_a <- model_a$aicc
  aicc_b <- model_b$aicc
  if (is.finite(aicc_a) && is.finite(aicc_b)) {
    minimum <- min(aicc_a, aicc_b)
    delta_a <- aicc_a - minimum
    delta_b <- aicc_b - minimum
    raw_a <- exp(-0.5 * delta_a)
    raw_b <- exp(-0.5 * delta_b)
    total <- raw_a + raw_b
    preferred <- if (aicc_a < aicc_b) "a" else if (aicc_b < aicc_a) "b" else "tie"
    aicc_comparison_json <- paste0(
      "{\n",
      '        "available": true,\n',
      sprintf('        "delta_aicc_a": %.17g,\n', delta_a),
      sprintf('        "delta_aicc_b": %.17g,\n', delta_b),
      sprintf('        "akaike_weight_a": %.17g,\n', raw_a / total),
      sprintf('        "akaike_weight_b": %.17g,\n', raw_b / total),
      sprintf('        "preferred": "%s"\n', preferred),
      "      }"
    )
  } else {
    aicc_comparison_json <- paste0(
      "{\n",
      '        "available": false,\n',
      '        "delta_aicc_a": null,\n',
      '        "delta_aicc_b": null,\n',
      '        "akaike_weight_a": null,\n',
      '        "akaike_weight_b": null,\n',
      '        "preferred": null\n',
      "      }"
    )
  }

  if (case$nested == "none") {
    f_json <- paste0(
      "{\n",
      '        "available": false,\n',
      '        "f": null,\n',
      '        "df_numerator": null,\n',
      '        "df_denominator": null,\n',
      '        "p_value": null\n',
      "      }"
    )
  } else {
    if (case$nested == "a_in_b") {
      reduced <- model_a
      full <- model_b
    } else {
      reduced <- model_b
      full <- model_a
    }
    df_numerator <- full$fitted_count - reduced$fitted_count
    df_denominator <- full$n - full$fitted_count
    if (
      df_numerator > 0 &&
        df_denominator > 0 &&
        full$rss > 0 &&
        reduced$rss >= full$rss
    ) {
      f_value <- ((reduced$rss - full$rss) / df_numerator) /
        (full$rss / df_denominator)
      p_value <- pf(f_value, df_numerator, df_denominator, lower.tail = FALSE)
      f_json <- paste0(
        "{\n",
        '        "available": true,\n',
        sprintf('        "f": %.17g,\n', f_value),
        sprintf('        "df_numerator": %d,\n', df_numerator),
        sprintf('        "df_denominator": %d,\n', df_denominator),
        sprintf('        "p_value": %.17g\n', p_value),
        "      }"
      )
    } else {
      f_json <- paste0(
        "{\n",
        '        "available": false,\n',
        '        "f": null,\n',
        '        "df_numerator": null,\n',
        '        "df_denominator": null,\n',
        '        "p_value": null\n',
        "      }"
      )
    }
  }

  case_entries[i] <- paste0(
    "{\n",
    sprintf('    "input": "%s",\n', case$input),
    '    "params": {\n',
    '      "model_a": ', spec_params_json(case$model_a), ",\n",
    '      "model_b": ', spec_params_json(case$model_b), ",\n",
    sprintf('      "nested": "%s",\n', case$nested),
    sprintf('      "weight_by": "%s",\n', weight_by),
    sprintf('      "confidence_level": %g,\n', confidence_level),
    sprintf('      "alpha": %g\n', alpha),
    "    },\n",
    '    "x_column_index": 0,\n',
    '    "x_column_title": "X",\n',
    '    "observations": [', paste(observation_entries, collapse = ", "), "],\n",
    '    "model_a": ', model_a$json, ",\n",
    '    "model_b": ', model_b$json, ",\n",
    '    "aicc_comparison": ', aicc_comparison_json, ",\n",
    '    "extra_sum_of_squares_f": ', f_json, "\n",
    "  }"
  )
}

expected <- sprintf(
  '{\n  "cases": [\n    %s\n  ]\n}\n',
  paste(case_entries, collapse = ",\n    ")
)

writeLines(expected, out_path)
cat("wrote", out_path, "\n")
