#!/usr/bin/env Rscript

base_dir <- "backend/tests/golden/nonlinear_model_comparison"
out_path <- file.path(base_dir, "expected.json")

confidence_level <- 0.95
alpha <- 0.05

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
  )
)

cases <- list(
  list(
    input = "input_one_phase_decay.csv",
    model_a = list(
      equation = "one_phase_decay",
      start = c(Plateau = 2, Span = 8.5, k = 0.4),
      fixed_values = list(Plateau = 2)
    ),
    model_b = list(
      equation = "one_phase_decay",
      start = c(Plateau = 2, Span = 8.5, k = 0.4)
    ),
    nested = "a_in_b"
  ),
  list(
    input = "input_one_phase_decay.csv",
    model_a = list(
      equation = "one_phase_decay",
      start = c(Plateau = 2, Span = 8.5, k = 0.4)
    ),
    model_b = list(
      equation = "one_phase_decay",
      start = c(Plateau = 2, Span = 8.5, k = 0.4),
      fixed_values = list(Plateau = 2)
    ),
    nested = "b_in_a"
  ),
  list(
    input = "input_one_phase_decay.csv",
    model_a = list(
      equation = "linear",
      start = c(Intercept = 0, Slope = 1.6)
    ),
    model_b = list(
      equation = "one_phase_decay",
      start = c(Plateau = 2, Span = 8.5, k = 0.4)
    ),
    nested = "none"
  ),
  list(
    input = "input_linear.csv",
    model_a = list(
      equation = "linear",
      start = c(Intercept = 0, Slope = 3.0),
      bounds = list(Slope = list(lower = 2.5, upper = 3.5))
    ),
    model_b = list(
      equation = "linear",
      start = c(Intercept = 0, Slope = 3.0),
      fixed_values = list(Intercept = 2),
      initial_values = list(Slope = 3.0)
    ),
    nested = "b_in_a"
  ),
  list(
    input = "input_one_phase_decay.csv",
    model_a = list(
      equation = "one_phase_decay",
      start = c(Plateau = 2, Span = 8, k = 0.4),
      fixed_values = list(Plateau = 2)
    ),
    model_b = list(
      equation = "one_phase_decay",
      start = c(Plateau = 2, Span = 8, k = 0.4)
    ),
    nested = "a_in_b",
    weight_by = "inverse_y_squared"
  ),
  list(
    input = "input_tiny.csv",
    model_a = list(
      equation = "linear",
      start = c(Intercept = 0, Slope = 2.5),
      fixed_values = list(Intercept = 0)
    ),
    model_b = list(
      equation = "linear",
      start = c(Intercept = 0, Slope = 2.5)
    ),
    nested = "a_in_b"
  ),
  list(
    input = "input_multi.csv",
    model_a = list(
      equation = "linear",
      start = c(Intercept = 0, Slope = 3.3),
      fixed_values = list(Intercept = 0)
    ),
    model_b = list(
      equation = "linear",
      start = c(Intercept = 0, Slope = 3.3)
    ),
    nested = "a_in_b"
  ),
  list(
    input = "input_one_phase_decay.csv",
    model_a = list(
      equation = "custom",
      custom = list(
        expression = "Plateau + Span * exp(-k * X)",
        parameters = c("Plateau", "Span", "k")
      ),
      start = c(Span = 8.5, k = 0.4),
      fixed_values = list(Plateau = 2)
    ),
    model_b = list(
      equation = "one_phase_decay",
      start = c(Plateau = 2, Span = 8.5, k = 0.4)
    ),
    nested = "a_in_b"
  ),
  list(
    input = "input_one_phase_decay.csv",
    model_a = list(
      equation = "custom",
      custom = list(
        expression = "Plateau + Span * exp(-k * X)",
        parameters = c("Plateau", "Span", "k")
      ),
      start = c(Plateau = 2, Span = 8, k = 0.4)
    ),
    model_b = list(
      equation = "custom",
      custom = list(
        expression = "Plateau + Span * exp(-k * X)",
        parameters = c("Plateau", "Span", "k")
      ),
      start = c(Span = 8, k = 0.4),
      fixed_values = list(Plateau = 2)
    ),
    nested = "b_in_a",
    weight_by = "inverse_y_squared"
  ),
  list(
    input = "input_linear.csv",
    model_a = list(
      equation = "custom",
      custom = list(
        expression = "a + b * X",
        parameters = c("a", "b")
      ),
      start = c(a = 0, b = 3),
      bounds = list(b = list(lower = 2.5, upper = 3.5))
    ),
    model_b = list(
      equation = "linear",
      start = c(Intercept = 0, Slope = 3)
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
  if (is.null(values) || length(values) == 0) return(empty)
  inner <- paste(
    sprintf('"%s": %.17g', names(values), as.numeric(values)),
    collapse = ", "
  )
  paste0("{", inner, "}")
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

substitute_fixed <- function(rhs, fixed) {
  if (length(fixed) == 0) return(rhs)
  for (name in names(fixed)) {
    replacement <- sprintf("(%.17g)", fixed[[name]])
    rhs <- gsub(paste0("\\b", name, "\\b"), replacement, rhs, perl = TRUE)
  }
  rhs
}

fit_model <- function(spec, x, y, weights) {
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
  fixed_names <- names(fixed)
  free_names <- parameter_names[!(parameter_names %in% fixed_names)]
  fitted_count <- length(free_names)
  n <- length(x)
  df <- n - fitted_count
  start <- spec$start
  full_start <- stats::setNames(numeric(length(parameter_names)), parameter_names)
  for (name in parameter_names) {
    if (name %in% fixed_names) {
      full_start[[name]] <- fixed[[name]]
    } else {
      full_start[[name]] <- start[[name]]
    }
  }
  rhs <- substitute_fixed(gsub("X", "x", meta$rhs, fixed = TRUE), fixed)
  fit <- NULL
  residuals_values <- NULL
  if (fitted_count > 0) {
    arguments <- list(
      formula = as.formula(paste("y ~", rhs)),
      data = data.frame(x = x, y = y),
      start = full_start[free_names],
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

  estimates <- full_start
  standard_errors <- stats::setNames(rep(NA_real_, length(parameter_names)), parameter_names)
  t_values <- stats::setNames(rep(NA_real_, length(parameter_names)), parameter_names)
  p_values <- stats::setNames(rep(NA_real_, length(parameter_names)), parameter_names)
  ci_lower <- stats::setNames(rep(NA_real_, length(parameter_names)), parameter_names)
  ci_upper <- stats::setNames(rep(NA_real_, length(parameter_names)), parameter_names)
  if (fitted_count > 0) {
    coef_matrix <- coef(summary(fit))
    t_critical <- qt((1 + confidence_level) / 2, df)
    for (name in free_names) {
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

  grid <- seq(min(x), max(x), length.out = 100)
  if (!is.null(fit)) {
    curve_values <- as.numeric(predict(fit, newdata = data.frame(x = grid)))
  } else {
    curve_values <- as.numeric(eval(str2lang(rhs), envir = list(x = grid)))
  }
  curve_json <- points_json(grid, curve_values)

  rss <- sum(weights * residuals_values^2)
  weighted_mean <- sum(weights * y) / sum(weights)
  tss <- sum(weights * (y - weighted_mean)^2)
  r_squared <- 1 - rss / tss
  adjusted_r_squared <- 1 - (1 - r_squared) * (n - 1) / df
  residual_se <- sqrt(rss / df)
  residual_points_json <- json_residual_points(
    x, y, residuals_values, weights, residual_se
  )
  diagnostic <- sqrt(weights) * residuals_values
  standardized <- if (residual_se > 0) diagnostic / residual_se else diagnostic * 0
  residual_guides <- json_residual_guides(standardized)
  k <- fitted_count + 1
  if (!is.null(fit)) {
    aic <- as.numeric(AIC(fit))
  } else {
    aic <- n * (
      log(2 * pi) + 1 - log(n) - sum(log(weights)) / n + log(rss)
    ) + 2 * k
  }
  aicc <- if (n > k + 1 && is.finite(aic) && rss > 0) {
    aic + 2 * k * (k + 1) / (n - k - 1)
  } else {
    NA_real_
  }

  list(
    available = TRUE,
    equation = spec$equation,
    equation_label = meta$label,
    formula = meta$formula,
    n = n,
    parameter_count = length(parameter_names),
    fitted_parameter_count = fitted_count,
    residual_degrees_of_freedom = df,
    initial_values_json = json_number_map(full_start, "{}"),
    parameter_json = parameter_json,
    curve_json = curve_json,
    residual_points_json = residual_points_json,
    residual_order_json = residual_guides$order,
    normal_qq_json = residual_guides$qq,
    rss = rss,
    r_squared = r_squared,
    adjusted_r_squared = adjusted_r_squared,
    residual_standard_error = residual_se,
    aic = aic,
    aicc = aicc
  )
}

model_json <- function(model, indent) {
  paste0(
    "{\n",
    indent, '  "available": true,\n',
    indent, sprintf('  "equation": "%s",\n', model$equation),
    indent, sprintf('  "equation_label": "%s",\n', model$equation_label),
    indent, sprintf('  "formula": "%s",\n', model$formula),
    indent, sprintf('  "n": %d,\n', model$n),
    indent, sprintf('  "parameter_count": %d,\n', model$parameter_count),
    indent, sprintf('  "fitted_parameter_count": %d,\n', model$fitted_parameter_count),
    indent, sprintf('  "residual_degrees_of_freedom": %d,\n', model$residual_degrees_of_freedom),
    indent, sprintf('  "initial_values": %s,\n', model$initial_values_json),
    indent, sprintf('  "parameters": [%s],\n', model$parameter_json),
    indent, sprintf('  "curve": %s,\n', model$curve_json),
    indent, sprintf('  "residual_points": [%s],\n', model$residual_points_json),
    indent, sprintf('  "residual_order": %s,\n', model$residual_order_json),
    indent, sprintf('  "normal_qq": %s,\n', model$normal_qq_json),
    indent, sprintf('  "rss": %.17g,\n', model$rss),
    indent, sprintf('  "r_squared": %.17g,\n', model$r_squared),
    indent, sprintf('  "adjusted_r_squared": %.17g,\n', model$adjusted_r_squared),
    indent, sprintf('  "residual_standard_error": %.17g,\n', model$residual_standard_error),
    indent, sprintf('  "aic": %s,\n', json_optional(model$aic)),
    indent, sprintf('  "aicc": %s\n', json_optional(model$aicc)),
    indent, "}"
  )
}

spec_params_json <- function(spec) {
  fixed_names <- names(spec$fixed_values)
  free_start <- spec$start[!(names(spec$start) %in% fixed_names)]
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
    sprintf('        "initial_values": %s,\n', json_number_map(free_start)),
    sprintf('        "fixed_values": %s,\n', json_number_map(spec$fixed_values)),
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
  y_columns <- names(data)[names(data) != "X"]
  y_entries <- character(length(y_columns))
  for (j in seq_along(y_columns)) {
    title <- y_columns[[j]]
    x_raw <- as.numeric(data[["X"]])
    y_raw <- suppressWarnings(as.numeric(data[[title]]))
    missing_pairs <- sum(is.na(x_raw) | is.na(y_raw))
    valid <- !is.na(x_raw) & !is.na(y_raw)
    x_pair <- x_raw[valid]
    y_pair <- y_raw[valid]
    n_pairs <- length(x_pair)
    weighted <- weight_vector(weight_by, x_pair, y_pair)
    weighted_out_pairs <- sum(!weighted$valid)
    x <- x_pair[weighted$valid]
    y <- y_pair[weighted$valid]
    weights <- weighted$weights[weighted$valid]
    observations_json <- points_json(x, y)
    model_a <- fit_model(case$model_a, x, y, weights)
    model_b <- fit_model(case$model_b, x, y, weights)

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
      df_numerator <- full$fitted_parameter_count - reduced$fitted_parameter_count
      df_denominator <- full$n - full$fitted_parameter_count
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

    y_entries[j] <- paste0(
      "{\n",
      sprintf('        "column_index": %d,\n', j),
      sprintf('        "title": "%s",\n', title),
      sprintf('        "n_pairs": %d,\n', n_pairs),
      sprintf('        "missing_pairs": %d,\n', missing_pairs),
      '        "non_numeric_pairs": 0,\n',
      sprintf('        "weighted_out_pairs": %d,\n', weighted_out_pairs),
      '        "x_title": "X",\n',
      sprintf('        "observations": %s,\n', observations_json),
      '        "model_a": ', model_json(model_a, "        "), ",\n",
      '        "model_b": ', model_json(model_b, "        "), ",\n",
      '        "aicc_comparison": ', aicc_comparison_json, ",\n",
      '        "extra_sum_of_squares_f": ', f_json, "\n",
      "      }"
    )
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
    '    "y_results": [\n      ',
    paste(y_entries, collapse = ",\n      "),
    "\n    ]\n",
    "  }"
  )
}

expected <- sprintf(
  '{\n  "cases": [\n    %s\n  ]\n}\n',
  paste(case_entries, collapse = ",\n    ")
)

writeLines(expected, out_path)
cat("wrote", out_path, "\n")
