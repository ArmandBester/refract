#!/usr/bin/env Rscript
# Generate golden expected values for repeated-measures pairwise post-hoc tests.
#
# Run from the repository root:
#   Rscript backend/tests/golden/repeated_measures_posthoc/generate.R
#
# Base R only (R 4.6.2): t.test(..., paired = TRUE), shapiro.test, p.adjust.
# Benjamini-Krieger-Yekutieli (2006) uses the published two-stage adaptive BH
# procedure, with its adjusted p-value found by bisection.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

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
  list(available = TRUE, statistic = unname(st$statistic), p_value = st$p.value,
       note = NULL)
}

bh_adjust <- function(p) {
  if (length(p) == 0) return(numeric(0))
  stats::p.adjust(p, method = "BH")
}

bky_mask_from_bh <- function(bh, q) {
  m <- length(bh)
  q1 <- q / (1 + q)
  r1 <- sum(bh <= q1)
  m0 <- max(1, m - r1)
  q2 <- q1 * m / m0
  bh <= q2
}

bky_adjust <- function(p) {
  m <- length(p)
  if (m == 0) return(numeric(0))
  bh <- bh_adjust(p)
  out <- numeric(m)
  at_zero <- bky_mask_from_bh(bh, 0)
  at_one <- bky_mask_from_bh(bh, 1)
  for (i in seq_len(m)) {
    if (at_zero[i]) {
      out[i] <- 0
      next
    }
    if (!at_one[i]) {
      out[i] <- 1
      next
    }
    lo <- 0
    hi <- 1
    for (iter in 1:70) {
      mid <- (lo + hi) / 2
      if (bky_mask_from_bh(bh, mid)[i]) hi <- mid else lo <- mid
    }
    out[i] <- hi
  }
  out
}

