#!/usr/bin/env Rscript
# Generate golden expected values for Slice 11 two-group comparisons.
#
# Run from the repository root:
#   Rscript backend/tests/golden/two_group/generate.R
#
# Base R only (R 4.6.2): t.test, wilcox.test, ks.test, shapiro.test. The
# Wilcoxon paired path follows the same R-compatible helper as the one-sample
# fixture. Mann-Whitney uses R's exact conditional distribution with ties for
# p-values; where ties are present its confidence interval is the R normal
# approximation (exact = FALSE, correct as requested, tol.root = 1e-12), which
# is documented in docs/stats/two-group.md. Kolmogorov-Smirnov uses exact R
# p-values only when there are no ties and n_a * n_b < 10000, and otherwise
# uses R's asymptotic p-value (exact = FALSE).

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
  numeric_vec <- rep(NA_real_, length(raw))
  numeric_vec[valid] <- vals[valid]
  list(
    numeric = numeric_vec,
    x = as.numeric(vals[valid]),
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

group_result <- function(title, indices, parsed_list, values) {
  list(
    title = title,
    column_indices = as.list(as.integer(indices)),
    n = as.integer(length(values)),
    missing = as.integer(sum(vapply(parsed_list, function(p) p$missing, numeric(1)))),
    non_numeric = as.integer(sum(vapply(parsed_list, function(p) p$non_numeric, numeric(1)))),
    mean = finite_or_null(if (length(values) >= 1) mean(values) else NULL),
    sd = finite_or_null(if (length(values) >= 2) sd(values) else NULL),
    median = finite_or_null(if (length(values) >= 1) median(values) else NULL),
    normality = normality_result(values)
  )
}

empty_test <- function(note) {
  list(
    available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
    estimate = NULL, ci_lower = NULL, ci_upper = NULL, ci_method = NULL,
    achieved_confidence_level = NULL, effect_size = NULL, method = NULL,
    z = NULL, zeros = 0L, ties = FALSE, n_used = NULL, note = note
  )
}

compute_unpaired_t <- function(x, y, test, alternative, confidence_level) {
  if (length(x) < 2 || length(y) < 2) {
    return(empty_test("Requires at least 2 numeric values in each group"))
  }
  if (sd(x) == 0 && sd(y) == 0) {
    return(empty_test("Pooled standard error is zero; the t statistic is undefined"))
  }
  r_alt <- if (alternative == "two-sided") "two.sided" else alternative
  var_equal <- test == "student_t"
  tt <- stats::t.test(x, y, alternative = r_alt, var.equal = var_equal,
                      conf.level = confidence_level)
  nx <- length(x); ny <- length(y)
  pooled_var <- ((nx - 1) * var(x) + (ny - 1) * var(y)) / (nx + ny - 2)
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
    ci_method = NULL,
    achieved_confidence_level = confidence_level,
    effect_size = num_or_null(diff / pooled_sd),
    method = NULL,
    z = NULL,
    zeros = 0L,
    ties = FALSE,
    n_used = NULL,
    note = NULL
  )
}

compute_paired_t <- function(x, y, alternative, confidence_level) {
  n <- length(x)
  if (n < 2) {
    return(empty_test("Requires at least 2 complete pairs"))
  }
  differences <- x - y
  if (sd(differences) == 0) {
    return(empty_test("All paired differences are identical; the t statistic is undefined"))
  }
  r_alt <- if (alternative == "two-sided") "two.sided" else alternative
  tt <- stats::t.test(x, y, paired = TRUE, alternative = r_alt,
                      conf.level = confidence_level)
  diff <- mean(differences)
  ci <- as.numeric(tt$conf.int)
  list(
    available = TRUE,
    statistic = unname(tt$statistic),
    df = unname(tt$parameter),
    p_value = tt$p.value,
    estimate = diff,
    ci_lower = finite_or_null(ci[1]),
    ci_upper = finite_or_null(ci[2]),
    ci_method = NULL,
    achieved_confidence_level = confidence_level,
    effect_size = num_or_null(diff / sd(differences)),
    method = NULL,
    z = NULL,
    zeros = 0L,
    ties = FALSE,
    n_used = NULL,
    note = NULL
  )
}

