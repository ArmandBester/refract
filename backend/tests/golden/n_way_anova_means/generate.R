#!/usr/bin/env Rscript
# Generate golden expected values for N-way ANOVA model-adjusted means.
#
# Run from the repository root:
#   Rscript backend/tests/golden/n_way_anova_means/generate.R

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

suppressPackageStartupMessages(library(emmeans))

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
  if (is.character(x)) {
    if (length(x) == 1) return(jstr(x))
    parts <- vapply(x, jstr, character(1))
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
  if (is.logical(x)) {
    parts <- vapply(x, function(v) if (is.na(v)) "null" else if (v) "true" else "false", character(1))
    if (length(parts) == 1) return(parts)
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
  if (is.numeric(x)) {
    parts <- vapply(x, function(v) if (is.na(v) || !is.finite(v)) "null" else sprintf("%.17g", v), character(1))
    if (length(parts) == 1) return(parts)
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
  stop("unsupported JSON value")
}

finite_or_null <- function(v) {
  if (is.null(v) || length(v) == 0 || is.na(v) || !is.finite(v)) return(NULL)
  as.numeric(v)
}

parse_column <- function(raw) {
  raw <- trimws(as.character(raw))
  empty <- is.na(raw) | raw == ""
  vals <- suppressWarnings(as.numeric(raw))
  valid <- !empty & !is.na(vals) & is.finite(vals)
  status <- ifelse(valid, "numeric", ifelse(empty, "missing", "non_numeric"))
  list(values = ifelse(valid, vals, NA_real_), status = status)
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
parsed <- lapply(seq_along(names(data)), function(i) parse_column(data[[i]]))

case_specs <- list(
  list(name = "balanced 3-way means", source_indices = c(0, 1, 2, 3),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       margins = list(c(0L), c(1L), c(2L), c(0L, 1L), c(0L, 1L, 2L)),
       confidence_level = 0.95),
  list(name = "unbalanced 3-way proportional weights", source_indices = c(4, 5, 6, 7),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       margins = list(c(0L), c(1L), c(2L), c(0L, 1L)),
       confidence_level = 0.90),
  list(name = "unbalanced 3-way order C A B", source_indices = c(4, 5, 6, 7),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(3, 1, 2),
       margins = list(c(0L), c(1L), c(0L, 1L)),
       confidence_level = 0.95),
  list(name = "empty cell 3-way", source_indices = c(8, 9, 10, 11),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       margins = list(c(0L), c(1L), c(2L), c(0L, 1L), c(0L, 1L, 2L)),
       confidence_level = 0.95),
  list(name = "missing data 2-way", source_indices = c(12, 13, 14, 15),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2),
       margins = list(c(0L), c(1L), c(0L, 1L)),
       confidence_level = 0.95)
)

means_case <- function(spec) {
  source_indices <- as.integer(spec$source_indices)
  input_columns <- lapply(seq_along(source_indices), function(i) {
    list(source_index = source_indices[i], title = spec$titles[i])
  })

  response_source <- source_indices[spec$response + 1L]
  response_parsed <- parsed[[response_source + 1L]]
  factor_sources <- source_indices[spec$factors + 1L]
  raw_factor_values <- lapply(factor_sources, function(source) {
    trimws(as.character(data[[source + 1L]]))
  })

  kept_rows <- integer(0)
  response_values <- numeric(0)
  factor_value_rows <- list()
  n_rows <- nrow(data)
  for (row_index in seq_len(n_rows)) {
    if (response_parsed$status[row_index] != "numeric") next
    values <- vapply(raw_factor_values, function(column) column[row_index], character(1))
    if (any(is.na(values) | values == "")) next
    kept_rows <- c(kept_rows, row_index)
    response_values <- c(response_values, response_parsed$values[row_index])
    factor_value_rows[[length(factor_value_rows) + 1L]] <- values
  }
  n_rows_excluded <- n_rows - length(kept_rows)
  if (length(kept_rows) == 0) stop("No complete rows")

  factor_value_matrix <- do.call(rbind, factor_value_rows)
  k <- length(spec$factors)
  level_lists <- lapply(seq_len(k), function(position) {
    levels <- character(0)
    for (value in factor_value_matrix[, position]) {
      if (!(value %in% levels)) levels <- c(levels, value)
    }
    levels
  })

  fit_data <- data.frame(y = as.numeric(response_values))
  for (position in seq_len(k)) {
    fit_data[[paste0("F", position)]] <- factor(
      factor_value_matrix[, position],
      levels = level_lists[[position]]
    )
  }
  formula <- as.formula(paste("y ~", paste(paste0("F", seq_len(k)), collapse = " * ")))
  fit <- lm(formula, data = fit_data)
  residual_df <- fit$df.residual
  residual_ms <- summary(fit)$sigma^2

  factors <- list()
  for (position in seq_len(k)) {
    factors[[length(factors) + 1L]] <- list(
      column_index = as.integer(spec$factors[position]),
      column = spec$titles[spec$factors[position] + 1L],
      levels = level_lists[[position]]
    )
  }

  means <- list()
  for (margin_index in seq_along(spec$margins) - 1L) {
    margin <- as.integer(spec$margins[[margin_index + 1L]] + 1L)
    specs <- as.formula(paste("~", paste(paste0("F", margin), collapse = " * ")))
    emm <- emmeans(fit, specs, weights = "proportional")
    table <- as.data.frame(summary(emm, level = spec$confidence_level))
    source <- paste(
      vapply(margin, function(position) spec$titles[spec$factors[position] + 1L], character(1)),
      collapse = " x "
    )
    for (row_index in seq_len(nrow(table))) {
      level_names <- character(0)
      level_indices <- integer(0)
      for (position in margin) {
        value <- as.character(table[[paste0("F", position)]][row_index])
        level_names <- c(level_names, value)
        level_indices <- c(level_indices, match(value, level_lists[[position]]) - 1L)
      }
      available <- is.finite(table$emmean[row_index])
      means[[length(means) + 1L]] <- list(
        margin_index = as.integer(margin_index),
        source = source,
        factor_indices = as.list(as.integer(margin - 1L)),
        level_indices = as.list(as.integer(level_indices)),
        levels = as.list(level_names),
        available = available,
        estimate = if (available) finite_or_null(table$emmean[row_index]) else NULL,
        standard_error = if (available) finite_or_null(table$SE[row_index]) else NULL,
        df = if (available) finite_or_null(table$df[row_index]) else NULL,
        ci_lower = if (available) finite_or_null(table$lower.CL[row_index]) else NULL,
        ci_upper = if (available) finite_or_null(table$upper.CL[row_index]) else NULL
      )
    }
  }

  list(
    name = spec$name,
    params = list(
      response_column = as.integer(spec$response),
      factor_columns = as.integer(spec$factors),
      margins = lapply(spec$margins, as.list),
      confidence_level = spec$confidence_level,
      weights = "proportional"
    ),
    expected_kind = "multiple_variables",
    input_columns = input_columns,
    response_title = spec$titles[spec$response + 1L],
    n_rows_used = as.integer(length(kept_rows)),
    n_rows_excluded = as.integer(n_rows_excluded),
    residual_df = as.integer(residual_df),
    residual_ms = finite_or_null(residual_ms),
    factors = factors,
    means = means
  )
}

cases <- lapply(case_specs, means_case)
root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
