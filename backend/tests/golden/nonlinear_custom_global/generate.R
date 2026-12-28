#!/usr/bin/env Rscript

# Golden reference for shared-parameter custom equations, fitted with base R nls().

dir <- "backend/tests/golden/nonlinear_custom_global"
out_path <- file.path(dir, "expected.json")
source("backend/tests/golden/nonlinear_diagnostics_helpers.R")
source("backend/tests/golden/nonlinear_uncertainty_helpers.R")

num <- function(value) {
  if (is.null(value) || length(value) == 0 || is.na(value) || !is.finite(value)) return("null")
  sprintf("%.17g", value)
}

str_json <- function(value) {
  paste0('"', gsub('"', '\\"', value, fixed = TRUE), '"')
}

replace_word <- function(text, name, replacement) {
  gsub(paste0("\\b", name, "\\b"), replacement, text, perl = TRUE)
}

json_map <- function(values) {
  if (length(values) == 0) return("null")
  entries <- vapply(
    names(values),
    function(name) sprintf("%s: %s", str_json(name), num(values[[name]])),
    character(1)
  )
  paste0("{", paste(entries, collapse = ", "), "}")
}

eval_rhs <- function(expression, xs, values) {
  rhs <- gsub("X", ".x", expression, fixed = TRUE)
  for (name in names(values)) {
    rhs <- replace_word(rhs, name, sprintf("(%.17g)", values[[name]]))
  }
  as.numeric(eval(parse(text = rhs), envir = list(.x = xs)))
}

json_targets <- function(targets) {
  if (is.null(targets) || length(targets) == 0) return("null")
  paste0("[", paste(vapply(as.numeric(targets), num, character(1)), collapse = ", "), "]")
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

param_json <- function(name, r_name, fixed_value = NULL) {
  if (!is.null(fixed_value)) {
    return(sprintf(
      '{"name": %s, "estimate": %s, "standard_error": null, "t": null, "p_value": null, "ci_lower": null, "ci_upper": null, "fixed": true}',
      str_json(name), num(fixed_value)
    ))
  }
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
    '{"name": %s, "estimate": %s, "standard_error": %s, "t": %s, "p_value": %s, "ci_lower": %s, "ci_upper": %s, "fixed": false}',
    str_json(name),
    num(estimate),
    num(se),
    num(coef_matrix[r_name, "t value"]),
    num(coef_matrix[r_name, "Pr(>|t|)"]),
    num(lower),
    num(upper)
  )
}

curve_json <- function(grid, ys) {
  points <- vapply(
    seq_along(grid),
    function(i) sprintf('{"x": %s, "y": %s}', num(grid[i]), num(ys[i])),
    character(1)
  )
  paste(points, collapse = ", ")
}

cases <- list(
  list(
    id = "custom-global-line",
    input = "input_line_global.csv",
    expression = "a + b * X",
    parameters = c("a", "b"),
    shared = c("b"),
    start = list(a = 0, b = 1)
  ),
  list(
    id = "custom-global-decay",
    input = "input_decay_global.csv",
    expression = "Plateau + Span * exp(-k * X)",
    parameters = c("Plateau", "Span", "k"),
    shared = c("Span"),
    fixed = list(Plateau = 1),
    bounds = list(k = list(lower = 0.2, upper = 0.8)),
    start = list(Span = 5, k = 0.5)
  ),
  list(
    id = "custom-global-weighted",
    input = "input_line_global.csv",
    expression = "a + b * X",
    parameters = c("a", "b"),
    shared = c("b"),
    bounds = list(b = list(lower = 0.5, upper = 2.0)),
    weight_by = "inverse_y_squared",
    start = list(a = 0, b = 1)
  ),
  list(
    id = "custom-global-line-profile",
    input = "input_line_global.csv",
    expression = "a + b * X",
    parameters = c("a", "b"),
    shared = c("b"),
    ci_method = "profile",
    tol = 1e-6,
    start = list(a = 0, b = 1)
  ),
  list(
    id = "custom-global-line-interpolation",
    input = "input_line_global.csv",
    expression = "a + b * X",
    parameters = c("a", "b"),
    shared = c("b"),
    interpolation_y = c(10),
    start = list(a = 0, b = 1)
  )
)