wilcoxon_z <- function(x, mu, alternative, continuity_correction) {
  differences <- x - mu
  differences <- differences[differences != 0]
  n <- length(differences)
  if (n == 0) return(NULL)
  ranks <- rank(abs(differences))
  statistic <- sum(ranks[differences > 0])
  mean_value <- n * (n + 1) / 4
  variance <- n * (n + 1) * (2 * n + 1) / 24
  tie_counts <- as.numeric(table(ranks))
  variance <- variance - sum(tie_counts^3 - tie_counts) / 48
  if (variance <= 0) return(NULL)
  difference <- statistic - mean_value
  correction <- 0
  if (continuity_correction) {
    if (alternative == "two-sided") {
      correction <- if (difference == 0) 0 else if (difference > 0) 0.5 else -0.5
    } else if (alternative == "greater") {
      correction <- 0.5
    } else {
      correction <- -0.5
    }
  }
  (difference - correction) / sqrt(variance)
}

ci_bounds <- function(conf_int) {
  values <- as.numeric(conf_int)
  list(lower = finite_or_null(values[1]), upper = finite_or_null(values[2]))
}

compute_paired_wilcoxon <- function(differences, alternative, confidence_level,
                                    continuity_correction) {
  x <- differences
  mu <- 0
  n <- length(x)
  if (n == 0) return(empty_test("No complete pairs"))
  zeros <- sum(x == 0)
  nonzero <- x[x != 0]
  n_used <- length(nonzero)
  ranks_all <- rank(abs(x))
  ranks_nonzero <- if (n_used > 0) rank(abs(nonzero)) else numeric(0)
  has_ties_all <- length(ranks_all) != length(unique(ranks_all))
  has_ties_nonzero <- length(ranks_nonzero) != length(unique(ranks_nonzero))
  total_rank <- n_used * (n_used + 1) / 2
  effect_size <- if (total_rank > 0) {
    positive_rank <- sum(ranks_nonzero[nonzero > 0])
    (2 * positive_rank - total_rank) / total_rank
  } else {
    NULL
  }
  z_value <- NULL
  r_alt <- if (alternative == "two-sided") "two.sided" else alternative
  if (n < 50) {
    method <- "exact"
    ties <- has_ties_all
    wt <- wilcox.test(x, mu = mu, alternative = r_alt, exact = TRUE, conf.int = FALSE)
    statistic <- unname(wt$statistic)
    p_value <- wt$p.value
    if (zeros == 0 && !ties) {
      ci_method <- "exact"
      wc <- wilcox.test(x, mu = mu, alternative = r_alt, exact = TRUE,
                        conf.int = TRUE, conf.level = confidence_level)
    } else {
      ci_method <- "normal_approximation"
      wc <- wilcox.test(x, mu = mu, alternative = r_alt, exact = FALSE,
                        correct = continuity_correction, conf.int = TRUE,
                        conf.level = confidence_level, tol.root = 1e-12)
    }
  } else {
    method <- "normal_approximation"
    ties <- has_ties_nonzero
    wc <- wilcox.test(x, mu = mu, alternative = r_alt, exact = FALSE,
                      correct = continuity_correction, conf.int = TRUE,
                      conf.level = confidence_level, tol.root = 1e-12)
    statistic <- unname(wc$statistic)
    p_value <- wc$p.value
    ci_method <- "normal_approximation"
    z_value <- wilcoxon_z(x, mu, alternative, continuity_correction)
  }
  bounds <- ci_bounds(wc$conf.int)
  achieved <- attr(wc$conf.int, "conf.level")
  if (!is.null(achieved) && (length(achieved) == 0 || !is.finite(achieved))) achieved <- NULL
  walsh <- outer(x, x, "+")
  estimate <- if (n <= 2000) median(sort(walsh[upper.tri(walsh, diag = TRUE)]) / 2) else NULL
  list(
    available = TRUE,
    statistic = statistic,
    df = NULL,
    p_value = min(1, max(0, p_value)),
    estimate = finite_or_null(estimate),
    ci_lower = bounds$lower,
    ci_upper = bounds$upper,
    ci_method = ci_method,
    achieved_confidence_level = finite_or_null(achieved),
    effect_size = finite_or_null(effect_size),
    method = method,
    z = finite_or_null(z_value),
    zeros = as.integer(zeros),
    ties = ties,
    n_used = as.integer(n_used),
    note = NULL
  )
}

