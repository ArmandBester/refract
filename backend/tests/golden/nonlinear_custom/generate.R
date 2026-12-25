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

json_targets <- function(targets) {
  if (is.null(targets) || length(targets) == 0) return("null")
  paste0("[", paste(vapply(as.numeric(targets), num, character(1)), collapse = ", "), "]")
}

replace_word <- function(text, name, replacement) {
  gsub(paste0("\\b", name, "\\b"), replacement, text, perl = TRUE)
}

eval_rhs <- function(expression, xs, values) {
  rhs <- gsub("X", "x", expression, fixed = TRUE)
  for (name in names(values)) {
    rhs <- replace_word(rhs, name, sprintf("(%.17g)", values[[name]]))
  }
  as.numeric(eval(parse(text = rhs), envir = list(x = xs)))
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

interpolation_interval <- function(fn_theta, root, theta, covariance, t_critical) {
  if (is.null(covariance) || length(theta) == 0) {
    return(c(NA_real_, NA_real_))
  }
  x_step <- 1e-6 * max(1, abs(root))
  slope <- (fn_theta(root + x_step, theta) - fn_theta(root - x_step, theta)) / (2 * x_step)
  gradient <- vapply(
    seq_along(theta),
    function(i) {
      step <- 1e-6 * max(1, abs(theta[i]))
      plus <- theta
      minus <- theta
      plus[i] <- plus[i] + step
      minus[i] <- minus[i] - step
      (fn_theta(root, plus) - fn_theta(root, minus)) / (2 * step)
    },
    numeric(1)
  )
  if (!is.finite(slope) || slope == 0) return(c(NA_real_, NA_real_))
  variance <- as.numeric(t(gradient) %*% as.matrix(covariance) %*% gradient)
  width <- t_critical * sqrt(max(0, variance)) / abs(slope)
  if (!is.finite(width)) return(c(NA_real_, NA_real_))
  c(root - width, root + width)
}

json_interpolations <- function(
  targets, fn_theta, x_min, x_max, theta, covariance, t_critical
) {
  if (is.null(targets) || length(targets) == 0) return("[]")
  entries <- character(0)
  for (target in targets) {
    roots <- find_roots(function(xv) fn_theta(xv, theta), x_min, x_max, target)
    for (root in roots) {
      ci <- interpolation_interval(fn_theta, root, theta, covariance, t_critical)
      lower <- if (is.na(ci[1])) "null" else num(ci[1])
      upper <- if (is.na(ci[2])) "null" else num(ci[2])
      entries <- c(
        entries,
        sprintf(
          '{"target_y": %s, "x": %s, "ci_lower": %s, "ci_upper": %s}',
          num(target), num(root), lower, upper
        )
      )
    }
  }
  paste0("[", paste(entries, collapse = ", "), "]")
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
  for (pos in seq_along(x)) {
    optional <- function(value) if (is.na(value)) "null" else num(value)
    entries[pos] <- sprintf(
      '{"row_index": %d, "x": %s, "y": %s, "robust_residual": %s, "tested": %s, "t_ratio": %s, "p_value": %s, "threshold": %s, "is_outlier": %s}',
      rows[pos], num(x[pos]), num(y[pos]), num(residuals[pos]),
      tolower(as.character(test$tested[pos])),
      optional(test$t_ratio[pos]),
      optional(test$p_values[pos]),
      optional(test$thresholds[pos]),
      tolower(as.character(flags[pos]))
    )
  }
  paste(entries, collapse = ", ")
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
                     confidence_level = 0.95, alpha = 0.05, ci_method = "wald",
                     interpolation_y = NULL, robust_method = "none", rout_q = 0.01) {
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
  rout_json <- "null"
  if (robust_method == "rout") {
    robust_control <- nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-6)
    robust_fit <- fit
    current_theta <- stats::coef(fit)[free_names]
    converged <- FALSE
    for (iteration in seq_len(200)) {
      robust_residuals <- as.numeric(stats::residuals(robust_fit))
      spread <- rsdr_value(robust_residuals, nrow(data), length(free_names))
      if (!is.finite(spread) || spread <= 0) {
        stop("zero robust spread in golden case")
      }
      robust_weights <- 1 / (1 + (robust_residuals / spread)^2)
      step_args <- list(
        formula = formula,
        data = data,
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
    robust_residuals <- as.numeric(stats::residuals(robust_fit))
    robust_spread <- rsdr_value(robust_residuals, nrow(data), length(free_names))
    rout_df <- nrow(data) - length(free_names)
    test <- rout_test(robust_residuals, robust_spread, rout_q, rout_df)
    flags <- test$flags
    outlier_count <- sum(flags)
    kept <- !flags
    kept_n <- sum(kept)
    points_json <- json_rout_points(
      seq_along(x) - 1L, x, y, robust_residuals, flags, test
    )
    robust_param_json <- paste(
      vapply(
        free_names,
        function(name) sprintf(
          '{"name": %s, "estimate": %s}',
          str_json(name), num(stats::coef(robust_fit)[[name]])
        ),
        character(1)
      ),
      collapse = ", "
    )
    rout_json <- sprintf(
      '{"q": %s, "df": %d, "rsdr": %s, "tested_count": %d, "outlier_count": %d, "kept_n": %d, "robust_parameters": [%s], "points": [%s]}',
      num(rout_q), as.integer(rout_df), num(robust_spread),
      as.integer(test$tested_count), as.integer(outlier_count), as.integer(kept_n),
      robust_param_json, points_json
    )
    if (outlier_count > 0) {
      data <- data[kept, , drop = FALSE]
      weights <- weights[kept]
      refit_args <- list(
        formula = formula,
        data = data,
        start = start,
        control = robust_control
      )
      if (length(bounds) > 0) {
        refit_args$algorithm <- "port"
        refit_args$lower <- lower
        refit_args$upper <- upper
      }
      fit <- do.call(nls, refit_args)
    }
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
  theta <- as.numeric(coef(fit)[free_names])
  names(theta) <- free_names
  covariance <- if (length(free_names) > 0) {
    tryCatch(
      as.matrix(vcov(fit))[free_names, free_names, drop = FALSE],
      error = function(e) NULL
    )
  } else {
    NULL
  }
  fn_curve <- function(xv, th = theta) {
    values <- fixed_values
    for (i in seq_along(free_names)) {
      values[[free_names[[i]]]] <- th[[i]]
    }
    eval_rhs(expression, xv, values)
  }
  interpolations_json <- json_interpolations(
    interpolation_y,
    fn_curve,
    min(data$x),
    max(data$x),
    theta,
    covariance,
    t_critical
  )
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
      '"shared_parameters": null, "interpolation_y": %s, "weight_by": %s, ',
      '"ci_method": %s, "robust_method": %s, "rout_q": %s, ',
      '"custom_equation": {"expression": %s, "parameters": [%s]}}'
    ),
    num(confidence_level), num(alpha), initial_json, fixed_json, bounds_json,
    json_targets(interpolation_y), str_json(weight_by), str_json(ci_method),
    str_json(robust_method), num(rout_q), str_json(expression),
    paste(vapply(parameters, str_json, character(1)), collapse = ", ")
  )
  rout_field <- if (robust_method == "rout") {
    sprintf(',\n      "rout": %s', rout_json)
  } else {
    ""
  }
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
      '      "curve": [%s],\n',
      '      "interpolations": %s%s\n',
      '    }\n',
      '  }'
    ),
    id, input_name, params_json,
    sum(ok), as.integer(missing_pairs),
    str_json(paste("Y =", expression)),
    nrow(data), length(parameters), length(free_names), df,
    paste(param_entries, collapse = ", "),
    num(r2), num(rse), curve_json, interpolations_json, rout_field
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
  ),
  run_case(
    "custom-line-interpolation", "input_line.csv", "a + b * X", c("a", "b"),
    list(a = 0, b = 1), interpolation_y = c(5.5)
  ),
  run_case(
    "custom-line-rout", "input_rout_line.csv", "a + b * X", c("a", "b"),
    list(a = 0, b = 1), robust_method = "rout"
  )
)

output <- paste0('{\n  "cases": [\n', paste(cases, collapse = ",\n"), "\n  ]\n}\n")
writeLines(output, out_path)
cat("wrote", out_path, "\n")
