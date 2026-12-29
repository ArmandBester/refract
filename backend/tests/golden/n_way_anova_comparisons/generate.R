#!/usr/bin/env Rscript
# Generate golden expected values for N-way ANOVA pairwise and simple-effect
# comparisons. Post-hoc p-values use Holm within each by group. Confidence
# intervals are plain emmeans intervals (adjust = "none").
#
# Run from the repository root:
#   Rscript backend/tests/golden/n_way_anova_comparisons/generate.R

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

split_contrast <- function(text) {
  pieces <- strsplit(text, " - ", fixed = TRUE)[[1]]
  if (length(pieces) != 2) stop(paste("Cannot split contrast:", text))
  list(
    a = strsplit(trimws(pieces[1]), " ", fixed = TRUE)[[1]],
    b = strsplit(trimws(pieces[2]), " ", fixed = TRUE)[[1]]
  )
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
parsed <- lapply(seq_along(names(data)), function(i) parse_column(data[[i]]))

case_specs <- list(
  list(name = "balanced 3-way pairwise", source_indices = c(0, 1, 2, 3),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       requests = list(
         list(margin = c(0L), by = integer(0)),
         list(margin = c(1L), by = integer(0)),
         list(margin = c(2L), by = integer(0)),
         list(margin = c(0L, 1L), by = integer(0))
       ),
       confidence_level = 0.95),
  list(name = "balanced 3-way simple effects", source_indices = c(0, 1, 2, 3),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       requests = list(
         list(margin = c(0L), by = c(1L)),
         list(margin = c(1L), by = c(2L)),
         list(margin = c(0L), by = c(1L, 2L))
       ),
       confidence_level = 0.95),
  list(name = "unbalanced 3-way pairwise and simple", source_indices = c(4, 5, 6, 7),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       requests = list(
         list(margin = c(0L), by = integer(0)),
         list(margin = c(1L), by = integer(0)),
         list(margin = c(0L), by = c(1L))
       ),
       confidence_level = 0.90),
  list(name = "unbalanced 3-way order C A B", source_indices = c(4, 5, 6, 7),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(3, 1, 2),
       requests = list(
         list(margin = c(0L), by = integer(0)),
         list(margin = c(1L), by = integer(0)),
         list(margin = c(0L), by = c(1L))
       ),
       confidence_level = 0.95),
  list(name = "empty cell 3-way", source_indices = c(8, 9, 10, 11),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       requests = list(
         list(margin = c(0L), by = integer(0)),
         list(margin = c(0L), by = c(1L)),
         list(margin = c(0L, 1L), by = integer(0))
       ),
       confidence_level = 0.95),
  list(name = "missing data 2-way", source_indices = c(12, 13, 14, 15),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2),
       requests = list(
         list(margin = c(0L), by = integer(0)),
         list(margin = c(0L), by = c(1L))
       ),
       confidence_level = 0.95),
  list(name = "three-level 3-way Holm within by", source_indices = c(16, 17, 18, 19),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       requests = list(
         list(margin = c(0L), by = integer(0)),
         list(margin = c(0L), by = c(1L)),
         list(margin = c(0L), by = c(1L, 2L))
       ),
       confidence_level = 0.95)
)