compute_mann_whitney <- function(x, y, alternative, confidence_level,
                                 continuity_correction) {
  nx <- length(x); ny <- length(y)
  if (nx < 1 || ny < 1) {
    return(empty_test("Requires at least 1 numeric value in each group"))
  }
  pooled <- c(x, y)
  ties <- length(unique(pooled)) < length(pooled)
  exact <- (nx < 50) && (ny < 50)
  r_alt <- if (alternative == "two-sided") "two.sided" else alternative
  wt <- wilcox.test(x, y, alternative = r_alt, exact = exact,
                    correct = continuity_correction, conf.int = FALSE)
  statistic <- unname(wt$statistic)
  p_value <- wt$p.value
  method <- if (exact) "exact" else "normal_approximation"
  ci_method <- if (exact && !ties) "exact" else "normal_approximation"
  if (ci_method == "exact") {
    wc <- wilcox.test(x, y, alternative = r_alt, exact = TRUE,
                      conf.int = TRUE, conf.level = confidence_level)
  } else {
    wc <- wilcox.test(x, y, alternative = r_alt, exact = FALSE,
                      correct = continuity_correction, conf.int = TRUE,
                      conf.level = confidence_level, tol.root = 1e-12)
  }
  bounds <- ci_bounds(wc$conf.int)
  achieved <- if (ci_method == "exact") attr(wc$conf.int, "conf.level") else confidence_level
  if (!is.null(achieved) && (length(achieved) == 0 || !is.finite(achieved))) achieved <- NULL
  diffs <- sort(as.numeric(outer(x, y, "-")))
  estimate <- median(diffs)
  effect <- (2 * statistic - nx * ny) / (nx * ny)
  z_value <- NULL
  if (!exact) {
    ranks <- rank(pooled)
    mean_value <- nx * ny / 2
    tie_counts <- as.numeric(table(ranks))
    sigma <- sqrt((nx * ny / 12) * ((nx + ny + 1) -
      sum(tie_counts^3 - tie_counts) / ((nx + ny) * (nx + ny - 1))))
    dz <- statistic - mean_value
    correction <- 0
    if (continuity_correction) {
      if (alternative == "two-sided") {
        correction <- if (dz == 0) 0 else if (dz > 0) 0.5 else -0.5
      } else if (alternative == "greater") {
        correction <- 0.5
      } else {
        correction <- -0.5
      }
    }
    z_value <- (dz - correction) / sigma
  }
  list(
    available = TRUE,
    statistic = statistic,
    df = NULL,
    p_value = min(1, max(0, p_value)),
    estimate = finite_or_null(estimate),
    ci_lower = bounds$lower,
    ci_upper = bounds$upper,
    ci_method = ci_method,
    achieved_confidence_level = finite_or_null(achieved),
    effect_size = finite_or_null(effect),
    method = method,
    z = finite_or_null(z_value),
    zeros = 0L,
    ties = ties,
    n_used = as.integer(nx + ny),
    note = NULL
  )
}

