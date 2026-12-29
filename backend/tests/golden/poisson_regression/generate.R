#!/usr/bin/env Rscript
# Generate golden expected values for Poisson regression.
#
# Run from the repository root:
#   Rscript backend/tests/golden/poisson_regression/generate.R

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) {
  normalizePath(dirname(sub("^--file=", "", script_arg)))
} else {
  "."
}
out_dir <- if (length(args) >= 1) args[1] else script_dir

COMPUTE_NOTE <- "Poisson regression could not be computed for these data."

jstr <- function(s) {
  s <- gsub("\\\\", "\\\\\\\\", s)
  s <- gsub("\"", "\\\\\\\"", s)
  paste0("\"", s, "\"")
}

to_json <- function(x) {
  if (is.null(x)) return("null")
  if (is.list(x)) {
    if (!is.null(names(x))) {
      parts <- character(length(x))
      for (i in seq_along(x)) {
        parts[i] <- paste0(jstr(names(x)[i]), ":", to_json(x[[i]]))
      }
      return(paste0("{", paste(parts, collapse = ","), "}"))
    }
    if (length(x) == 0) return("[]")
    parts <- vapply(x, to_json, character(1))
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
  if (length(x) == 0) return("null")
  if (length(x) > 1L) {
    parts <- vapply(seq_along(x), function(i) to_json(x[[i]]), character(1))
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
  if (is.character(x)) return(jstr(x))
  if (is.logical(x)) {
    if (is.na(x)) return("null")
    return(if (x) "true" else "false")
  }
  if (is.numeric(x)) {
    if (is.na(x) || !is.finite(x)) return("null")
    return(sprintf("%.17g", x))
  }
  stop("unsupported JSON value")
}

read_case <- function(file_name) {
  data <- read.csv(
    file.path(out_dir, file_name),
    colClasses = "character",
    check.names = FALSE,
    na.strings = character(0)
  )
  for (i in seq_along(data)) {
    values <- trimws(data[[i]])
    values[is.na(values)] <- ""
    data[[i]] <- values
  }
  data
}

lookup_reference <- function(reference_levels, column_index) {
  for (entry in reference_levels) {
    if (as.integer(entry$column_index) == as.integer(column_index)) {
      return(entry$level)
    }
  }
  NULL
}

poisson_case <- function(case) {
  params <- case$params
  raw <- read_case(case$input_file)
  header <- names(raw)
  total <- nrow(raw)
  outcome_index <- as.integer(params$outcome_column)
  predictor_indices <- as.integer(unlist(params$predictor_columns))
  selected <- c(outcome_index, predictor_indices) + 1L

  complete <- rep(TRUE, total)
  for (idx in selected) {
    complete <- complete & raw[[idx]] != ""
  }
  used <- raw[complete, , drop = FALSE]
  n_rows_used <- nrow(used)
  n_rows_excluded <- total - n_rows_used

  outcome_values <- suppressWarnings(as.numeric(used[[outcome_index + 1L]]))
  if (any(!is.finite(outcome_values)) || any(outcome_values < 0)) {
    stop("invalid outcome values in golden fixture")
  }
  y <- outcome_values

  predictors <- list()
  design_columns <- list()
  coefficient_meta <- list(
    list(
      term = "Intercept",
      column_index = NULL,
      column = NULL,
      coding = NULL,
      level = NULL,
      reference_level = NULL
    )
  )
  for (offset in seq_along(predictor_indices)) {
    col_index <- predictor_indices[offset]
    title <- header[col_index + 1L]
    values <- used[[col_index + 1L]]
    numeric_values <- suppressWarnings(as.numeric(values))
    is_numeric <- all(is.finite(numeric_values))
    if (is_numeric) {
      predictors[[length(predictors) + 1L]] <- list(
        column_index = col_index,
        column = title,
        coding = "numeric",
        levels = list(),
        reference_level = NULL
      )
      design_columns[[length(design_columns) + 1L]] <- numeric_values
      coefficient_meta[[length(coefficient_meta) + 1L]] <- list(
        term = title,
        column_index = col_index,
        column = title,
        coding = "numeric",
        level = NULL,
        reference_level = NULL
      )
    } else {
      levels_vec <- sort(unique(values))
      reference <- lookup_reference(params$reference_levels, col_index)
      if (is.null(reference) || !(reference %in% levels_vec) || length(levels_vec) < 2L) {
        stop("invalid categorical reference in golden fixture")
      }
      predictors[[length(predictors) + 1L]] <- list(
        column_index = col_index,
        column = title,
        coding = "categorical",
        levels = as.list(levels_vec),
        reference_level = reference
      )
      for (level in setdiff(levels_vec, reference)) {
        design_columns[[length(design_columns) + 1L]] <- as.numeric(values == level)
        coefficient_meta[[length(coefficient_meta) + 1L]] <- list(
          term = paste0(title, ": ", level, " vs ", reference),
          column_index = col_index,
          column = title,
          coding = "categorical",
          level = level,
          reference_level = reference
        )
      }
    }
  }

  design <- if (length(design_columns) == 0) {
    matrix(1, nrow = n_rows_used, ncol = 1)
  } else {
    cbind(1, do.call(cbind, design_columns))
  }
  colnames(design) <- c("Intercept", paste0("X", seq_len(ncol(design) - 1)))

  outcome_meta <- list(
    column_index = outcome_index,
    column = header[outcome_index + 1L],
    min_count = min(y),
    max_count = max(y)
  )

  base <- list(
    outcome = outcome_meta,
    predictors = predictors,
    n_rows_used = n_rows_used,
    n_rows_excluded = n_rows_excluded,
    total_count = sum(y),
    zero_count = sum(y == 0)
  )

  design_meta <- list(
    x = lapply(seq_len(nrow(design)), function(i) as.numeric(design[i, ])),
    y = as.list(y)
  )

  unavailable <- function(note) {
    c(base, list(
      available = FALSE,
      note = note,
      residual_degrees_of_freedom = NULL,
      coefficients = list(),
      log_likelihood = NULL,
      null_log_likelihood = NULL,
      null_deviance = NULL,
      residual_deviance = NULL,
      aic = NULL,
      mcfadden_r2 = NULL,
      overall = list(statistic = NULL, df = NULL, p_value = NULL),
      design = design_meta
    ))
  }

  if (sum(y) == 0) {
    return(unavailable(COMPUTE_NOTE))
  }

  model_df <- data.frame(y = y, design[, -1, drop = FALSE], check.names = FALSE)
  if (ncol(design) > 1) {
    names(model_df) <- c("y", colnames(design)[-1])
  } else {
    names(model_df) <- "y"
  }
  fit_formula <- if (ncol(design) > 1) {
    as.formula(paste("y ~", paste(colnames(design)[-1], collapse = " + ")))
  } else {
    y ~ 1
  }
  fit <- tryCatch(
    suppressWarnings(
      glm(
        fit_formula,
        data = model_df,
        family = poisson(),
        control = glm.control(maxit = 100, epsilon = 1e-12)
      )
    ),
    error = function(e) NULL
  )
  if (is.null(fit)) return(unavailable(COMPUTE_NOTE))
  fitted_means <- fitted(fit)
  if (
    !isTRUE(fit$converged) ||
      any(!is.finite(fitted_means)) ||
      any(fitted_means <= 0)
  ) {
    return(unavailable(COMPUTE_NOTE))
  }
  coefficient_values <- coef(fit)
  variance <- tryCatch(as.matrix(vcov(fit)), error = function(e) NULL)
  if (
    is.null(variance) ||
      length(coefficient_values) != ncol(design) ||
      qr(design)$rank != ncol(design) ||
      any(!is.finite(coefficient_values)) ||
      any(!is.finite(variance))
  ) {
    return(unavailable(COMPUTE_NOTE))
  }
  standard_errors <- sqrt(diag(variance))
  if (any(!is.finite(standard_errors)) || any(standard_errors <= 0)) {
    return(unavailable(COMPUTE_NOTE))
  }

  null_fit <- tryCatch(
    suppressWarnings(glm(y ~ 1, family = poisson(), control = glm.control(maxit = 100, epsilon = 1e-12))),
    error = function(e) NULL
  )
  if (is.null(null_fit)) return(unavailable(COMPUTE_NOTE))
  null_log_likelihood <- as.numeric(logLik(null_fit))

  z_critical <- qnorm(1 - (1 - params$confidence_level) / 2)
  coefficients <- vector("list", length(coefficient_meta))
  for (i in seq_along(coefficient_meta)) {
    meta <- coefficient_meta[[i]]
    estimate <- as.numeric(coefficient_values[i])
    se <- as.numeric(standard_errors[i])
    z_value <- estimate / se
    p_value <- 2 * pnorm(-abs(z_value))
    ci_lower <- estimate - z_critical * se
    ci_upper <- estimate + z_critical * se
    coefficients[[i]] <- c(meta, list(
      estimate = estimate,
      standard_error = se,
      z = z_value,
      p_value = p_value,
      ci_lower = ci_lower,
      ci_upper = ci_upper,
      rate_ratio = exp(estimate),
      rr_ci_lower = exp(ci_lower),
      rr_ci_upper = exp(ci_upper)
    ))
  }

  log_likelihood <- as.numeric(logLik(fit))
  null_deviance <- as.numeric(fit$null.deviance)
  residual_deviance <- as.numeric(fit$deviance)
  degrees <- length(coefficient_values) - 1L
  llr_statistic <- 2 * (log_likelihood - null_log_likelihood)
  llr_p_value <- pchisq(llr_statistic, degrees, lower.tail = FALSE)
  aic <- -2 * log_likelihood + 2 * length(coefficient_values)
  mcfadden_r2 <- 1 - log_likelihood / null_log_likelihood

  c(base, list(
    available = TRUE,
    note = NULL,
    residual_degrees_of_freedom = n_rows_used - ncol(design),
    coefficients = coefficients,
    log_likelihood = log_likelihood,
    null_log_likelihood = null_log_likelihood,
    null_deviance = null_deviance,
    residual_deviance = residual_deviance,
    aic = aic,
    mcfadden_r2 = mcfadden_r2,
    overall = list(
      statistic = llr_statistic,
      df = degrees,
      p_value = llr_p_value
    ),
    design = design_meta
  ))
}

base_params <- list(confidence_level = 0.95, alpha = 0.05)
cases <- list(
  list(
    name = "numeric_predictors",
    input_file = "numeric.csv",
    params = c(
      base_params,
      list(
        outcome_column = 0L,
        predictor_columns = list(1L, 2L),
        reference_levels = list()
      )
    )
  ),
  list(
    name = "numeric_narrow_ci",
    input_file = "numeric.csv",
    params = list(
      confidence_level = 0.9,
      alpha = 0.01,
      outcome_column = 0L,
      predictor_columns = list(1L, 2L),
      reference_levels = list()
    )
  ),
  list(
    name = "single_predictor",
    input_file = "single_predictor.csv",
    params = c(
      base_params,
      list(
        outcome_column = 0L,
        predictor_columns = list(1L),
        reference_levels = list()
      )
    )
  ),
  list(
    name = "outcome_not_first",
    input_file = "outcome_second.csv",
    params = c(
      base_params,
      list(
        outcome_column = 1L,
        predictor_columns = list(0L),
        reference_levels = list()
      )
    )
  ),
  list(
    name = "categorical_reference_b",
    input_file = "categorical.csv",
    params = c(
      base_params,
      list(
        outcome_column = 0L,
        predictor_columns = list(1L, 2L),
        reference_levels = list(
          list(column_index = 1L, level = "B")
        )
      )
    )
  ),
  list(
    name = "two_categorical_references",
    input_file = "two_categorical.csv",
    params = c(
      base_params,
      list(
        outcome_column = 0L,
        predictor_columns = list(1L, 2L),
        reference_levels = list(
          list(column_index = 1L, level = "Male"),
          list(column_index = 2L, level = "North")
        )
      )
    )
  ),
  list(
    name = "missing_rows_excluded",
    input_file = "missing.csv",
    params = c(
      base_params,
      list(
        outcome_column = 0L,
        predictor_columns = list(1L, 2L),
        reference_levels = list()
      )
    )
)
)

out_cases <- lapply(cases, function(case) {
  c(
    list(
      name = case$name,
      input_file = case$input_file,
      params = case$params
    ),
    poisson_case(case)
  )
})

writeLines(
  to_json(list(cases = out_cases)),
  file.path(out_dir, "expected.json")
)
cat("Wrote", file.path(out_dir, "expected.json"), "\n")