comparisons_case <- function(spec) {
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

  comparisons <- list()
  for (request_index in seq_along(spec$requests) - 1L) {
    request <- spec$requests[[request_index + 1L]]
    margin <- as.integer(request$margin)
    by <- as.integer(request$by)
    margin_r <- margin + 1L
    by_r <- by + 1L
    specs_text <- paste0("~ ", paste(paste0("F", margin_r), collapse = " * "))
    if (length(by_r) > 0) {
      specs_text <- paste0(specs_text, " | ", paste(paste0("F", by_r), collapse = " * "))
    }
    emm <- emmeans(fit, as.formula(specs_text), weights = "proportional")
    con <- pairs(emm, adjust = "none")
    table <- as.data.frame(summary(con, infer = c(TRUE, TRUE), level = spec$confidence_level))
    ratio_column <- if ("t.ratio" %in% names(table)) "t.ratio" else "z.ratio"
    source <- paste(
      vapply(margin_r, function(position) spec$titles[spec$factors[position] + 1L], character(1)),
      collapse = " x "
    )
    by_source <- if (length(by_r) > 0) {
      paste(
        vapply(by_r, function(position) spec$titles[spec$factors[position] + 1L], character(1)),
        collapse = " x "
      )
    } else {
      NULL
    }
    rows <- list()
    group_keys <- character(0)
    for (row_index in seq_len(nrow(table))) {
      contrast_text <- as.character(table$contrast[row_index])
      parts <- split_contrast(contrast_text)
      if (length(parts$a) != length(margin_r) || length(parts$b) != length(margin_r)) {
        stop(paste("Unexpected contrast factor count:", contrast_text))
      }
      levels_a <- character(0)
      levels_b <- character(0)
      indices_a <- integer(0)
      indices_b <- integer(0)
      for (position in seq_along(margin_r)) {
        factor_position <- margin_r[position]
        levels_a <- c(levels_a, parts$a[position])
        levels_b <- c(levels_b, parts$b[position])
        indices_a <- c(indices_a, match(parts$a[position], level_lists[[factor_position]]) - 1L)
        indices_b <- c(indices_b, match(parts$b[position], level_lists[[factor_position]]) - 1L)
      }
      by_levels <- character(0)
      by_indices <- integer(0)
      for (position in seq_along(by_r)) {
        factor_position <- by_r[position]
        value <- as.character(table[[paste0("F", factor_position)]][row_index])
        by_levels <- c(by_levels, value)
        by_indices <- c(by_indices, match(value, level_lists[[factor_position]]) - 1L)
      }
      estimate <- suppressWarnings(as.numeric(table$estimate[row_index]))
      standard_error <- suppressWarnings(as.numeric(table$SE[row_index]))
      df_value <- suppressWarnings(as.numeric(table$df[row_index]))
      p_value <- suppressWarnings(as.numeric(table$p.value[row_index]))
      available <- is.finite(estimate) && is.finite(standard_error) &&
        is.finite(df_value) && is.finite(p_value)
      t_statistic <- if (available) suppressWarnings(as.numeric(table[[ratio_column]][row_index])) else NA_real_
      ci_lower <- if (available) suppressWarnings(as.numeric(table$lower.CL[row_index])) else NA_real_
      ci_upper <- if (available) suppressWarnings(as.numeric(table$upper.CL[row_index])) else NA_real_
      rows[[length(rows) + 1L]] <- list(
        request_index = as.integer(request_index),
        source = source,
        by_source = by_source,
        margin = as.list(as.integer(margin)),
        by = as.list(as.integer(by)),
        margin_level_indices_a = as.list(as.integer(indices_a)),
        margin_level_indices_b = as.list(as.integer(indices_b)),
        margin_levels_a = as.list(levels_a),
        margin_levels_b = as.list(levels_b),
        by_level_indices = as.list(as.integer(by_indices)),
        by_levels = as.list(by_levels),
        available = available,
        estimate = if (available) finite_or_null(estimate) else NULL,
        standard_error = if (available) finite_or_null(standard_error) else NULL,
        df = if (available) finite_or_null(df_value) else NULL,
        t_statistic = if (available) finite_or_null(t_statistic) else NULL,
        p_value = if (available) finite_or_null(p_value) else NULL,
        p_value_adjusted = NULL,
        ci_lower = if (available) finite_or_null(ci_lower) else NULL,
        ci_upper = if (available) finite_or_null(ci_upper) else NULL
      )
      group_keys <- c(group_keys, paste(by_indices, collapse = ","))
    }
    for (group_key in unique(group_keys)) {
      group_rows <- which(group_keys == group_key)
      available_rows <- group_rows[vapply(
        rows[group_rows],
        function(row) isTRUE(row$available),
        logical(1)
      )]
      if (length(available_rows) == 0) next
      raw_p <- vapply(
        rows[available_rows],
        function(row) as.numeric(row$p_value),
        numeric(1)
      )
      adjusted_p <- p.adjust(raw_p, method = "holm")
      for (index in seq_along(available_rows)) {
        rows[[available_rows[index]]]$p_value_adjusted <- finite_or_null(adjusted_p[index])
      }
    }
    for (row in rows) {
      comparisons[[length(comparisons) + 1L]] <- row
    }
  }

  list(
    name = spec$name,
    params = list(
      response_column = as.integer(spec$response),
      factor_columns = as.integer(spec$factors),
      requests = lapply(spec$requests, function(request) list(
        margin = as.list(as.integer(request$margin)),
        by = as.list(as.integer(request$by))
      )),
      confidence_level = spec$confidence_level,
      weights = "proportional",
      adjustment = "holm"
    ),
    expected_kind = "multiple_variables",
    input_columns = input_columns,
    response_title = spec$titles[spec$response + 1L],
    n_rows_used = as.integer(length(kept_rows)),
    n_rows_excluded = as.integer(n_rows_excluded),
    residual_df = as.integer(residual_df),
    residual_ms = finite_or_null(residual_ms),
    factors = factors,
    comparisons = comparisons
  )
}

cases <- lapply(case_specs, comparisons_case)
root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
