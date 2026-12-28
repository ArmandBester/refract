#!/usr/bin/env Rscript
# Generate golden expected values for one-way repeated-measures ANOVA.
#
# Run from the repository root:
#   Rscript backend/tests/golden/repeated_measures_anova/generate.R
#
# Base R only (R 4.6.2):
#   - aov(y ~ condition + Error(subject/condition)) for the univariate ANOVA
#     F statistic, degrees of freedom, and p-value;
#   - stats::mauchly.test() for Mauchly's W and its Box second-order p-value;
#   - Greenhouse-Geisser (1959) and Huynh-Feldt (1976) epsilon formulas,
#     matching the standard one-group repeated-measures definitions.
#
# Rows are subjects and each resolved group must be one column (condition).
# Rows with a missing or non-numeric cell in any condition are excluded
# listwise and counted.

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
  list(available = TRUE, statistic = unname(st$statistic), p_value = st$p.value,
       note = NULL)
}

empty_sphericity <- function(note) {
  list(
    available = FALSE,
    mauchly_available = FALSE,
    mauchly_w = NULL,
    mauchly_df = NULL,
    mauchly_p_value = NULL,
    greenhouse_geisser_epsilon = NULL,
    greenhouse_geisser_df1 = NULL,
    greenhouse_geisser_df2 = NULL,
    greenhouse_geisser_p_value = NULL,
    huynh_feldt_epsilon = NULL,
    huynh_feldt_df1 = NULL,
    huynh_feldt_df2 = NULL,
    huynh_feldt_p_value = NULL,
    note = note
  )
}

sphericity_result <- function(X, f_value, p_value, df1, df2, n, k, error_zero) {
  if (k == 2L) {
    corrected <- if (!is.null(p_value) && is.finite(p_value)) as.numeric(p_value) else NULL
    return(list(
      available = TRUE,
      mauchly_available = FALSE,
      mauchly_w = NULL,
      mauchly_df = NULL,
      mauchly_p_value = NULL,
      greenhouse_geisser_epsilon = 1.0,
      greenhouse_geisser_df1 = as.numeric(df1),
      greenhouse_geisser_df2 = as.numeric(df2),
      greenhouse_geisser_p_value = corrected,
      huynh_feldt_epsilon = 1.0,
      huynh_feldt_df1 = as.numeric(df1),
      huynh_feldt_df2 = as.numeric(df2),
      huynh_feldt_p_value = corrected,
      note = "Mauchly's test is not applicable with two conditions; sphericity holds automatically."
    ))
  }
  if (n <= k || n < 2L) {
    return(empty_sphericity(
      "More subjects than conditions are required for sphericity diagnostics."
    ))
  }
  if (error_zero) {
    return(empty_sphericity(
      "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
    ))
  }
  S <- cov(X)
  base <- diag(k)[, -1, drop = FALSE] - diag(k)[, 1]
  qr_result <- tryCatch(qr(base), error = function(e) NULL)
  if (is.null(qr_result) || qr_result$rank != ncol(base)) {
    return(empty_sphericity(
      "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
    ))
  }
  C <- qr.Q(qr_result)
  if (any(!is.finite(C))) {
    return(empty_sphericity(
      "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
    ))
  }
  Sc <- t(C) %*% S %*% C
  eigen_result <- tryCatch(
    eigen(Sc, symmetric = TRUE, only.values = TRUE),
    error = function(e) NULL
  )
  p <- k - 1L
  if (is.null(eigen_result) || length(eigen_result$values) != p ||
      any(!is.finite(eigen_result$values))) {
    return(empty_sphericity(
      "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
    ))
  }
  ev <- pmax(eigen_result$values, 0)
  max_ev <- max(ev)
  if (!is.finite(max_ev) || max_ev <= 0 || min(ev) <= max_ev * 1e-12) {
    return(empty_sphericity(
      "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
    ))
  }
  trace <- sum(ev)
  trace_sq <- sum(ev^2)
  det_val <- prod(ev)
  if (!is.finite(trace) || trace <= 0 || !is.finite(det_val) || det_val <= 0) {
    return(empty_sphericity(
      "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
    ))
  }
  gg <- trace^2 / (p * trace_sq)
  gg <- min(1, max(1 / p, gg))
  denom <- p * (n - 1 - p * gg)
  hf <- if (denom > 0) min(1, (n * p * gg - 2) / denom) else NA_real_
  if (!is.finite(hf)) {
    return(empty_sphericity(
      "Huynh-Feldt epsilon is not computable for these data."
    ))
  }
  corrected_p <- function(eps) {
    if (is.null(f_value) || !is.finite(f_value)) return(NULL)
    finite_or_null(pf(f_value, eps * df1, eps * df2, lower.tail = FALSE))
  }
  mt <- tryCatch(suppressWarnings(mauchly.test(lm(X ~ 1), X = ~1)), error = function(e) NULL)
  mauchly_w <- if (!is.null(mt)) finite_or_null(unname(mt$statistic)) else NULL
  mauchly_p <- if (!is.null(mt)) finite_or_null(mt$p.value) else NULL
  mauchly_available <- !is.null(mauchly_w) && !is.null(mauchly_p)
  note <- NULL
  if (!mauchly_available) {
    note <- "Mauchly's test was not computable, but epsilon estimates were computed."
  }
  list(
    available = TRUE,
    mauchly_available = mauchly_available,
    mauchly_w = mauchly_w,
    mauchly_df = if (mauchly_available) as.integer(p * (p + 1L) / 2L - 1L) else NULL,
    mauchly_p_value = mauchly_p,
    greenhouse_geisser_epsilon = finite_or_null(gg),
    greenhouse_geisser_df1 = finite_or_null(gg * df1),
    greenhouse_geisser_df2 = finite_or_null(gg * df2),
    greenhouse_geisser_p_value = corrected_p(gg),
    huynh_feldt_epsilon = finite_or_null(hf),
    huynh_feldt_df1 = finite_or_null(hf * df1),
    huynh_feldt_df2 = finite_or_null(hf * df2),
    huynh_feldt_p_value = corrected_p(hf),
    note = note
  )
}