adjust_p <- function(p, method) {
  if (length(p) == 0) return(numeric(0))
  if (method == "bonferroni") return(stats::p.adjust(p, method = "bonferroni"))
  if (method == "holm") return(stats::p.adjust(p, method = "holm"))
  if (method == "benjamini_hochberg") return(bh_adjust(p))
  if (method == "benjamini_krieger_yekutieli") return(bky_adjust(p))
  stop("unsupported adjustment")
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(col_names, function(name) parse_column(data[[name]]))
names(parsed) <- col_names

posthoc_case <- function(name, kind, columns, params) {
  # columns: vector of column names to use as conditions
  input_columns <- list()
  groups <- list()
  for (gi in seq_along(columns)) {
    col <- columns[gi]
    input_columns[[gi]] <- list(
      title = col,
      source_index = as.integer(match(col, col_names) - 1L),
      group = NULL
    )
    groups[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = col,
      column_index = as.integer(gi - 1L)
    )
  }

  parsed_cols <- lapply(columns, function(col) parsed[[col]])
  n_rows <- nrow(data)

  summaries <- list()
  for (gi in seq_along(columns)) {
    pc <- parsed_cols[[gi]]
    x <- pc$values[!is.na(pc$values)]
    summaries[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = columns[gi],
      column_index = as.integer(gi - 1L),
      n = as.integer(length(x)),
      missing = pc$missing,
      non_numeric = pc$non_numeric,
      mean = finite_or_null(if (length(x) >= 1) mean(x) else NULL),
      sd = finite_or_null(if (length(x) >= 2) sd(x) else NULL),
      median = finite_or_null(if (length(x) >= 1) median(x) else NULL),
      normality = normality_result(x)
    )
  }

  # paired comparisons
  pairs <- list()
  if (length(columns) >= 2) {
    for (i in seq_len(length(columns) - 1L)) {
      for (j in (i + 1L):length(columns)) {
        pairs[[length(pairs) + 1L]] <- c(i, j)
      }
    }
  }

  comparisons <- list()
  for (ci in seq_along(pairs)) {
    i <- pairs[[ci]][1]
    j <- pairs[[ci]][2]
    xi <- parsed_cols[[i]]$values
    xj <- parsed_cols[[j]]$values
    keep <- !is.na(xi) & !is.na(xj)
    x <- xi[keep]
    y <- xj[keep]
    n_pairs <- length(x)

    if (n_pairs < 2) {
      comparisons[[ci]] <- list(
        comparison_index = as.integer(ci - 1L),
        group_a_index = as.integer(i - 1L),
        group_b_index = as.integer(j - 1L),
        group_a_title = columns[i],
        group_b_title = columns[j],
        available = FALSE,
        n_pairs = as.integer(n_pairs),
        mean_difference = NULL,
        ci_lower = NULL,
        ci_upper = NULL,
        statistic = NULL,
        df = NULL,
        p_value = NULL,
        p_adjusted = NULL,
        raw_rejected = NULL,
        rejected = NULL,
        effect_size = NULL,
        note = "Requires at least 2 complete pairs"
      )
      next
    }

    r_alt <- if (params$alternative == "two-sided") "two.sided" else params$alternative
    tt <- t.test(x, y, paired = TRUE, alternative = r_alt, conf.level = params$confidence_level)
    diffs <- x - y
    mean_diff <- mean(diffs)
    sd_diff <- sd(diffs)
    conf_int <- as.numeric(tt$conf.int)
    comparisons[[ci]] <- list(
      comparison_index = as.integer(ci - 1L),
      group_a_index = as.integer(i - 1L),
      group_b_index = as.integer(j - 1L),
      group_a_title = columns[i],
      group_b_title = columns[j],
      available = TRUE,
      n_pairs = as.integer(n_pairs),
      mean_difference = finite_or_null(mean_diff),
      ci_lower = finite_or_null(conf_int[1]),
      ci_upper = finite_or_null(conf_int[2]),
      statistic = finite_or_null(unname(tt$statistic)),
      df = finite_or_null(unname(tt$parameter)),
      p_value = tt$p.value,
      p_adjusted = NULL,
      raw_rejected = NULL,
      rejected = NULL,
      effect_size = finite_or_null(mean_diff / sd_diff),
      note = NULL
    )
  }

  available_idx <- integer(0)
  p_values <- numeric(0)
  for (ci in seq_along(comparisons)) {
    if (isTRUE(comparisons[[ci]]$available) && !is.null(comparisons[[ci]]$p_value)) {
      available_idx <- c(available_idx, ci)
      p_values <- c(p_values, comparisons[[ci]]$p_value)
    }
  }
  adjusted <- adjust_p(p_values, params$adjustment)
  raw_rejections <- 0L
  adjusted_rejections <- 0L
  for (k in seq_along(available_idx)) {
    ci <- available_idx[k]
    comparisons[[ci]]$p_adjusted <- adjusted[k]
    comparisons[[ci]]$raw_rejected <- comparisons[[ci]]$p_value <= params$alpha
    comparisons[[ci]]$rejected <- adjusted[k] <= params$alpha
    if (isTRUE(comparisons[[ci]]$raw_rejected)) raw_rejections <- raw_rejections + 1L
    if (isTRUE(comparisons[[ci]]$rejected)) adjusted_rejections <- adjusted_rejections + 1L
  }

  list(
    name = name,
    expected_kind = kind,
    params = params,
    input_columns = input_columns,
    groups = groups,
    group_summaries = summaries,
    comparisons = comparisons,
    adjustment = list(
      method = params$adjustment,
      total_comparisons = as.integer(length(comparisons)),
      family_size = as.integer(length(available_idx)),
      raw_rejections = as.integer(raw_rejections),
      adjusted_rejections = as.integer(adjusted_rejections)
    )
  )
}

base_params <- function(alternative = "two-sided", confidence_level = 0.95,
                        alpha = 0.05, adjustment = "holm") {
  list(alternative = alternative, confidence_level = confidence_level,
       alpha = alpha, adjustment = adjustment)
}

cases <- list(
  posthoc_case("three_conditions_holm", "grouped", c("T1", "T2", "T3"),
               base_params()),
  posthoc_case("four_conditions_bonferroni", "grouped", c("T1", "T2", "T3", "T4"),
               base_params(confidence_level = 0.99, alpha = 0.01, adjustment = "bonferroni")),
  posthoc_case("two_conditions_bh", "grouped", c("T1", "T2"),
               base_params(alternative = "two-sided", adjustment = "benjamini_hochberg")),
  posthoc_case("missing_mixed_bh", "grouped", c("M1", "M2", "M3"),
               base_params(adjustment = "benjamini_hochberg")),
  posthoc_case("greater_bky", "grouped", c("G1", "G2", "G3"),
               base_params(alternative = "greater", adjustment = "benjamini_krieger_yekutieli"))
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
