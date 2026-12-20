#!/usr/bin/env Rscript
# Generate golden expected values for the Column ROUT outlier analysis.
#
# Run from the repository root:
#   Rscript backend/tests/golden/rout/generate.R
#
# Base R only (R 4.6.2). Implements Motulsky & Brown (2006) for a constant
# model (K = 1): adaptive Lorentzian fit using stats::optimize for the robust
# center and the 68.27 percentile with proportional interpolation for RSDR,
# followed by the Benjamini-Hochberg outlier test on the largest 30% of
# absolute residuals. Formulas and references are in docs/stats/rout.md.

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

num_or_null <- function(v) {
  if (is.null(v) || length(v) == 0 || is.na(v) || !is.finite(v)) return(NULL)
  as.numeric(v)
}

parse_column <- function(raw) {
  raw <- trimws(as.character(raw))
  values <- numeric(0)
  row_indices <- integer(0)
  missing <- 0L
  non_numeric <- 0L
  for (i in seq_along(raw)) {
    cell <- raw[i]
    if (is.na(cell) || cell == "") {
      missing <- missing + 1L
      next
    }
    parsed <- suppressWarnings(as.numeric(cell))
    if (is.na(parsed) || !is.finite(parsed)) {
      non_numeric <- non_numeric + 1L
      next
    }
    values <- c(values, parsed)
    row_indices <- c(row_indices, as.integer(i - 1L))
  }
  list(values = values, row_indices = row_indices, missing = missing,
       non_numeric = non_numeric)
}

rsdr_value <- function(residuals, n) {
  as.numeric(quantile(abs(residuals), 0.6827, type = 7, names = FALSE)) *
    n / (n - 1)
}

robust_fit <- function(x, tol = 1e-12, max_iter = 200) {
  n <- length(x)
  center <- median(x)
  rsdr <- rsdr_value(x - center, n)
  for (i in seq_len(max_iter)) {
    if (!is.finite(rsdr) || rsdr <= 0) break
    merit <- function(location) sum(log1p(((x - location) / rsdr)^2))
    new_center <- stats::optimize(
      merit, interval = range(x), tol = 1e-12
    )$minimum
    new_rsdr <- rsdr_value(x - new_center, n)
    converged <- abs(new_center - center) < tol &&
      abs(new_rsdr - rsdr) < tol
    center <- new_center
    rsdr <- new_rsdr
    if (converged) break
  }
  list(center = center, rsdr = rsdr)
}

unavailable_column <- function(index, title, parsed, q, note) {
  list(
    column_index = as.integer(index),
    title = title,
    n = as.integer(length(parsed$values)),
    missing = parsed$missing,
    non_numeric = parsed$non_numeric,
    available = FALSE,
    q = q,
    robust_center = NULL,
    rsdr = NULL,
    df = NULL,
    points = list(),
    outlier_count = 0L,
    trimmed_n = 0L,
    trimmed_mean = NULL,
    trimmed_sd = NULL,
    trimmed_sem = NULL,
    note = note,
    notes = list()
  )
}

analyze_column <- function(index, title, parsed, q) {
  x <- parsed$values
  n <- length(x)
  if (n < 3) {
    return(unavailable_column(index, title, parsed, q,
                              "Requires at least 3 numeric values"))
  }
  if (min(x) == max(x)) {
    return(unavailable_column(index, title, parsed, q,
                              "All values are identical; ROUT is undefined"))
  }
  fit <- robust_fit(x)
  if (!is.finite(fit$center) || !is.finite(fit$rsdr) || fit$rsdr <= 0) {
    return(unavailable_column(index, title, parsed, q,
                              "Robust spread could not be computed for these data"))
  }
  center <- fit$center
  rsdr <- fit$rsdr
  residuals <- x - center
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
  df <- n - 1L
  for (rank in start_rank:n) {
    pos <- order_abs[rank]
    threshold <- q * (n - (rank - 1)) / n
    ratio <- absolute[pos] / rsdr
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

  points <- lapply(seq_len(n), function(pos) {
    list(
      row_index = parsed$row_indices[pos],
      value = x[pos],
      residual = residuals[pos],
      tested = tested[pos],
      t_ratio = num_or_null(t_ratio[pos]),
      p_value = num_or_null(p_values[pos]),
      threshold = num_or_null(thresholds[pos]),
      is_outlier = flags[pos]
    )
  })

  kept <- x[!flags]
  trimmed_n <- length(kept)
  trimmed_mean <- if (trimmed_n > 0) mean(kept) else NULL
  trimmed_sd <- if (trimmed_n >= 2) sd(kept) else NULL
  trimmed_sem <- if (trimmed_n >= 2) sd(kept) / sqrt(trimmed_n) else NULL
  list(
    column_index = as.integer(index),
    title = title,
    n = as.integer(n),
    missing = parsed$missing,
    non_numeric = parsed$non_numeric,
    available = TRUE,
    q = q,
    robust_center = center,
    rsdr = rsdr,
    df = as.integer(df),
    points = points,
    outlier_count = as.integer(sum(flags)),
    trimmed_n = as.integer(trimmed_n),
    trimmed_mean = num_or_null(trimmed_mean),
    trimmed_sd = num_or_null(trimmed_sd),
    trimmed_sem = num_or_null(trimmed_sem),
    note = NULL,
    notes = list()
  )
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
titles <- names(data)
parsed_columns <- lapply(titles, function(title) parse_column(data[[title]]))

cases <- lapply(c(0.01, 0.05, 0.1), function(q) {
  columns <- lapply(seq_along(titles), function(index) {
    analyze_column(index - 1L, titles[index], parsed_columns[[index]], q)
  })
  list(params = list(q = q), columns = columns)
})

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
