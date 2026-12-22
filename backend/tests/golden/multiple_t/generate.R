#!/usr/bin/env Rscript
# Generate golden expected values for Slice 12 multiple t tests.
#
# Run from the repository root:
#   Rscript backend/tests/golden/multiple_t/generate.R
#
# Base R only (R 4.6.2): t.test, shapiro.test, p.adjust. Bonferroni and
# Benjamini-Hochberg use p.adjust(); Benjamini-Krieger-Yekutieli (2006) is the
# published two-stage adaptive BH procedure. Its adjusted p-value is defined as
# the smallest q for which the two-stage procedure rejects a comparison, found
# by bisection in [0, 1] with 70 iterations.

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

finite_or_null <- function(v) {
  if (is.null(v) || length(v) == 0 || is.na(v) || !is.finite(v)) return(NULL)
  as.numeric(v)
}

parse_detail <- function(raw) {
  raw <- trimws(as.character(raw))
  empty <- is.na(raw) | raw == ""
  vals <- suppressWarnings(as.numeric(raw))
  valid <- !empty & !is.na(vals) & is.finite(vals)
  status <- ifelse(valid, "numeric", ifelse(empty, "missing", "non_numeric"))
  list(
    x = as.numeric(vals[valid]),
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

empty_test <- function(note) {
  list(
    available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
    estimate = NULL, ci_lower = NULL, ci_upper = NULL, effect_size = NULL,
    note = note
  )
}

compute_t <- function(x, y, test, alternative, confidence_level) {
  if (length(x) < 2 || length(y) < 2) {
    return(empty_test("Requires at least 2 numeric values in each group"))
  }
  var_x <- var(x)
  var_y <- var(y)
  if (var_x == 0 && var_y == 0) {
    return(empty_test("Pooled standard error is zero; the t statistic is undefined"))
  }
  r_alt <- if (alternative == "two-sided") "two.sided" else alternative
  tt <- stats::t.test(x, y, alternative = r_alt, var.equal = test == "student_t",
                      conf.level = confidence_level)
  nx <- length(x); ny <- length(y)
  pooled_var <- ((nx - 1) * var_x + (ny - 1) * var_y) / (nx + ny - 2)
  pooled_sd <- sqrt(pooled_var)
  diff <- mean(x) - mean(y)
  ci <- as.numeric(tt$conf.int)
  list(
    available = TRUE,
    statistic = unname(tt$statistic),
    df = unname(tt$parameter),
    p_value = tt$p.value,
    estimate = diff,
    ci_lower = finite_or_null(ci[1]),
    ci_upper = finite_or_null(ci[2]),
    effect_size = finite_or_null(diff / pooled_sd),
    note = NULL
  )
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
  if (method == "bonferroni") {
    return(stats::p.adjust(p, method = "bonferroni"))
  }
  if (method == "benjamini_hochberg") {
    return(bh_adjust(p))
  }
  if (method == "benjamini_krieger_yekutieli") {
    return(bky_adjust(p))
  }
  stop("unsupported adjustment")
}

base_params <- function(test = "student_t", comparison_mode = "all_pairs",
                        control_group = 0L, alternative = "two-sided",
                        confidence_level = 0.95, alpha = 0.05,
                        adjustment = "benjamini_hochberg") {
  list(test = test, comparison_mode = comparison_mode,
       control_group = as.integer(control_group), alternative = alternative,
       confidence_level = confidence_level, alpha = alpha,
       adjustment = adjustment)
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(col_names, function(name) parse_detail(data[[name]]))
names(parsed) <- col_names

# source_groups: list of list(title = "...", columns = c("ColA", ...))
multiple_case <- function(name, kind, source_groups, params) {
  input_columns <- list()
  groups <- list()
  group_values <- list()
  group_parsed <- list()
  new_idx <- 0L
  for (gi in seq_along(source_groups)) {
    g <- source_groups[[gi]]
    idxs <- integer(0)
    for (col in g$columns) {
      new_idx <- new_idx + 1L
      input_columns[[new_idx]] <- list(
        title = col,
        source_index = as.integer(match(col, col_names) - 1L),
        group = if (kind == "grouped") g$title else NULL
      )
      idxs <- c(idxs, new_idx - 1L)
    }
    groups[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = g$title,
      column_indices = as.list(idxs)
    )
    group_parsed[[gi]] <- parsed[g$columns]
  }

  summaries <- list()
  values <- list()
  for (gi in seq_along(source_groups)) {
    g <- source_groups[[gi]]
    p_list <- group_parsed[[gi]]
    x <- unlist(lapply(p_list, function(p) p$x), use.names = FALSE)
    values[[gi]] <- x
    missing <- sum(vapply(p_list, function(p) p$missing, numeric(1)))
    non_numeric <- sum(vapply(p_list, function(p) p$non_numeric, numeric(1)))
    summaries[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = g$title,
      column_indices = groups[[gi]]$column_indices,
      n = as.integer(length(x)),
      missing = as.integer(missing),
      non_numeric = as.integer(non_numeric),
      mean = finite_or_null(if (length(x) >= 1) mean(x) else NULL),
      sd = finite_or_null(if (length(x) >= 2) sd(x) else NULL),
      median = finite_or_null(if (length(x) >= 1) median(x) else NULL),
      normality = normality_result(x)
    )
  }

  g_count <- length(source_groups)
  pairs <- list()
  if (params$comparison_mode == "all_pairs") {
    if (g_count >= 2) {
      for (i in seq_len(g_count - 1L)) {
        for (j in (i + 1L):g_count) {
          pairs[[length(pairs) + 1L]] <- c(i, j)
        }
      }
    }
  } else {
    ctrl <- params$control_group + 1L
    if (ctrl < 1L || ctrl > g_count) stop("control out of range")
    for (j in seq_len(g_count)) {
      if (j != ctrl) pairs[[length(pairs) + 1L]] <- c(j, ctrl)
    }
  }

  comparisons <- list()
  for (ci in seq_along(pairs)) {
    a <- pairs[[ci]][1]
    b <- pairs[[ci]][2]
    test_result <- compute_t(values[[a]], values[[b]], params$test,
                             params$alternative, params$confidence_level)
    comparisons[[ci]] <- list(
      comparison_index = as.integer(ci - 1L),
      group_a_index = as.integer(a - 1L),
      group_b_index = as.integer(b - 1L),
      group_a_title = source_groups[[a]]$title,
      group_b_title = source_groups[[b]]$title,
      available = test_result$available,
      statistic = test_result$statistic,
      df = test_result$df,
      p_value = test_result$p_value,
      adjusted_p_value = NULL,
      estimate = test_result$estimate,
      ci_lower = test_result$ci_lower,
      ci_upper = test_result$ci_upper,
      effect_size = test_result$effect_size,
      raw_rejected = NULL,
      rejected = NULL,
      note = test_result$note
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
  for (k in seq_along(available_idx)) {
    ci <- available_idx[k]
    comparisons[[ci]]$adjusted_p_value <- adjusted[k]
    comparisons[[ci]]$raw_rejected <- comparisons[[ci]]$p_value <= params$alpha
    comparisons[[ci]]$rejected <- adjusted[k] <= params$alpha
  }
  raw_rejections <- sum(vapply(comparisons, function(c) isTRUE(c$raw_rejected), logical(1)))
  adjusted_rejections <- sum(vapply(comparisons, function(c) isTRUE(c$rejected), logical(1)))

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

column_groups <- function(names) {
  lapply(names, function(name) list(title = name, columns = c(name)))
}

all_column_groups <- column_groups(col_names)

cases <- list(
  multiple_case(
    "all_pairs_student_bh", "column", all_column_groups,
    base_params(test = "student_t", comparison_mode = "all_pairs",
                adjustment = "benjamini_hochberg")
  ),
  multiple_case(
    "all_pairs_welch_bonferroni", "column", all_column_groups,
    base_params(test = "welch_t", comparison_mode = "all_pairs",
                confidence_level = 0.9, alpha = 0.01,
                adjustment = "bonferroni")
  ),
  multiple_case(
    "all_pairs_student_bky", "column", all_column_groups,
    base_params(test = "student_t", comparison_mode = "all_pairs",
                adjustment = "benjamini_krieger_yekutieli")
  ),
  multiple_case(
    "vs_control_0_welch_bh", "column", all_column_groups,
    base_params(test = "welch_t", comparison_mode = "vs_control",
                control_group = 0L, adjustment = "benjamini_hochberg")
  ),
  multiple_case(
    "vs_control_2_student_bonferroni_less", "column", all_column_groups,
    base_params(test = "student_t", comparison_mode = "vs_control",
                control_group = 2L, alternative = "less",
                confidence_level = 0.99, alpha = 0.01,
                adjustment = "bonferroni")
  ),
  multiple_case(
    "vs_control_1_welch_bky_greater", "column", all_column_groups,
    base_params(test = "welch_t", comparison_mode = "vs_control",
                control_group = 1L, alternative = "greater",
                confidence_level = 0.9,
                adjustment = "benjamini_krieger_yekutieli")
  ),
  multiple_case(
    "grouped_all_pairs_student_bh", "grouped",
    list(
      list(title = "Pool A", columns = c("Control", "Low")),
      list(title = "Pool B", columns = c("Mid", "High")),
      list(title = "Pool C", columns = c("Constant"))
    ),
    base_params(test = "student_t", comparison_mode = "all_pairs",
                adjustment = "benjamini_hochberg")
  ),
  multiple_case(
    "grouped_vs_control_welch_bonferroni", "grouped",
    list(
      list(title = "Set A", columns = c("Control", "ControlCopy")),
      list(title = "Set B", columns = c("Low", "Mid")),
      list(title = "Set C", columns = c("High")),
      list(title = "Sparse", columns = c("Single"))
    ),
    base_params(test = "welch_t", comparison_mode = "vs_control",
                control_group = 0L, adjustment = "bonferroni")
  ),
  multiple_case(
    "two_groups_student_bky", "column",
    column_groups(c("Control", "Low")),
    base_params(test = "student_t", comparison_mode = "all_pairs",
                adjustment = "benjamini_krieger_yekutieli")
  ),
  multiple_case(
    "two_groups_constant_unavailable_welch_bh", "column",
    column_groups(c("Constant", "ConstantCopy")),
    base_params(test = "welch_t", comparison_mode = "all_pairs",
                adjustment = "benjamini_hochberg")
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
