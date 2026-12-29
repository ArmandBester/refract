#!/usr/bin/env Rscript
# Generate golden expected values for N-way ANOVA (between-subjects factorial).
#
# Run from the repository root:
#   Rscript backend/tests/golden/n_way_anova/generate.R

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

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
  list(
    values = ifelse(valid, vals, NA_real_),
    status = status,
    missing = as.integer(sum(status == "missing")),
    non_numeric = as.integer(sum(status == "non_numeric"))
  )
}

normality_result <- function(x) {
  n <- length(x)
  if (n < 3) {
    return(list(available = FALSE, statistic = NULL, p_value = NULL,
                note = "Requires at least 3 numeric values"))
  }
  if (sd(x) == 0) {
    return(list(available = FALSE, statistic = NULL, p_value = NULL,
                note = "All values are identical; normality test is not meaningful"))
  }
  st <- tryCatch(shapiro.test(x), error = function(e) NULL)
  if (is.null(st) || !is.finite(st$statistic) || !is.finite(st$p.value)) {
    return(list(available = FALSE, statistic = NULL, p_value = NULL,
                note = "Shapiro-Wilk is not computable"))
  }
  list(available = TRUE, statistic = unname(st$statistic),
       p_value = min(1.0, max(0.0, st$p.value)), note = NULL)
}

bartlett_result <- function(groups_values) {
  if (length(groups_values) < 2) {
    return(list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
                note = "At least two groups are required"))
  }
  counts <- vapply(groups_values, length, integer(1))
  if (any(counts < 2)) {
    return(list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
                note = "Requires at least 2 numeric values in every group"))
  }
  variances <- vapply(groups_values, function(v) var(v), numeric(1))
  if (any(!is.finite(variances) | variances <= 0)) {
    return(list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
                note = "Bartlett's test requires nonzero variance in every group"))
  }
  k <- length(groups_values)
  total <- sum(counts)
  pooled <- sum((counts - 1) * variances) / (total - k)
  if (pooled <= 0 || !is.finite(pooled)) {
    return(list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
                note = "Bartlett's test is not computable for these data"))
  }
  numerator <- (total - k) * log(pooled) - sum((counts - 1) * log(variances))
  correction <- 1.0 + (1.0 / (3.0 * (k - 1))) * (sum(1.0 / (counts - 1)) - 1.0 / (total - k))
  statistic <- numerator / correction
  if (!is.finite(statistic) || correction <= 0) {
    return(list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
                note = "Bartlett's test is not computable for these data"))
  }
  p_value <- pchisq(statistic, k - 1, lower.tail = FALSE)
  list(available = TRUE, statistic = statistic, df = as.integer(k - 1),
       p_value = if (is.finite(p_value)) p_value else NULL, note = NULL)
}

power_of_two_scale <- function(max_abs) {
  if (max_abs <= 0) return(1.0)
  exp <- floor(log2(max_abs)) + 1
  if (exp > 1023) exp <- 1023
  2^exp
}

term_combinations <- function(k) {
  terms <- list()
  for (size in 1:k) {
    terms <- c(terms, combn(1:k, size, simplify = FALSE))
  }
  terms
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
parsed <- lapply(seq_along(names(data)), function(i) parse_column(data[[i]]))

case_specs <- list(
  list(name = "balanced 3-way", source_indices = c(0, 1, 2, 3),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       alpha = 0.05),
  list(name = "unbalanced 3-way A B C", source_indices = c(4, 5, 6, 7),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       alpha = 0.05),
  list(name = "unbalanced 3-way C A B", source_indices = c(4, 5, 6, 7),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(3, 1, 2),
       alpha = 0.05),
  list(name = "empty cell 3-way", source_indices = c(8, 9, 10, 11),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2, 3),
       alpha = 0.05),
  list(name = "missing data 2-way", source_indices = c(12, 13, 14, 15),
       titles = c("Y", "A", "B", "C"), response = 0, factors = c(1, 2),
       alpha = 0.01)
)

