#!/usr/bin/env Rscript
# Generate golden expected values for Slice 19 Tamhane T2 post-hoc comparisons.
#
# Run from the repository root:
#   Rscript backend/tests/golden/tamhane_t2/generate.R
#
# Base R only (R 4.6.2). Tamhane T2 is computed directly from its published
# formula (Tamhane, 1979) and matches CRAN PMCMRplus 1.9.12
# tamhaneT2Test(welch = TRUE): pairwise Welch t statistics and
# Welch-Satterthwaite degrees of freedom, two-sided t p-values, and a
# Dunn-Sidak adjustment over m = k(k - 1) / 2 pairs. Pairwise confidence
# intervals use the matching Sidak critical t value for per-comparison coverage
# C^(1/m), where C is the confidence level. shapiro.test() gives descriptive
# group normality and bartlett.test() gives homogeneity of variance for
# reference. Refract reports pair (a, b) as group_a minus group_b.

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

bartlett_homogeneity <- function(values) {
  ns <- vapply(values, length, integer(1))
  if (any(ns < 2)) {
    return(list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
                note = "Requires at least 2 numeric values in every group"))
  }
  variances <- vapply(values, var, numeric(1))
  if (any(!is.finite(variances)) || any(variances <= 0)) {
    return(list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
                note = "Bartlett's test requires nonzero variance in every group"))
  }
  y <- unlist(values, use.names = FALSE)
  groups <- factor(rep(seq_along(values), times = ns))
  bt <- bartlett.test(y ~ groups)
  list(
    available = TRUE,
    statistic = finite_or_null(unname(bt$statistic)),
    df = as.integer(unname(bt$parameter)),
    p_value = finite_or_null(unname(bt$p.value)),
    note = NULL
  )
}

holm_sidak_case <- function(name, kind, source_groups, params) {
  input_columns <- list()
  groups <- list()
  values <- list()
  summaries <- list()
  new_idx <- 0L
  for (gi in seq_along(source_groups)) {
    g <- source_groups[[gi]]
    idxs <- integer(0)
    parsed_list <- list()
    for (col in g$columns) {
      new_idx <- new_idx + 1L
      input_columns[[new_idx]] <- list(
        title = col,
        source_index = as.integer(match(col, col_names) - 1L),
        group = if (kind == "grouped") g$title else NULL
      )
      idxs <- c(idxs, new_idx - 1L)
      parsed_list[[length(parsed_list) + 1L]] <- parsed[[col]]
    }
    groups[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = g$title,
      column_indices = as.list(idxs)
    )
    x <- unlist(lapply(parsed_list, function(p) p$x), use.names = FALSE)
    values[[gi]] <- x
    summaries[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = g$title,
      column_indices = groups[[gi]]$column_indices,
      n = as.integer(length(x)),
      missing = as.integer(sum(vapply(parsed_list, function(p) p$missing, numeric(1)))),
      non_numeric = as.integer(sum(vapply(parsed_list, function(p) p$non_numeric, numeric(1)))),
      mean = finite_or_null(if (length(x) >= 1) mean(x) else NULL),
      sd = finite_or_null(if (length(x) >= 2) sd(x) else NULL),
      variance = finite_or_null(if (length(x) >= 2) var(x) else NULL),
      median = finite_or_null(if (length(x) >= 1) median(x) else NULL),
      normality = normality_result(x)
    )
  }

  k <- length(values)
  ns <- vapply(values, length, integer(1))
  missing_note <- if (any(ns < 2)) "Every group requires at least 2 numeric values" else NULL
  means <- vapply(values, mean, numeric(1))
  variances <- vapply(values, var, numeric(1))
  family_size <- k * (k - 1) / 2

  pairs <- list()
  raw_ps <- list()
  for (a in seq_len(k - 1L)) {
    for (b in (a + 1L):k) {
      pairs[[length(pairs) + 1L]] <- c(a, b)
    }
  }
  comparisons <- list()
  raw_ps <- vector("list", length(pairs))
  for (ci in seq_along(pairs)) {
    raw_ps[[ci]] <- NA_real_
    a <- pairs[[ci]][1]
    b <- pairs[[ci]][2]
    base <- list(
      comparison_index = as.integer(ci - 1L),
      group_a_index = as.integer(a - 1L),
      group_b_index = as.integer(b - 1L),
      group_a_title = source_groups[[a]]$title,
      group_b_title = source_groups[[b]]$title
    )
    unavailable <- function(note) {
      c(base, list(
        available = FALSE,
        mean_difference = NULL,
        standard_error = NULL,
        df = NULL,
        t_statistic = NULL,
        t_critical = NULL,
        p_value = NULL,
        rejected = NULL,
        ci_lower = NULL,
        ci_upper = NULL,
        note = note
      ))
    }
    if (!is.null(missing_note)) {
      comparisons[[ci]] <- unavailable(missing_note)
      next
    }
    component_a <- variances[a] / ns[a]
    component_b <- variances[b] / ns[b]
    se_sq <- component_a + component_b
    if (!is.finite(se_sq) || se_sq <= 0) {
      comparisons[[ci]] <- unavailable(
        "Both groups have zero variance; Holm-Sidak comparison is undefined"
      )
      next
    }
    se <- sqrt(se_sq)
    diff <- means[a] - means[b]
    df_ab <- se_sq^2 / (
      component_a^2 / (ns[a] - 1) + component_b^2 / (ns[b] - 1)
    )
    t_stat <- diff / se
    p_raw <- min(1, max(0, 2 * pt(abs(t_stat), df = df_ab, lower.tail = FALSE)))
    raw_ps[[ci]] <- p_raw
    alpha_prime <- -expm1(log(params$confidence_level) / family_size)
    t_crit <- qt(1 - alpha_prime / 2, df = df_ab)
    if (!is.finite(df_ab) || df_ab <= 0 || !is.finite(t_stat) ||
        !is.finite(t_crit) || t_crit <= 0) {
      comparisons[[ci]] <- unavailable("Holm-Sidak comparison is not computable for these data")
      next
    }
    half <- t_crit * se
    comparisons[[ci]] <- c(base, list(
      available = TRUE,
      mean_difference = finite_or_null(diff),
      standard_error = finite_or_null(se),
      df = finite_or_null(df_ab),
      t_statistic = finite_or_null(t_stat),
      t_critical = finite_or_null(t_crit),
      p_value = finite_or_null(p_raw),
      rejected = p_raw <= params$alpha,
      ci_lower = finite_or_null(diff - half),
      ci_upper = finite_or_null(diff + half),
      note = NULL
    ))
  }


  available_ci <- which(!vapply(raw_ps, function(x) is.na(x) || length(x) == 0, logical(1)))
  if (length(available_ci) > 0) {
    raw_values <- vapply(raw_ps[available_ci], as.numeric, numeric(1))
    order_idx <- order(raw_values)
    adjusted_values <- numeric(length(available_ci))
    running <- 0
    for (r in seq_along(order_idx)) {
      p <- raw_values[order_idx[r]]
      if (p >= 1) {
        candidate <- 1
      } else if (p <= 0) {
        candidate <- 0
      } else {
        candidate <- min(1, max(0, -expm1((family_size - r + 1) * log1p(-p))))
      }
      running <- max(running, candidate)
      adjusted_values[order_idx[r]] <- running
    }
    adj <- rep(NA_real_, length(pairs))
    adj[available_ci] <- adjusted_values
    for (ci in available_ci) {
      comparisons[[ci]]$p_value <- finite_or_null(adj[ci])
      comparisons[[ci]]$rejected <- adj[ci] <= params$alpha
    }
  }

  list(
    name = name,
    expected_kind = kind,
    params = params,
    input_columns = input_columns,
    groups = groups,
    group_summaries = summaries,
    homogeneity = bartlett_homogeneity(values),
    comparisons = comparisons
  )
}