compute_ks <- function(x, y, alternative, confidence_level) {
  nx <- length(x); ny <- length(y)
  if (nx < 1 || ny < 1) {
    return(empty_test("Requires at least 1 numeric value in each group"))
  }
  pooled <- c(x, y)
  ties <- length(unique(pooled)) < length(pooled)
  exact <- !ties && (nx * ny < 10000)
  r_alt <- if (alternative == "two-sided") "two.sided" else alternative
  kt <- suppressWarnings(ks.test(x, y, alternative = r_alt, exact = exact))
  stat <- unname(kt$statistic)
  if (stat == 0) stat <- 0
  list(
    available = TRUE,
    statistic = stat,
    df = NULL,
    p_value = kt$p.value,
    estimate = NULL,
    ci_lower = NULL,
    ci_upper = NULL,
    ci_method = NULL,
    achieved_confidence_level = NULL,
    effect_size = NULL,
    method = if (exact) "exact" else "asymptotic",
    z = NULL,
    zeros = 0L,
    ties = ties,
    n_used = as.integer(nx + ny),
    note = NULL
  )
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(col_names, function(name) parse_detail(data[[name]]))
names(parsed) <- col_names

unpaired_case <- function(name, group_a_names, group_b_names, params, kind = "column",
                          title_a = NULL, title_b = NULL,
                          indices_a = NULL, indices_b = NULL) {
  parsed_a <- parsed[group_a_names]
  parsed_b <- parsed[group_b_names]
  x <- unlist(lapply(parsed_a, function(p) p$x), use.names = FALSE)
  y <- unlist(lapply(parsed_b, function(p) p$x), use.names = FALSE)
  if (is.null(title_a)) title_a <- if (length(group_a_names) == 1) group_a_names[1] else "Group A"
  if (is.null(title_b)) title_b <- if (length(group_b_names) == 1) group_b_names[1] else "Group B"
  if (is.null(indices_a)) indices_a <- match(group_a_names, col_names) - 1L
  if (is.null(indices_b)) indices_b <- match(group_b_names, col_names) - 1L
  ga <- group_result(title_a, indices_a, parsed_a, x)
  gb <- group_result(title_b, indices_b, parsed_b, y)
  test_name <- params$test
  test_result <- if (test_name %in% c("student_t", "welch_t")) {
    compute_unpaired_t(x, y, test_name, params$alternative, params$confidence_level)
  } else if (test_name == "mann_whitney") {
    compute_mann_whitney(x, y, params$alternative, params$confidence_level,
                         params$continuity_correction)
  } else if (test_name == "ks") {
    compute_ks(x, y, params$alternative, params$confidence_level)
  } else {
    stop("unsupported unpaired test")
  }
  list(name = name, params = params, group_a = ga, group_b = gb,
       paired = NULL, test = test_result, expected_kind = kind)
}

paired_case <- function(name, col_a, col_b, params) {
  pa <- parsed[[col_a]]; pb <- parsed[[col_b]]
  ia <- match(col_a, col_names) - 1L
  ib <- match(col_b, col_names) - 1L
  valid <- !is.na(pa$numeric) & !is.na(pb$numeric)
  excluded <- !valid
  x <- pa$numeric[valid]
  y <- pb$numeric[valid]
  ga <- group_result(col_a, ia, list(pa), x)
  gb <- group_result(col_b, ib, list(pb), y)
  excluded_missing <- sum(excluded & ((pa$status == "missing") + (pb$status == "missing") > 0))
  # Count missing cells, not rows, on excluded rows.
  excluded_missing_cells <- sum((excluded & pa$status == "missing") + (excluded & pb$status == "missing"))
  excluded_non_numeric_cells <- sum((excluded & pa$status == "non_numeric") + (excluded & pb$status == "non_numeric"))
  differences <- x - y
  paired <- list(
    total_rows = as.integer(length(pa$numeric)),
    pairs_used = as.integer(length(x)),
    excluded_rows = as.integer(sum(excluded)),
    excluded_missing_cells = as.integer(excluded_missing_cells),
    excluded_non_numeric_cells = as.integer(excluded_non_numeric_cells),
    mean_difference = finite_or_null(if (length(differences) >= 1) mean(differences) else NULL),
    sd_difference = finite_or_null(if (length(differences) >= 2) sd(differences) else NULL),
    median_difference = finite_or_null(if (length(differences) >= 1) median(differences) else NULL),
    normality = normality_result(differences)
  )
  test_result <- if (params$test == "paired_t") {
    compute_paired_t(x, y, params$alternative, params$confidence_level)
  } else if (params$test == "wilcoxon") {
    compute_paired_wilcoxon(differences, params$alternative, params$confidence_level,
                            params$continuity_correction)
  } else {
    stop("unsupported paired test")
  }
  list(name = name, params = params, group_a = ga, group_b = gb,
       paired = paired, test = test_result, expected_kind = "column")
}

base_params <- function(test, group_a = 0L, group_b = 1L, alternative = "two-sided",
                        confidence_level = 0.95, alpha = 0.05,
                        continuity_correction = TRUE) {
  list(test = test, group_a = as.integer(group_a), group_b = as.integer(group_b),
       alternative = alternative, confidence_level = confidence_level,
       alpha = alpha, continuity_correction = continuity_correction)
}

idx <- function(name) match(name, col_names) - 1L

cases <- list(
  unpaired_case("student_t_two_sided_normal", "NormalA", "NormalB",
                base_params("student_t", idx("NormalA"), idx("NormalB"))),
  unpaired_case("welch_t_two_sided_wide", "WideA", "WideB",
                base_params("welch_t", idx("WideA"), idx("WideB"),
                            confidence_level = 0.9, alpha = 0.01)),
  unpaired_case("student_t_greater_tied", "TiedA", "TiedB",
                base_params("student_t", idx("TiedA"), idx("TiedB"),
                            alternative = "greater", confidence_level = 0.9)),
  unpaired_case("student_t_less_normal", "NormalA", "NormalB",
                base_params("student_t", idx("NormalA"), idx("NormalB"),
                            alternative = "less", confidence_level = 0.99)),
  unpaired_case("student_t_constant_unavailable", "ConstantA", "ConstantB",
                base_params("student_t", idx("ConstantA"), idx("ConstantB"))),
  unpaired_case("welch_t_less_constants_unavailable", "ConstantA", "ConstantB",
                base_params("welch_t", idx("ConstantA"), idx("ConstantB"),
                            alternative = "less")),
  paired_case("paired_t_two_sided_paired", "PairedA", "PairedB",
              base_params("paired_t", idx("PairedA"), idx("PairedB"))),
  paired_case("paired_t_greater_wide", "WideA", "WideB",
              base_params("paired_t", idx("WideA"), idx("WideB"),
                          alternative = "greater", confidence_level = 0.9)),
  unpaired_case("mann_whitney_exact_two_sided_normal", "NormalA", "NormalB",
                base_params("mann_whitney", idx("NormalA"), idx("NormalB"))),
  unpaired_case("mann_whitney_exact_two_sided_ties", "TiedA", "TiedB",
                base_params("mann_whitney", idx("TiedA"), idx("TiedB"))),
  unpaired_case("mann_whitney_exact_less_ties_no_cc", "TiedA", "TiedB",
                base_params("mann_whitney", idx("TiedA"), idx("TiedB"),
                            alternative = "less", confidence_level = 0.9,
                            alpha = 0.01, continuity_correction = FALSE)),
  unpaired_case("mann_whitney_exact_two_sided_no_ties_wide", "WideA", "WideB",
                base_params("mann_whitney", idx("WideA"), idx("WideB"))),
  unpaired_case("mann_whitney_exact_greater_no_ties_wide", "WideA", "WideB",
                base_params("mann_whitney", idx("WideA"), idx("WideB"),
                            alternative = "greater", confidence_level = 0.9)),
  unpaired_case("mann_whitney_normal_two_sided_large", "LargeA", "LargeB",
                base_params("mann_whitney", idx("LargeA"), idx("LargeB"))),
  unpaired_case("mann_whitney_normal_greater_large_no_cc", "LargeA", "LargeB",
                base_params("mann_whitney", idx("LargeA"), idx("LargeB"),
                            alternative = "greater", confidence_level = 0.9,
                            continuity_correction = FALSE)),
  paired_case("wilcoxon_paired_exact_two_sided_wide", "WideA", "WideB",
              base_params("wilcoxon", idx("WideA"), idx("WideB"))),
  paired_case("wilcoxon_paired_exact_two_sided_ties", "PairedA", "PairedB",
              base_params("wilcoxon", idx("PairedA"), idx("PairedB"))),
  paired_case("wilcoxon_paired_exact_greater_wide", "WideA", "WideB",
              base_params("wilcoxon", idx("WideA"), idx("WideB"),
                          alternative = "greater", confidence_level = 0.9)),
  paired_case("wilcoxon_paired_less_large_no_cc", "LargePairedA", "LargePairedB",
              base_params("wilcoxon", idx("LargePairedA"), idx("LargePairedB"),
                          alternative = "less", confidence_level = 0.99,
                          alpha = 0.01, continuity_correction = FALSE)),
  unpaired_case("ks_exact_two_sided_no_ties_wide", "WideA", "WideB",
                base_params("ks", idx("WideA"), idx("WideB"))),
  unpaired_case("ks_exact_greater_no_ties_wide", "WideA", "WideB",
                base_params("ks", idx("WideA"), idx("WideB"),
                            alternative = "greater", confidence_level = 0.9)),
  unpaired_case("ks_asymptotic_ties_two_sided_normal", "NormalA", "NormalB",
                base_params("ks", idx("NormalA"), idx("NormalB"))),
  unpaired_case("ks_asymptotic_ties_greater_normal", "NormalA", "NormalB",
                base_params("ks", idx("NormalA"), idx("NormalB"),
                            alternative = "greater", confidence_level = 0.9)),
  unpaired_case("ks_asymptotic_ties_less_normal", "NormalA", "NormalB",
                base_params("ks", idx("NormalA"), idx("NormalB"),
                            alternative = "less", confidence_level = 0.99)),
  unpaired_case("ks_asymptotic_ties_tied", "TiedA", "TiedB",
                base_params("ks", idx("TiedA"), idx("TiedB"))),
  unpaired_case("ks_asymptotic_large", "KSA", "KSB",
                base_params("ks", idx("KSA"), idx("KSB"))),
  unpaired_case("ks_asymptotic_constant", "ConstantA", "ConstantB",
                base_params("ks", idx("ConstantA"), idx("ConstantB"))),
  unpaired_case("grouped_pooled_student_t",
                c("NormalA", "TiedA"), c("NormalB", "TiedB"),
                base_params("student_t", 0L, 1L),
                kind = "grouped", title_a = "Pool A", title_b = "Pool B",
                indices_a = c(0L, 2L), indices_b = c(1L, 3L))
)

# Keep expected_kind out of JSON? Include it for the Python grouped test.
root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
