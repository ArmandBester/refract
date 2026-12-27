#!/usr/bin/env Rscript
# Generate golden expected values for logistic regression.
#
# Run from the repository root:
#   Rscript backend/tests/golden/logistic_regression/generate.R
#
# Uses base R glm(family = binomial()) as the reference. Predictors follow
# Refract's rules: complete rows only, numeric columns when every non-missing
# value parses as a finite number, otherwise categorical treatment coding with
# the chosen reference level. The expected JSON also stores the encoded design
# matrix so the Python golden test can cross-check statsmodels Logit.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) {
  normalizePath(dirname(sub("^--file=", "", script_arg)))
} else {
  "."
}
out_dir <- if (length(args) >= 1) args[1] else script_dir

SEPARATION_NOTE <- "Possible complete or quasi-complete separation; logistic regression is not available."
COMPUTE_NOTE <- "Logistic regression could not be computed for these data."

jstr <- function(s) {
  s <- gsub("\\\\", "\\\\\\\\", s)
  s <- gsub("\"", "\\\\\"", s)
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
  stop(sprintf("missing reference level for column %d", column_index))
}

logistic_case <- function(case) {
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

  outcome_values <- used[[outcome_index + 1L]]
  outcome_levels <- sort(unique(outcome_values))
  outcome_reference <- lookup_reference(params$reference_levels, outcome_index)
  if (length(outcome_levels) != 2L || !(outcome_reference %in% outcome_levels)) {
    stop("invalid outcome levels or reference in golden fixture")
  }
  outcome_event <- setdiff(outcome_levels, outcome_reference)
  y <- as.numeric(outcome_values == outcome_event)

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
  design_labels <- character()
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
      design_labels <- c(design_labels, title)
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
      if (length(levels_vec) < 2L || !(reference %in% levels_vec)) {
        stop("invalid categorical levels or reference in golden fixture")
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
        design_labels <- c(design_labels, paste0(title, ": ", level, " vs ", reference))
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

  design <- do.call(cbind, design_columns)
  design_full <- cbind(1, design)
  colnames(design_full) <- c("Intercept", paste0("X", seq_len(ncol(design))))
  model_df <- data.frame(y = y, design_full[, -1, drop = FALSE], check.names = FALSE)
  names(model_df) <- c("y", colnames(design_full)[-1])

  outcome_meta <- list(
    column_index = outcome_index,
    column = header[outcome_index + 1L],
    levels = as.list(outcome_levels),
    reference_level = outcome_reference,
    event_level = outcome_event
  )
  base <- list(
    outcome = outcome_meta,
    predictors = predictors,
    n_rows_used = n_rows_used,
    n_rows_excluded = n_rows_excluded,
    n_events = sum(y == 1),
    n_non_events = sum(y == 0)
  )
  design_meta <- list(
    x = lapply(seq_len(nrow(design_full)), function(i) as.numeric(design_full[i, ])),
    y = as.list(as.integer(y))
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

  fit <- tryCatch(
    suppressWarnings(
      glm(
        y ~ .,
        data = model_df,
        family = binomial(),
        control = glm.control(maxit = 100, epsilon = 1e-12)
      )
    ),
    error = function(e) NULL
  )
  if (is.null(fit)) return(unavailable(COMPUTE_NOTE))
  fitted_probabilities <- fitted(fit)
  if (
    !isTRUE(fit$converged) ||
      any(!is.finite(fitted_probabilities)) ||
      any(fitted_probabilities <= 1e-8) ||
      any(fitted_probabilities >= 1 - 1e-8)
  ) {
    return(unavailable(SEPARATION_NOTE))
  }
  coefficient_values <- coef(fit)
  variance <- tryCatch(as.matrix(vcov(fit)), error = function(e) NULL)
  if (
    is.null(variance) ||
      length(coefficient_values) != length(coefficient_meta) ||
      qr(design_full)$rank != ncol(design_full) ||
      any(!is.finite(coefficient_values)) ||
      any(!is.finite(variance))
  ) {
    return(unavailable(COMPUTE_NOTE))
  }
  standard_errors <- sqrt(diag(variance))
  if (any(!is.finite(standard_errors)) || any(standard_errors <= 0)) {
    return(unavailable(COMPUTE_NOTE))
  }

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
      odds_ratio = exp(estimate),
      or_ci_lower = exp(ci_lower),
      or_ci_upper = exp(ci_upper)
    ))
  }

  log_likelihood <- as.numeric(logLik(fit))
  null_deviance <- as.numeric(fit$null.deviance)
  null_log_likelihood <- -null_deviance / 2
  residual_deviance <- as.numeric(fit$deviance)
  degrees <- length(coefficient_values) - 1L
  llr_statistic <- 2 * (log_likelihood - null_log_likelihood)
  llr_p_value <- pchisq(llr_statistic, degrees, lower.tail = FALSE)
  aic <- -2 * log_likelihood + 2 * length(coefficient_values)
  mcfadden_r2 <- 1 - log_likelihood / null_log_likelihood

  c(base, list(
    available = TRUE,
    note = NULL,
    residual_degrees_of_freedom = n_rows_used - ncol(design_full),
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
        reference_levels = list(list(column_index = 0L, level = "0"))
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
      reference_levels = list(list(column_index = 0L, level = "0"))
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
        reference_levels = list(list(column_index = 0L, level = "0"))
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
        reference_levels = list(list(column_index = 1L, level = "0"))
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
          list(column_index = 0L, level = "0"),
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
          list(column_index = 0L, level = "0"),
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
        reference_levels = list(list(column_index = 0L, level = "0"))
      )
    )
  ),
  list(
    name = "complete_separation",
    input_file = "separation.csv",
    params = c(
      base_params,
      list(
        outcome_column = 0L,
        predictor_columns = list(1L),
        reference_levels = list(list(column_index = 0L, level = "0"))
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
    logistic_case(case)
  )
})

writeLines(
  to_json(list(cases = out_cases)),
  file.path(out_dir, "expected.json")
)
cat("Wrote", file.path(out_dir, "expected.json"), "\n")