nway_case <- function(spec) {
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
    status <- response_parsed$status[row_index]
    if (status != "numeric") next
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
  for (position in seq_len(k)) {
    if (length(level_lists[[position]]) < 2) stop("Factor has fewer than two levels")
  }
  factor_indices <- matrix(0L, nrow = length(kept_rows), ncol = k)
  for (position in seq_len(k)) {
    factor_indices[, position] <- match(factor_value_matrix[, position], level_lists[[position]]) - 1L
  }

  max_abs <- max(abs(response_values))
  scale <- power_of_two_scale(max_abs)
  scaled_values <- response_values / scale
  y <- as.numeric(scaled_values)

  # Base R reference fit: aov(y ~ F1 * F2 * ...) with fixed factor order.
  fit_data <- data.frame(y = y)
  for (position in seq_len(k)) {
    fit_data[[paste0("F", position)]] <- factor(
      factor_indices[, position] + 1L,
      levels = seq_len(length(level_lists[[position]]))
    )
  }
  formula <- as.formula(paste("y ~", paste(paste0("F", seq_len(k)), collapse = " * ")))
  fit <- lm(formula, data = fit_data)
  aov_tab <- anova(fit)

  get_ss <- function(key) {
    if (!(key %in% rownames(aov_tab))) return(0)
    as.numeric(aov_tab[key, "Sum Sq"])
  }
  get_df <- function(key) {
    if (!(key %in% rownames(aov_tab))) return(0)
    as.integer(aov_tab[key, "Df"])
  }

  terms <- term_combinations(k)
  term_ss <- numeric(length(terms))
  term_df <- integer(length(terms))
  for (index in seq_along(terms)) {
    key <- paste0("F", terms[[index]], collapse = ":")
    term_ss[index] <- get_ss(key)
    term_df[index] <- get_df(key)
  }
  ss_resid <- get_ss("Residuals")
  df_resid <- get_df("Residuals")
  ss_total <- sum(term_ss) + ss_resid
  df_total <- length(y) - 1L
  ms_resid <- if (df_resid > 0) ss_resid / df_resid else NULL

  f_and_p <- function(ms, df) {
    if (is.null(ms) || is.null(ms_resid) || ms_resid <= 0 || df <= 0 || df_resid <= 0) {
      return(list(f = NULL, p = NULL))
    }
    f <- ms / ms_resid
    list(f = finite_or_null(f), p = finite_or_null(pf(f, df, df_resid, lower.tail = FALSE)))
  }
  partial_eta <- function(ss, df) {
    if (df <= 0 || df_resid <= 0) return(NULL)
    denom <- ss + ss_resid
    if (denom <= 0) return(NULL)
    finite_or_null(ss / denom)
  }

  effects <- list()
  for (index in seq_along(terms)) {
    term <- terms[[index]]
    ss <- term_ss[index]
    df <- term_df[index]
    ms <- if (df > 0) ss / df else NULL
    fp <- f_and_p(ms, df)
    source <- paste(vapply(term, function(position) spec$titles[spec$factors[position] + 1L], character(1)), collapse = " x ")
    effects[[length(effects) + 1L]] <- list(
      source = source,
      factor_indices = as.list(as.integer(term - 1L)),
      ss = finite_or_null(ss * scale * scale),
      df = as.numeric(df),
      ms = finite_or_null(if (!is.null(ms)) ms * scale * scale else NULL),
      statistic = fp$f,
      p_value = fp$p,
      partial_eta_squared = partial_eta(ss, df)
    )
  }
  effects[[length(effects) + 1L]] <- list(
    source = "Residual",
    factor_indices = list(),
    ss = finite_or_null(ss_resid * scale * scale),
    df = as.numeric(df_resid),
    ms = finite_or_null(if (!is.null(ms_resid)) ms_resid * scale * scale else NULL),
    statistic = NULL,
    p_value = NULL,
    partial_eta_squared = NULL
  )
  effects[[length(effects) + 1L]] <- list(
    source = "Total",
    factor_indices = list(),
    ss = finite_or_null(ss_total * scale * scale),
    df = as.numeric(df_total),
    ms = NULL,
    statistic = NULL,
    p_value = NULL,
    partial_eta_squared = NULL
  )

  factors <- list()
  for (position in seq_len(k)) {
    levels <- level_lists[[position]]
    means <- list()
    for (level_index in seq_along(levels) - 1L) {
      values <- scaled_values[factor_indices[, position] == level_index]
      means[[length(means) + 1L]] <- if (length(values) > 0) finite_or_null(mean(values) * scale) else NULL
    }
    factors[[length(factors) + 1L]] <- list(
      column_index = as.integer(spec$factors[position]),
      column = spec$titles[spec$factors[position] + 1L],
      levels = levels,
      means = means
    )
  }

  keys <- unique(factor_indices)
  if (nrow(keys) > 1) {
    keys <- keys[do.call(order, as.data.frame(keys)), , drop = FALSE]
  } else if (nrow(keys) == 0) {
    keys <- matrix(integer(0), nrow = 0, ncol = k)
  }
  cell_summaries <- list()
  cell_arrays <- list()
  for (key_index in seq_len(nrow(keys))) {
    key <- keys[key_index, ]
    matched <- rep(TRUE, nrow(factor_indices))
    for (position in seq_len(k)) {
      matched <- matched & (factor_indices[, position] == key[position])
    }
    values <- scaled_values[matched]
    n <- length(values)
    level_indices <- as.integer(key)
    level_names <- vapply(seq_len(k), function(position) level_lists[[position]][key[position] + 1L], character(1))
    cell_summaries[[length(cell_summaries) + 1L]] <- list(
      level_indices = level_indices,
      levels = level_names,
      n = as.integer(n),
      mean = finite_or_null(if (n >= 1) mean(values) * scale else NULL),
      sd = finite_or_null(if (n >= 2) sd(values) * scale else NULL)
    )
    cell_arrays[[length(cell_arrays) + 1L]] <- as.numeric(values)
  }

  resid <- as.numeric(residuals(fit))
  if (length(resid) == 0 || any(!is.finite(resid))) resid <- rep(0, length(y))
  residual_normality <- normality_result(resid)
  homogeneity <- bartlett_result(cell_arrays)

  factors_text <- paste(
    vapply(seq_len(k), function(position) {
      paste0(spec$titles[spec$factors[position] + 1L], " (", paste(level_lists[[position]], collapse = ", "), ")")
    }, character(1)),
    collapse = ", "
  )
  parts <- c(paste0(
    k, "-way ANOVA with response ", spec$titles[spec$response + 1L],
    " and factors ", factors_text, "."
  ))
  fmt <- function(x) sprintf("%.6g", x)
  for (effect in effects) {
    if (length(effect$factor_indices) == 0 || is.null(effect$p_value)) next
    decision <- if (effect$p_value <= spec$alpha) "significant" else "not significant"
    parts <- c(parts, paste0(
      effect$source, ": F = ", fmt(effect$statistic), ", p = ", fmt(effect$p_value),
      ", partial eta squared = ", fmt(effect$partial_eta_squared),
      ", ", decision, " at alpha ", fmt(spec$alpha), "."
    ))
  }
  summary_text <- paste(parts, collapse = " ")

  list(
    name = spec$name,
    params = list(
      response_column = as.integer(spec$response),
      factor_columns = as.integer(spec$factors),
      alpha = spec$alpha
    ),
    expected_kind = "multiple_variables",
    input_columns = input_columns,
    response_title = spec$titles[spec$response + 1L],
    n_rows_used = as.integer(length(y)),
    n_rows_excluded = as.integer(n_rows_excluded),
    factors = factors,
    cell_summaries = cell_summaries,
    effects = effects,
    residual_normality = residual_normality,
    homogeneity = homogeneity,
    checks_count = 6L,
    summary = summary_text
  )
}

cases <- lapply(case_specs, nway_case)
root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