entries <- character(length(cases))
for (i in seq_along(cases)) {
  case <- cases[[i]]
  expression <- case$expression
  parameter_names <- case$parameters
  shared <- case$shared
  fixed <- if (is.null(case$fixed)) list() else case$fixed
  bounds <- if (is.null(case$bounds)) list() else case$bounds
  weight_by <- if (is.null(case$weight_by)) "none" else case$weight_by
  ci_method <- if (is.null(case$ci_method)) "wald" else case$ci_method
  tol <- if (is.null(case$tol)) 1e-8 else case$tol
  confidence_level <- 0.95
  alpha <- 0.05
  fixed_names <- names(fixed)
  free_names <- parameter_names[!(parameter_names %in% fixed_names)]
  shared_names <- parameter_names[parameter_names %in% shared]
  per_y_names <- parameter_names[!(parameter_names %in% fixed_names) & !(parameter_names %in% shared)]
  global_names <- parameter_names[parameter_names %in% c(fixed_names, shared)]

  raw <- read.csv(file.path(dir, case$input), colClasses = "character")
  long <- rbind(
    data.frame(x = as.numeric(raw[[1]]), y = as.numeric(raw[[2]]), g = 1),
    data.frame(x = as.numeric(raw[[1]]), y = as.numeric(raw[[3]]), g = 2)
  )
  long <- long[is.finite(long$x) & is.finite(long$y), ]
  weights <- if (weight_by == "inverse_y_squared") 1 / long$y^2 else rep(1, nrow(long))
  valid <- is.finite(weights) & weights > 0
  weighted_out_by_group <- c(
    sum(!valid & long$g == 1),
    sum(!valid & long$g == 2)
  )
  long <- long[valid, ]
  long$w <- weights[valid]
  n <- nrow(long)

  start <- numeric(0)
  for (name in free_names) {
    if (name %in% shared) {
      start[[name]] <- case$start[[name]]
    } else {
      for (g in 1:2) {
        start[[paste0(name, "_", g)]] <- case$start[[name]]
      }
    }
  }

  rhs <- gsub("X", "x", expression, fixed = TRUE)
  for (name in parameter_names) {
    if (name %in% fixed_names) {
      replacement <- sprintf("(%.17g)", fixed[[name]])
    } else if (name %in% shared) {
      replacement <- name
    } else {
      terms <- vapply(
        1:2,
        function(g) sprintf("%s_%d * I(g == %d)", name, g, g),
        character(1)
      )
      replacement <- paste0("(", paste(terms, collapse = " + "), ")")
    }
    rhs <- replace_word(rhs, name, replacement)
  }

  arguments <- list(
    formula = as.formula(paste("y ~", rhs)),
    data = long,
    start = start,
    weights = long$w,
    control = nls.control(maxiter = 500, minFactor = 1e-12, tol = tol)
  )
  if (length(bounds) > 0) {
    lower <- stats::setNames(rep(-Inf, length(start)), names(start))
    upper <- stats::setNames(rep(Inf, length(start)), names(start))
    for (name in names(bounds)) {
      r_names <- if (name %in% shared) name else paste0(name, "_", 1:2)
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
  fit_coef <- coef(fit)
  coef_matrix <- summary(fit)$coefficients
  fitted_count <- length(start)
  df <- n - fitted_count
  t_critical <- qt((1 + confidence_level) / 2, df)
  theta <- fit_coef[names(start)]
  covariance <- tryCatch(
    as.matrix(vcov(fit))[names(start), names(start), drop = FALSE],
    error = function(e) NULL
  )
  residuals <- as.numeric(residuals(fit))
  rss <- sum(long$w * residuals^2)
  rse <- sqrt(rss / df)
  ybar <- sum(long$w * long$y) / sum(long$w)
  tss <- sum(long$w * (long$y - ybar)^2)
  r_squared <- 1 - rss / tss
  adjusted_r_squared <- 1 - (1 - r_squared) * (n - 1) / df
  profile_ci <- list()
  if (ci_method == "profile") {
    for (r_name in names(start)) {
      profile_ci[[r_name]] <- tryCatch(
        confint(fit, parm = r_name, level = confidence_level),
        error = function(e) NULL
      )
    }
  }

  global_param_entries <- vapply(
    global_names,
    function(name) {
      if (name %in% fixed_names) {
        param_json(name, name, fixed[[name]])
      } else {
        param_json(name, name)
      }
    },
    character(1)
  )
  global_initial <- list()
  for (name in global_names) {
    global_initial[[name]] <- if (name %in% fixed_names) fixed[[name]] else case$start[[name]]
  }

  y_entries <- character(2)
  for (g in 1:2) {
    group <- long[long$g == g, ]
    group_residuals <- residuals[long$g == g]
    group_rss <- sum(group$w * group_residuals^2)
    group_ybar <- sum(group$w * group$y) / sum(group$w)
    group_tss <- sum(group$w * (group$y - group_ybar)^2)
    group_r2 <- 1 - group_rss / group_tss
    values <- list()
    for (name in parameter_names) {
      if (name %in% fixed_names) {
        values[[name]] <- fixed[[name]]
      } else if (name %in% shared) {
        values[[name]] <- fit_coef[[name]]
      } else {
        values[[name]] <- fit_coef[[paste0(name, "_", g)]]
      }
    }
    grid <- seq(min(group$x), max(group$x), length.out = 100)
    group_values <- function(th) {
      mapped <- list()
      for (name in parameter_names) {
        mapped[[name]] <- if (name %in% fixed_names) {
          fixed[[name]]
        } else if (name %in% shared) {
          th[[name]]
        } else {
          th[[paste0(name, "_", g)]]
        }
      }
      mapped
    }
    group_fn <- function(xv, th = theta) {
      eval_rhs(expression, xv, group_values(th))
    }
    y_interpolations <- json_interpolations(
      case$interpolation_y,
      group_fn,
      min(group$x),
      max(group$x),
      theta,
      covariance,
      t_critical
    )
    curve_values <- eval_rhs(expression, grid, values)
    confidence_band_json <- ""
    prediction_band_json <- ""
    if (!is.null(covariance) && length(theta) > 0) {
      grid_gradient <- central_difference_gradient(group_fn, grid, theta)
      band_variance <- rowSums((grid_gradient %*% covariance) * grid_gradient)
      band_half <- t_critical * sqrt(pmax(0, band_variance))
      confidence_band_json <- json_band(
        grid, curve_values - band_half, curve_values + band_half
      )
      if (weight_by == "none") {
        prediction_half <- t_critical * sqrt(rse^2 + pmax(0, band_variance))
        prediction_band_json <- json_band(
          grid, curve_values - prediction_half, curve_values + prediction_half
        )
      }
    }
    y_param_entries <- vapply(
      per_y_names,
      function(name) param_json(name, paste0(name, "_", g)),
      character(1)
    )
    y_initial <- list()
    for (name in per_y_names) y_initial[[name]] <- case$start[[name]]
    diagnostic_group <- sqrt(group$w) * group_residuals
    diagnostics_json <- residual_diagnostics_json(diagnostic_group)
    residual_points_json <- json_residual_points(
      group$x, group$y, group_residuals, rse, diagnostic_group
    )
    standardized_group <- if (rse > 0) diagnostic_group / rse else diagnostic_group * 0
    residual_guides <- json_residual_guides(standardized_group)
    y_entries[g] <- sprintf(
      '{\n        "column_index": %d,\n        "title": %s,\n        "n_pairs": %d,\n        "missing_pairs": 0,\n        "non_numeric_pairs": 0,\n        "weighted_out_pairs": %d,\n        "domain_out_pairs": 0,\n        "x_title": "X",\n        "initial_values": %s,\n        "parameters": [%s],\n        "r_squared": %s,\n        "curve": [%s],\n        "confidence_band": [%s],\n        "prediction_band": [%s],\n        "residual_points": [%s],\n        "residual_order": %s,\n        "normal_qq": %s,\n        "interpolations": %s,\n        "diagnostics": %s\n      }',
      g,
      str_json(paste0("Y", g)),
      nrow(group),
      weighted_out_by_group[g],
      json_map(y_initial),
      paste(y_param_entries, collapse = ", "),
      num(group_r2),
      curve_json(grid, curve_values),
      confidence_band_json,
      prediction_band_json,
      residual_points_json,
      residual_guides$order,
      residual_guides$qq,
      y_interpolations,
      diagnostics_json
    )
  }

  fixed_json <- if (length(fixed) == 0) "null" else json_map(fixed)
  bounds_json <- if (length(bounds) == 0) {
    "null"
  } else {
    entries_b <- vapply(
      names(bounds),
      function(name) sprintf(
        '%s: {"lower": %s, "upper": %s}',
        str_json(name), num(bounds[[name]]$lower), num(bounds[[name]]$upper)
      ),
      character(1)
    )
    paste0("{", paste(entries_b, collapse = ", "), "}")
  }
  params_json <- sprintf(
    paste0(
      '{"equation": "custom", "confidence_level": %s, "alpha": %s, ',
      '"initial_values": %s, "fixed_values": %s, "bounds": %s, ',
      '"shared_parameters": [%s], "interpolation_y": %s, "weight_by": %s, ',
      '"ci_method": %s, "robust_method": "none", "rout_q": 0.01, ',
      '"custom_equation": {"expression": %s, "parameters": [%s]}}'
    ),
    num(confidence_level), num(alpha), json_map(case$start), fixed_json, bounds_json,
    paste(vapply(shared, str_json, character(1)), collapse = ", "),
    json_targets(case$interpolation_y), str_json(weight_by), str_json(ci_method),
    str_json(expression),
    paste(vapply(parameter_names, str_json, character(1)), collapse = ", ")
  )
  entries[i] <- sprintf(
    paste0(
      '  {\n',
      '    "id": "%s",\n',
      '    "input": "%s",\n',
      '    "params": %s,\n',
      '    "global_fit": {\n',
      '      "available": true,\n',
      '      "equation": "custom",\n',
      '      "equation_label": "user-defined equation",\n',
      '      "formula": %s,\n',
      '      "n": %d,\n',
      '      "y_count": 2,\n',
      '      "parameter_count": %d,\n',
      '      "fitted_parameter_count": %d,\n',
      '      "residual_degrees_of_freedom": %d,\n',
      '      "initial_values": %s,\n',
      '      "parameters": [%s],\n',
      '      "r_squared": %s,\n',
      '      "adjusted_r_squared": %s,\n',
      '      "residual_standard_error": %s\n',
      '    },\n',
      '    "global_y_results": [\n      %s\n    ]\n',
      '  }'
    ),
    case$id, case$input, params_json,
    str_json(paste("Y =", expression)),
    n, length(parameter_names), fitted_count, df,
    json_map(global_initial),
    paste(global_param_entries, collapse = ", "),
    num(r_squared), num(adjusted_r_squared), num(rse),
    paste(y_entries, collapse = ",\n      ")
  )
}

writeLines(
  sprintf('{\n  "cases": [\n%s\n  ]\n}\n', paste(entries, collapse = ",\n")),
  out_path
)
