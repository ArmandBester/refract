#!/usr/bin/env Rscript

# Golden reference for user-defined nonlinear equations, fitted with base R nls().

dir <- "backend/tests/golden/nonlinear_custom"
out_path <- file.path(dir, "expected.json")

num <- function(value) {
  if (is.null(value) || length(value) == 0 || is.na(value) || !is.finite(value)) return("null")
  sprintf("%.17g", value)
}

str_json <- function(value) {
  paste0('"', gsub('"', '\\\\"', value, fixed = TRUE), '"')
}

substitute_fixed <- function(expression, fixed_values) {
  result <- expression
  for (name in names(fixed_values)) {
    result <- gsub(
      paste0("\\b", name, "\\b"),
      num(fixed_values[[name]]),
      result,
      perl = TRUE
    )
  }
  result
}

run_case <- function(id, input_name, expression, parameters, initial_values,
                     fixed_values = list(), bounds = list(), weight_by = "none",
                     confidence_level = 0.95, alpha = 0.05, ci_method = "wald") {
  raw <- read.csv(file.path(dir, input_name), colClasses = "character")
  x <- as.numeric(raw[[1]])
  y <- as.numeric(raw[[2]])
  ok <- is.finite(x) & is.finite(y)
  data <- data.frame(x = x[ok], y = y[ok])
  missing_pairs <- sum(is.na(raw[[1]]) | trimws(raw[[1]]) == "" | is.na(raw[[2]]) | trimws(raw[[2]]) == "")
  non_numeric <- 0
  free_names <- setdiff(parameters, names(fixed_values))
  start <- initial_values[free_names]
  r_expression <- substitute_fixed(gsub("X", "x", expression, fixed = TRUE), fixed_values)
  formula <- as.formula(paste("y ~", r_expression))
  if (weight_by == "inverse_y_squared") {
    data$w <- 1 / data$y^2
    fit <- nls(
      formula,
      data = data,
      start = start,
      weights = w,
      control = nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-6)
    )
    weights <- data$w
  } else if (weight_by == "inverse_y") {
    data$w <- 1 / data$y
    fit <- nls(
      formula,
      data = data,
      start = start,
      weights = w,
      control = nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-6)
    )
    weights <- data$w
  } else if (weight_by == "inverse_x_squared") {
    data$w <- 1 / data$x^2
    fit <- nls(
      formula,
      data = data,
      start = start,
      weights = w,
      control = nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-6)
    )
    weights <- data$w
  } else if (length(bounds) > 0) {
    lower <- vapply(
      free_names,
      function(name) if (name %in% names(bounds)) bounds[[name]][1] else -Inf,
      numeric(1)
    )
    upper <- vapply(
      free_names,
      function(name) if (name %in% names(bounds)) bounds[[name]][2] else Inf,
      numeric(1)
    )
    fit <- nls(
      formula,
      data = data,
      start = start,
      algorithm = "port",
      lower = lower,
      upper = upper,
      control = nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-6)
    )
    weights <- rep(1, nrow(data))
  } else {
    fit <- nls(
      formula,
      data = data,
      start = start,
      control = nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-6)
    )
    weights <- rep(1, nrow(data))
  }
  coef_matrix <- summary(fit)$coefficients
  residuals <- as.numeric(residuals(fit))
  rss <- sum(weights * residuals^2)
  df <- df.residual(fit)
  t_critical <- qt((1 + confidence_level) / 2, df)
  rse <- sqrt(rss / df)
  ybar <- sum(weights * data$y) / sum(weights)
  tss <- sum(weights * (data$y - ybar)^2)
  r2 <- 1 - rss / tss
  grid <- seq(min(data$x), max(data$x), length.out = 100)
  curve <- as.numeric(predict(fit, newdata = data.frame(x = grid)))
  profile_ci <- list()
  if (ci_method == "profile") {
    for (name in free_names) {
      profile_ci[[name]] <- tryCatch(
        confint(fit, parm = name, level = confidence_level),
        error = function(e) NULL
      )
    }
  }
  param_entries <- vapply(
    parameters,
    function(name) {
      if (name %in% names(fixed_values)) {
        return(sprintf(
          '{"name": %s, "estimate": %s, "standard_error": null, "t": null, "p_value": null, "ci_lower": null, "ci_upper": null, "fixed": true}',
          str_json(name), num(fixed_values[[name]])
        ))
      }
      estimate <- coef_matrix[name, "Estimate"]
      standard_error <- coef_matrix[name, "Std. Error"]
      ci_lower <- estimate - t_critical * standard_error
      ci_upper <- estimate + t_critical * standard_error
      if (ci_method == "profile") {
        ci <- profile_ci[[name]]
        if (is.null(ci)) {
          ci_lower <- NA_real_
          ci_upper <- NA_real_
        } else {
          ci_lower <- ci[[1]]
          ci_upper <- ci[[2]]
        }
      }
      sprintf(
        '{"name": %s, "estimate": %s, "standard_error": %s, "t": %s, "p_value": %s, "ci_lower": %s, "ci_upper": %s, "fixed": false}',
        str_json(name),
        num(estimate),
        num(standard_error),
        num(coef_matrix[name, "t value"]),
        num(coef_matrix[name, "Pr(>|t|)"]),
        num(ci_lower),
        num(ci_upper)
      )
    },
    character(1)
  )
  curve_json <- paste(
    vapply(
      seq_along(grid),
      function(i) sprintf('{"x": %s, "y": %s}', num(grid[i]), num(curve[i])),
      character(1)
    ),
    collapse = ", "
  )
  initial_json <- paste(
    vapply(
      names(initial_values),
      function(name) sprintf("%s: %s", str_json(name), num(initial_values[[name]])),
      character(1)
    ),
    collapse = ", "
  )
  fixed_json <- if (length(fixed_values) == 0) {
    "null"
  } else {
    paste0(
      "{",
      paste(
        vapply(
          names(fixed_values),
          function(name) sprintf("%s: %s", str_json(name), num(fixed_values[[name]])),
          character(1)
        ),
        collapse = ", "
      ),
      "}"
    )
  }
  bounds_json <- if (length(bounds) == 0) {
    "null"
  } else {
    paste0(
      "{",
      paste(
        vapply(
          names(bounds),
          function(name) sprintf(
            '%s: {"lower": %s, "upper": %s}',
            str_json(name), num(bounds[[name]][1]), num(bounds[[name]][2])
          ),
          character(1)
        ),
        collapse = ", "
      ),
      "}"
    )
  }
  params_json <- sprintf(
    paste0(
      '{"equation": "custom", "confidence_level": %s, "alpha": %s, ',
      '"initial_values": {%s}, "fixed_values": %s, "bounds": %s, ',
      '"shared_parameters": null, "interpolation_y": null, "weight_by": %s, ',
      '"ci_method": %s, "robust_method": "none", "rout_q": 0.01, ',
      '"custom_equation": {"expression": %s, "parameters": [%s]}}'
    ),
    num(confidence_level), num(alpha), initial_json, fixed_json, bounds_json,
    str_json(weight_by), str_json(ci_method), str_json(expression),
    paste(vapply(parameters, str_json, character(1)), collapse = ", ")
  )
  sprintf(
    paste0(
      '  {\n',
      '    "id": "%s",\n',
      '    "input": "%s",\n',
      '    "params": %s,\n',
      '    "n_pairs": %d,\n',
      '    "missing_pairs": %d,\n',
      '    "fit": {\n',
      '      "available": true,\n',
      '      "equation": "custom",\n',
      '      "equation_label": "user-defined equation",\n',
      '      "formula": %s,\n',
      '      "n": %d,\n',
      '      "parameter_count": %d,\n',
      '      "fitted_parameter_count": %d,\n',
      '      "residual_degrees_of_freedom": %d,\n',
      '      "parameters": [%s],\n',
      '      "r_squared": %s,\n',
      '      "residual_standard_error": %s,\n',
      '      "curve": [%s]\n',
      '    }\n',
      '  }'
    ),
    id, input_name, params_json,
    sum(ok), as.integer(missing_pairs),
    str_json(paste("Y =", expression)),
    nrow(data), length(parameters), length(free_names), df,
    paste(param_entries, collapse = ", "),
    num(r2), num(rse), curve_json
  )
}

cases <- c(
  run_case(
    "custom-line", "input_line.csv", "a + b * X", c("a", "b"),
    list(a = 0, b = 1)
  ),
  run_case(
    "custom-decay-fixed", "input_decay.csv", "C + A * exp(-B * X)", c("A", "B", "C"),
    list(A = 10, B = 0.8), fixed_values = list(C = 5)
  ),
  run_case(
    "custom-mm-bounded", "input_mm.csv", "Vmax * X / (Km + X)", c("Vmax", "Km"),
    list(Vmax = 10, Km = 2), bounds = list(Vmax = c(0, 20), Km = c(0.1, 10))
  ),
  run_case(
    "custom-weighted", "input_line.csv", "a + b * X", c("a", "b"),
    list(a = 0, b = 1), weight_by = "inverse_y_squared"
  ),
  run_case(
    "custom-line-profile", "input_line.csv", "a + b * X", c("a", "b"),
    list(a = 0, b = 1), ci_method = "profile"
  )
)

output <- paste0('{\n  "cases": [\n', paste(cases, collapse = ",\n"), "\n  ]\n}\n")
writeLines(output, out_path)
cat("wrote", out_path, "\n")