# group_specs entries: list(title, columns, header = TRUE/FALSE)
rm_anova_case <- function(name, kind, group_specs, params) {
  input_columns <- list()
  groups <- list()
  col_names_for_groups <- list()
  new_idx <- 0L
  for (gi in seq_along(group_specs)) {
    g <- group_specs[[gi]]
    header <- if (is.null(g$header)) TRUE else g$header
    if (length(g$columns) != 1L) stop("golden cases use one column per group")
    col <- g$columns[[1]]
    new_idx <- new_idx + 1L
    title <- if (header) col else if (!is.null(g$title) && nzchar(g$title)) g$title else paste0("Column ", new_idx)
    group_title <- if (header) g$title else title
    input_columns[[new_idx]] <- list(
      title = title,
      source_index = as.integer(match(col, col_names) - 1L),
      group = if (header) g$title else NULL
    )
    groups[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = group_title,
      column_index = as.integer(new_idx - 1L)
    )
    col_names_for_groups[[gi]] <- col
  }

  k <- length(groups)
  n_rows <- nrow(data)
  parsed_groups <- lapply(col_names_for_groups, function(col) parsed[[col]])

  used_rows <- integer(0)
  excluded_rows <- 0L
  excluded_missing <- 0L
  excluded_non_numeric <- 0L
  for (r in seq_len(n_rows)) {
    statuses <- vapply(parsed_groups, function(p) p$status[r], character(1))
    if (all(statuses == "numeric")) {
      used_rows <- c(used_rows, r)
    } else {
      excluded_rows <- excluded_rows + 1L
      excluded_missing <- excluded_missing + as.integer(sum(statuses == "missing"))
      excluded_non_numeric <- excluded_non_numeric + as.integer(sum(statuses == "non_numeric"))
    }
  }
  n <- length(used_rows)

  if (n >= 1L) {
    X <- matrix(0, nrow = n, ncol = k)
    for (gi in seq_len(k)) {
      X[, gi] <- parsed_groups[[gi]]$values[used_rows]
    }
  } else {
    X <- matrix(numeric(0), nrow = 0, ncol = k)
  }

  summaries <- list()
  for (gi in seq_len(k)) {
    p <- parsed_groups[[gi]]
    x <- if (n >= 1L) X[, gi] else numeric(0)
    if (length(x) >= 1) {
      q <- as.numeric(quantile(x, probs = c(0.25, 0.5, 0.75), type = 7, names = FALSE))
      q1 <- q[1]
      median <- q[2]
      q3 <- q[3]
      iqr <- q3 - q1
    } else {
      q1 <- NULL
      median <- NULL
      q3 <- NULL
      iqr <- NULL
    }
    notes <- list()
    if (p$non_numeric > 0) {
      notes[[length(notes) + 1L]] <- paste0(p$non_numeric, " non-numeric or non-finite cell(s) were ignored.")
    }
    summaries[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = groups[[gi]]$title,
      column_index = groups[[gi]]$column_index,
      n = as.integer(n),
      missing = as.integer(p$missing),
      non_numeric = as.integer(p$non_numeric),
      mean = finite_or_null(if (length(x) >= 1) mean(x) else NULL),
      sd = finite_or_null(if (length(x) >= 2) sd(x) else NULL),
      median = finite_or_null(median),
      q1 = finite_or_null(q1),
      q3 = finite_or_null(q3),
      iqr = finite_or_null(iqr),
      normality = normality_result(x),
      notes = notes
    )
  }

  df_conditions <- as.integer(k - 1L)
  df_subjects <- as.integer(max(n - 1L, 0L))
  df_error <- as.integer(max(n - 1L, 0L) * (k - 1L))
  df_total <- as.integer(if (n >= 1L) n * k - 1L else 0L)

  if (n >= 1L) {
    grand <- mean(X)
    subject_means <- rowMeans(X)
    condition_means <- colMeans(X)
    ss_total <- sum((X - grand)^2)
    ss_subjects <- k * sum((subject_means - grand)^2)
    ss_conditions <- n * sum((condition_means - grand)^2)
    resid_matrix <- X - matrix(subject_means, nrow = n, ncol = k) -
      matrix(condition_means, nrow = n, ncol = k, byrow = TRUE) + grand
    ss_error <- sum(resid_matrix^2)
  } else {
    grand <- NA_real_
    ss_total <- 0
    ss_subjects <- 0
    ss_conditions <- 0
    ss_error <- 0
    resid_matrix <- matrix(numeric(0), nrow = 0, ncol = k)
  }

  error_tolerance <- 1e-12 * ss_total
  error_zero <- n >= 2L && ss_error <= error_tolerance
  if (error_zero) {
    ss_error <- 0
    resid_matrix[] <- 0
  }
  ms_conditions <- if (df_conditions > 0) ss_conditions / df_conditions else NULL
  ms_subjects <- if (df_subjects > 0) ss_subjects / df_subjects else NULL
  ms_error <- if (df_error > 0) ss_error / df_error else NULL

  f_value <- NULL
  p_value <- NULL
  partial_eta <- NULL
  note <- NULL
  available <- FALSE
  if (n < 2L) {
    note <- "At least two complete subjects are required"
  } else if (is.null(ms_error) || !is.finite(ms_error) || ms_error <= 0) {
    note <- "Within-subject error variance is zero; F is undefined"
  } else if (!is.finite(ss_conditions) || !is.finite(ss_error) || !is.finite(ms_conditions)) {
    note <- "Repeated-measures ANOVA is not computable for these data"
  } else {
    long_data <- data.frame(
      subject = factor(rep(seq_len(n), each = k)),
      condition = factor(rep(seq_len(k), times = n)),
      y = as.vector(t(X))
    )
    fit <- tryCatch(
      aov(y ~ condition + Error(subject/condition), data = long_data),
      error = function(e) NULL
    )
    if (!is.null(fit)) {
      s <- summary(fit)
      within <- s[["Error: subject:condition"]][[1]]
      f_value <- finite_or_null(within["condition", "F value"])
      p_value <- finite_or_null(within["condition", "Pr(>F)"])
    }
    if (is.null(f_value) || is.null(p_value)) {
      f_value <- finite_or_null(ms_conditions / ms_error)
      p_value <- finite_or_null(pf(f_value, df_conditions, df_error, lower.tail = FALSE))
    }
    if (is.null(f_value) || is.null(p_value)) {
      note <- "Repeated-measures ANOVA is not computable for these data"
    } else {
      available <- TRUE
      denom_eta <- ss_conditions + ss_error
      if (denom_eta > 0 && is.finite(denom_eta)) {
        partial_eta <- finite_or_null(ss_conditions / denom_eta)
      }
    }
  }

  effects <- list(
    list(
      source = "Conditions",
      ss = finite_or_null(ss_conditions),
      df = df_conditions,
      ms = finite_or_null(ms_conditions),
      statistic = f_value,
      p_value = p_value,
      partial_eta_squared = partial_eta
    ),
    list(
      source = "Subjects",
      ss = finite_or_null(ss_subjects),
      df = df_subjects,
      ms = finite_or_null(ms_subjects),
      statistic = NULL,
      p_value = NULL,
      partial_eta_squared = NULL
    ),
    list(
      source = "Error (Subjects x Conditions)",
      ss = finite_or_null(ss_error),
      df = df_error,
      ms = finite_or_null(ms_error),
      statistic = NULL,
      p_value = NULL,
      partial_eta_squared = NULL
    ),
    list(
      source = "Total",
      ss = finite_or_null(ss_total),
      df = df_total,
      ms = NULL,
      statistic = NULL,
      p_value = NULL,
      partial_eta_squared = NULL
    )
  )

  residual_normality <- normality_result(as.vector(resid_matrix))
  sphericity <- sphericity_result(
    X, f_value, p_value, df_conditions, df_error, n, k, error_zero
  )

  omnibus <- list(
    available = available,
    statistic = f_value,
    df1 = df_conditions,
    df2 = df_error,
    p_value = p_value,
    partial_eta_squared = partial_eta,
    subjects = as.integer(n),
    num_groups = as.integer(k),
    note = note
  )

  list(
    name = name,
    expected_kind = kind,
    params = params,
    input_columns = input_columns,
    groups = groups,
    rows = list(
      total_rows = as.integer(n_rows),
      subjects_used = as.integer(n),
      excluded_rows = as.integer(excluded_rows),
      excluded_missing_cells = as.integer(excluded_missing),
      excluded_non_numeric_cells = as.integer(excluded_non_numeric)
    ),
    group_summaries = summaries,
    effects = effects,
    residual_normality = residual_normality,
    sphericity = sphericity,
    omnibus = omnibus
  )
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(col_names, function(name) parse_column(data[[name]]))
names(parsed) <- col_names

base_params <- function(alpha = 0.05) list(alpha = alpha)
g <- function(title, column, header = TRUE) list(title = title, columns = c(column), header = header)

cases <- list(
  rm_anova_case(
    "three_conditions", "grouped",
    list(g("Low", "T1"), g("Mid", "T2"), g("High", "T3")),
    base_params()
  ),
  rm_anova_case(
    "four_conditions_alpha01", "grouped",
    list(g("A", "T1"), g("B", "T2"), g("C", "T3"), g("D", "T4")),
    base_params(alpha = 0.01)
  ),
  rm_anova_case(
    "two_conditions", "grouped",
    list(g("Before", "T1"), g("After", "T2")),
    base_params()
  ),
  rm_anova_case(
    "sphericity_violation", "grouped",
    list(g("V1", "V1"), g("V2", "V2"), g("V3", "V3"), g("V4", "V4")),
    base_params()
  ),
  rm_anova_case(
    "missing_and_mixed_rows", "grouped",
    list(g("M1", "M1"), g("M2", "M2"), g("M3", "M3")),
    base_params()
  ),
  rm_anova_case(
    "negative_values", "grouped",
    list(g("G1", "G1"), g("G2", "G2"), g("G3", "G3")),
    base_params()
  ),
  rm_anova_case(
    "zero_error_variance", "grouped",
    list(g("C1", "C1"), g("C2", "C2"), g("C3", "C3")),
    base_params()
  ),
  rm_anova_case(
    "single_complete_subject", "grouped",
    list(g("S1", "S1"), g("S2", "S2"), g("S3", "S3")),
    base_params()
  ),
  rm_anova_case(
    "ungrouped_columns", "grouped",
    list(g("U1", "U1", header = FALSE), g("U2", "U2", header = FALSE),
         g("U3", "U3", header = FALSE)),
    base_params()
  ),
  rm_anova_case(
    "blank_title_fallback", "grouped",
    list(g("", "BlankCol", header = FALSE), g("T1", "T1", header = FALSE)),
    base_params()
  ),
  rm_anova_case(
    "insufficient_subjects_for_sphericity", "grouped",
    list(g("K1", "K1"), g("K2", "K2"), g("K3", "K3")),
    base_params()
  ),
  rm_anova_case(
    "near_collinear_sphericity", "grouped",
    list(g("NC1", "NC1"), g("NC2", "NC2"), g("NC3", "NC3"), g("NC4", "NC4")),
    base_params()
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