column_groups <- function(names) {
  lapply(names, function(name) list(title = name, columns = c(name)))
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(col_names, function(name) parse_detail(data[[name]]))
names(parsed) <- col_names

base_params <- function(alpha = 0.05, confidence_level = 0.95) {
  list(alpha = alpha, confidence_level = confidence_level)
}

cases <- list(
  holm_sidak_case(
    "three_groups_column", "column",
    column_groups(c("A", "B", "C")), base_params()
  ),
  holm_sidak_case(
    "two_groups_column", "column",
    column_groups(c("A", "B")), base_params()
  ),
  holm_sidak_case(
    "unequal_n_conf90", "column",
    column_groups(c("NegA", "NegB", "NegC")),
    base_params(confidence_level = 0.90)
  ),
  holm_sidak_case(
    "wide_variance_unequal_n", "column",
    column_groups(c("Wide1", "Wide2", "Wide3")), base_params()
  ),
  holm_sidak_case(
    "unequal_n_alpha01_conf99", "column",
    column_groups(c("UnequalA", "UnequalB", "UnequalC")),
    base_params(alpha = 0.01, confidence_level = 0.99)
  ),
  holm_sidak_case(
    "mixed_cells", "column",
    column_groups(c("MixedA", "MixedB", "A")), base_params()
  ),
  holm_sidak_case(
    "tied_values", "column",
    column_groups(c("Tied1", "Tied2", "Tied3")), base_params()
  ),
  holm_sidak_case(
    "grouped_pooling", "grouped",
    list(
      list(title = "Pool A", columns = c("A", "B")),
      list(title = "Pool B", columns = c("C", "D")),
      list(title = "Pool C", columns = c("E"))
    ),
    base_params()
  ),
  holm_sidak_case(
    "grouped_mixed_alpha01", "grouped",
    list(
      list(title = "Set A", columns = c("A", "MixedA")),
      list(title = "Set B", columns = c("B")),
      list(title = "Set C", columns = c("C"))
    ),
    base_params(alpha = 0.01)
  ),
  holm_sidak_case(
    "single_value_unavailable", "column",
    column_groups(c("A", "Single")), base_params()
  ),
  holm_sidak_case(
    "empty_group_unavailable", "column",
    column_groups(c("A", "Blanks", "B")), base_params()
  ),
  holm_sidak_case(
    "constant_both_unavailable", "column",
    column_groups(c("Constant1", "Constant2")), base_params()
  ),
  holm_sidak_case(
    "constant_plus_varied", "column",
    column_groups(c("Constant1", "A", "B")), base_params()
  ),
  holm_sidak_case(
    "mixed_pair_availability", "column",
    column_groups(c("Constant1", "Constant2", "A")), base_params()
  ),
  holm_sidak_case(
    "grouped_empty_group_unavailable", "grouped",
    list(
      list(title = "Set A", columns = c("A", "B")),
      list(title = "Set B", columns = c("Blanks")),
      list(title = "Set C", columns = c("C"))
    ),
    base_params()
  ),
  holm_sidak_case(
    "alpha001_conf999", "column",
    column_groups(c("A", "B", "C")),
    base_params(alpha = 0.001, confidence_level = 0.999)
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
