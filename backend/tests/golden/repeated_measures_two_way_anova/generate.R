#!/usr/bin/env Rscript
# Generate golden expected values for repeated-measures two-way ANOVA
# (mixed design: one between-subjects factor A, one within-subjects factor B).
#
# Run from the repository root:
#   Rscript backend/tests/golden/repeated_measures_two_way_anova/generate.R
#
# Base R only (R 4.6.2):
#   - aov(y ~ A * B + Error(subject)) for the between- and within-subject
#     F statistics, degrees of freedom, and p-values;
#   - stats::mauchly.test() on lm(cbind(B1..Bb) ~ A) for Mauchly's W and its
#     Box second-order p-value using the pooled within-group covariance;
#   - Greenhouse-Geisser (1959) and Huynh-Feldt (1976) epsilon formulas for the
#     mixed design, with corrected p-values from pf().
#
# Rows within each Factor A group are subjects; each resolved group must have
# exactly one column per Factor B level. Rows with a missing or non-numeric cell
# in any Factor B condition are excluded listwise within that group and counted.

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
  list(available = TRUE, statistic = unname(st$statistic), p_value = st$p.value,
       note = NULL)
}

empty_correction <- function() {
  list(
    epsilon = NULL,
    df2 = NULL,
    factor_b_df1 = NULL,
    factor_b_p_value = NULL,
    interaction_df1 = NULL,
    interaction_p_value = NULL
  )
}

empty_sphericity <- function(note) {
  list(
    available = FALSE,
    mauchly_available = FALSE,
    mauchly_w = NULL,
    mauchly_df = NULL,
    mauchly_p_value = NULL,
    greenhouse_geisser = empty_correction(),
    huynh_feldt = empty_correction(),
    note = note
  )
}

sphericity_result <- function(Y_list, group_sizes, a, b, N, f_b, p_b, f_ab, p_ab,
                              df_b, df_ab, df_err, error_zero_within) {
  singular <- function() empty_sphericity(
    "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
  )
  if (b == 2L) {
    corr <- function(p) {
      list(
        epsilon = 1.0,
        df2 = as.numeric(df_err),
        factor_b_df1 = as.numeric(df_b),
        factor_b_p_value = finite_or_null(p_b),
        interaction_df1 = as.numeric(df_ab),
        interaction_p_value = finite_or_null(p_ab)
      )
    }
    correction <- corr()
    return(list(
      available = TRUE,
      mauchly_available = FALSE,
      mauchly_w = NULL,
      mauchly_df = NULL,
      mauchly_p_value = NULL,
      greenhouse_geisser = correction,
      huynh_feldt = correction,
      note = "Mauchly's test is not applicable with two conditions; sphericity holds automatically."
    ))
  }
  dfw <- N - a
  if (dfw < b || dfw <= 0L) {
    return(empty_sphericity(
      "More error degrees of freedom than conditions are required for sphericity diagnostics."
    ))
  }
  if (error_zero_within) {
    return(singular())
  }
  S <- matrix(0, b, b)
  for (gi in seq_len(a)) {
    Y <- Y_list[[gi]]
    ng <- nrow(Y)
    if (ng >= 2L) S <- S + (ng - 1) * cov(Y)
  }
  S <- S / dfw
  base <- diag(b)[, -1, drop = FALSE] - diag(b)[, 1]
  qr_result <- qr(base)
  C <- qr.Q(qr_result)
  diag_R <- abs(diag(qr.R(qr_result)))
  if (any(!is.finite(C)) || any(!is.finite(diag_R)) ||
      min(diag_R) <= max(diag_R) * 1e-12) {
    return(singular())
  }
  d <- b - 1L
  Sc <- t(C) %*% S %*% C
  Sc <- (Sc + t(Sc)) / 2
  if (any(!is.finite(Sc))) {
    return(singular())
  }
  eigen_result <- tryCatch(
    eigen(Sc, symmetric = TRUE, only.values = TRUE),
    error = function(e) NULL
  )
  if (is.null(eigen_result) || any(!is.finite(eigen_result$values))) {
    return(singular())
  }
  ev <- pmax(eigen_result$values, 0)
  max_ev <- max(ev)
  if (!is.finite(max_ev) || max_ev <= 0 || min(ev) <= max_ev * 1e-12) {
    return(singular())
  }
  trace <- sum(ev)
  trace_sq <- sum(ev^2)
  det_val <- prod(ev)
  if (!is.finite(trace) || trace <= 0 || !is.finite(det_val) || det_val <= 0) {
    return(singular())
  }
  gg <- trace^2 / (d * trace_sq)
  gg <- min(1, max(1 / d, gg))
  denom <- d * (dfw - d * gg)
  if (denom <= 0) {
    return(empty_sphericity("Huynh-Feldt epsilon is not computable for these data."))
  }
  hf <- min(1, (N * d * gg - 2) / denom)
  if (!is.finite(hf)) {
    return(empty_sphericity("Huynh-Feldt epsilon is not computable for these data."))
  }
  corrected_p <- function(f_value, eps, df1) {
    if (is.null(f_value) || !is.finite(f_value)) return(NULL)
    finite_or_null(pf(f_value, eps * df1, eps * df_err, lower.tail = FALSE))
  }
  correction <- function(eps) {
    list(
      epsilon = finite_or_null(eps),
      df2 = finite_or_null(eps * df_err),
      factor_b_df1 = finite_or_null(eps * df_b),
      factor_b_p_value = corrected_p(f_b, eps, df_b),
      interaction_df1 = finite_or_null(eps * df_ab),
      interaction_p_value = corrected_p(f_ab, eps, df_ab)
    )
  }

  # Mauchly's test on the pooled within-group covariance: residuals from
  # lm(cbind(B1..Bb) ~ A) have covariance SSP/(N - a), matching S above.
  mauchly_w <- NULL
  mauchly_p <- NULL
  if (N >= 2L && dfw >= 1L) {
    Y_all <- do.call(rbind, Y_list)
    wide <- as.data.frame(Y_all)
    colnames(wide) <- paste0("B", seq_len(b))
    wide$A <- factor(rep(seq_len(a), times = group_sizes))
    mt <- tryCatch(
      suppressWarnings(mauchly.test(lm(as.formula(paste0(
        "cbind(", paste(colnames(wide)[seq_len(b)], collapse = ","), ") ~ A"
      )), data = wide), X = ~1)),
      error = function(e) NULL
    )
    if (!is.null(mt)) {
      mauchly_w <- finite_or_null(unname(mt$statistic))
      mauchly_p <- finite_or_null(mt$p.value)
    }
  }
  mauchly_available <- !is.null(mauchly_w) && !is.null(mauchly_p)
  note <- NULL
  if (!mauchly_available) {
    note <- "Mauchly's test was not computable, but epsilon estimates were computed."
  }
  list(
    available = TRUE,
    mauchly_available = mauchly_available,
    mauchly_w = mauchly_w,
    mauchly_df = if (mauchly_available) as.integer(d * (d + 1L) / 2L - 1L) else NULL,
    mauchly_p_value = mauchly_p,
    greenhouse_geisser = correction(gg),
    huynh_feldt = correction(hf),
    note = note
  )
}

# group_specs: list of list(title = "G1", b = list(list("B1", "C1B1"), ...))
rm2_case <- function(name, kind, group_specs, params) {
  a <- length(group_specs)
  n_rows <- nrow(data)
  input_columns <- list()
  groups <- list()
  factor_a_levels <- character(0)
  factor_b_levels <- character(0)
  group_cols <- list()
  group_sizes_cols <- integer(0)
  new_idx <- 0L
  for (gi in seq_along(group_specs)) {
    g <- group_specs[[gi]]
    factor_a_levels <- c(factor_a_levels, g$title)
    b_titles <- vapply(g$b, function(x) x[[1]], character(1))
    b_cols <- vapply(g$b, function(x) x[[2]], character(1))
    if (gi == 1L) {
      factor_b_levels <- b_titles
    } else if (!identical(b_titles, factor_b_levels)) {
      stop("golden cases use the same Factor B levels in every group")
    }
    group_cols[[gi]] <- b_cols
    start_idx <- new_idx + 1L
    for (bi in seq_along(g$b)) {
      new_idx <- new_idx + 1L
      input_columns[[new_idx]] <- list(
        title = b_titles[bi],
        source_index = as.integer(match(b_cols[bi], col_names) - 1L),
        group = g$title
      )
    }
    groups[[gi]] <- list(
      factor_a_index = as.integer(gi - 1L),
      title = g$title,
      column_indices = as.integer((start_idx - 1L):(new_idx - 1L))
    )
    group_sizes_cols <- c(group_sizes_cols, length(g$b))
  }
  b <- length(factor_b_levels)

  parsed_groups <- lapply(group_cols, function(cols) lapply(cols, function(col) parsed[[col]]))
  Y_list <- vector("list", a)
  group_sizes <- integer(a)
  rows_groups <- vector("list", a)
  cell_missing <- matrix(0L, a, b)
  cell_nonnum <- matrix(0L, a, b)
  total_used <- 0L
  total_excl <- 0L
  total_miss <- 0L
  total_nonnum <- 0L
  for (gi in seq_len(a)) {
    pg <- parsed_groups[[gi]]
    used <- integer(0)
    excl <- 0L
    em <- 0L
    en <- 0L
    for (r in seq_len(n_rows)) {
      st <- vapply(pg, function(p) p$status[r], character(1))
      if (all(st == "numeric")) {
        used <- c(used, r)
      } else {
        excl <- excl + 1L
        em <- em + as.integer(sum(st == "missing"))
        en <- en + as.integer(sum(st == "non_numeric"))
      }
    }
    ng <- length(used)
    Y <- matrix(NA_real_, nrow = ng, ncol = b)
    for (bi in seq_len(b)) {
      if (ng >= 1L) Y[, bi] <- pg[[bi]]$values[used]
      cell_missing[gi, bi] <- pg[[bi]]$missing
      cell_nonnum[gi, bi] <- pg[[bi]]$non_numeric
    }
    Y_list[[gi]] <- Y
    group_sizes[gi] <- ng
    rows_groups[[gi]] <- list(
      factor_a_index = as.integer(gi - 1L),
      title = group_specs[[gi]]$title,
      total_rows = as.integer(n_rows),
      subjects_used = as.integer(ng),
      excluded_rows = as.integer(excl),
      excluded_missing_cells = as.integer(em),
      excluded_non_numeric_cells = as.integer(en)
    )
    total_used <- total_used + ng
    total_excl <- total_excl + excl
    total_miss <- total_miss + em
    total_nonnum <- total_nonnum + en
  }
  N <- total_used

  if (N >= 1L) {
    Y_all <- do.call(rbind, Y_list)
    grand <- mean(Y_all)
    group_means <- vapply(Y_list, function(Y) if (nrow(Y) >= 1L) mean(Y) else NA_real_, numeric(1))
    b_means <- colMeans(Y_all)
    cell_means <- matrix(NA_real_, a, b)
    for (gi in seq_len(a)) {
      if (group_sizes[gi] >= 1L) cell_means[gi, ] <- colMeans(Y_list[[gi]])
    }
    ss_total <- sum((Y_all - grand)^2)
    ss_a <- 0
    ss_subjA <- 0
    for (gi in seq_len(a)) {
      Y <- Y_list[[gi]]
      ng <- nrow(Y)
      if (ng >= 1L) {
        ss_a <- ss_a + b * ng * (group_means[gi] - grand)^2
        ss_subjA <- ss_subjA + b * sum((rowMeans(Y) - group_means[gi])^2)
      }
    }
    ss_b <- N * sum((b_means - grand)^2)
    ss_ab <- 0
    resid_list <- list()
    for (gi in seq_len(a)) {
      Y <- Y_list[[gi]]
      ng <- nrow(Y)
      if (ng < 1L) next
      ss_ab <- ss_ab + ng * sum((cell_means[gi, ] - group_means[gi] - b_means + grand)^2)
      resid <- Y -
        matrix(rowMeans(Y), nrow = ng, ncol = b) -
        matrix(cell_means[gi, ], nrow = ng, ncol = b, byrow = TRUE) +
        group_means[gi]
      resid_list[[gi]] <- resid
    }
    ss_err <- if (length(resid_list)) sum(vapply(resid_list, function(R) sum(R^2), numeric(1))) else 0
    resid_all <- if (length(resid_list)) unlist(lapply(resid_list, as.vector)) else numeric(0)
  } else {
    grand <- NA_real_
    group_means <- rep(NA_real_, a)
    b_means <- rep(NA_real_, b)
    cell_means <- matrix(NA_real_, a, b)
    ss_total <- 0
    ss_a <- 0
    ss_subjA <- 0
    ss_b <- 0
    ss_ab <- 0
    ss_err <- 0
    resid_all <- numeric(0)
  }

  df_a <- as.integer(a - 1L)
  df_subjA <- as.integer(max(N - a, 0L))
  df_b <- as.integer(b - 1L)
  df_ab <- as.integer((a - 1L) * (b - 1L))
  df_err <- as.integer(max(N - a, 0L) * (b - 1L))
  df_total <- as.integer(if (N >= 1L) N * b - 1L else 0L)

  ms_a <- if (df_a > 0) ss_a / df_a else NULL
  ms_subjA <- if (df_subjA > 0) ss_subjA / df_subjA else NULL
  ms_b <- if (df_b > 0) ss_b / df_b else NULL
  ms_ab <- if (df_ab > 0) ss_ab / df_ab else NULL
  ms_err <- if (df_err > 0) ss_err / df_err else NULL

  tolerance <- 1e-12 * ss_total
  error_zero_between <- N - a >= 1L && ss_subjA <= tolerance
  error_zero_within <- N - a >= 1L && ss_err <= tolerance
  if (error_zero_between) {
    ss_subjA <- 0
    ms_subjA <- 0
  }
  if (error_zero_within) {
    ss_err <- 0
    ms_err <- 0
    resid_all[] <- 0
  }

  note_a <- NULL
  note_within <- NULL
  f_a <- NULL
  p_a <- NULL
  f_b <- NULL
  p_b <- NULL
  f_ab <- NULL
  p_ab <- NULL
  if (N - a <= 0L) {
    note_a <- "More complete subjects than Factor A groups are required for the between-subjects test"
    note_within <- "More complete subjects than Factor A groups are required for within-subjects tests"
  } else {
    if (error_zero_between) {
      note_a <- "Between-subjects error variance is zero; F is undefined"
    }
    if (error_zero_within) {
      note_within <- "Within-subject error variance is zero; F is undefined"
    }
  }

  if (N - a >= 1L) {
    long_data <- data.frame(
      subject = factor(rep(seq_len(N), each = b)),
      A = factor(rep(factor_a_levels, times = group_sizes), levels = factor_a_levels),
      B = factor(rep(factor_b_levels, times = N), levels = factor_b_levels),
      y = as.vector(t(do.call(rbind, Y_list)))
    )
    fit <- tryCatch(
      suppressWarnings(aov(y ~ A * B + Error(subject), data = long_data)),
      error = function(e) NULL
    )
    extract <- function(tbl, rowname) {
      if (is.null(tbl) || !(rowname %in% rownames(tbl))) return(list(F = NULL, p = NULL))
      list(
        F = finite_or_null(tbl[rowname, "F value"]),
        p = finite_or_null(tbl[rowname, "Pr(>F)"])
      )
    }
    between_tbl <- NULL
    within_tbl <- NULL
    if (!is.null(fit)) {
      s <- summary(fit)
      if (!is.null(s[["Error: subject"]])) between_tbl <- s[["Error: subject"]][[1]]
      if (!is.null(s[["Error: Within"]])) within_tbl <- s[["Error: Within"]][[1]]
    }
    if (!error_zero_between) {
      got <- extract(between_tbl, "A")
      f_a <- got$F
      p_a <- got$p
      if (is.null(f_a) && !is.null(ms_a) && !is.null(ms_subjA) && ms_subjA > 0) {
        f_a <- finite_or_null(ms_a / ms_subjA)
        p_a <- finite_or_null(pf(f_a, df_a, df_subjA, lower.tail = FALSE))
      }
    }
    if (!error_zero_within) {
      got_b <- extract(within_tbl, "B")
      got_ab <- extract(within_tbl, "A:B")
      f_b <- got_b$F
      p_b <- got_b$p
      f_ab <- got_ab$F
      p_ab <- got_ab$p
      if ((is.null(f_b) || is.null(p_b)) && !is.null(ms_b) && !is.null(ms_err) && ms_err > 0) {
        f_b <- finite_or_null(ms_b / ms_err)
        p_b <- finite_or_null(pf(f_b, df_b, df_err, lower.tail = FALSE))
      }
      if ((is.null(f_ab) || is.null(p_ab)) && !is.null(ms_ab) && !is.null(ms_err) && ms_err > 0) {
        f_ab <- finite_or_null(ms_ab / ms_err)
        p_ab <- finite_or_null(pf(f_ab, df_ab, df_err, lower.tail = FALSE))
      }
    }
  }

  partial_eta <- function(ss_effect, ss_error, available) {
    if (!available) return(NULL)
    denom <- ss_effect + ss_error
    if (!is.finite(denom) || denom <= 0) return(NULL)
    finite_or_null(ss_effect / denom)
  }
  available_a <- !is.null(f_a) && !is.null(p_a)
  available_b <- !is.null(f_b) && !is.null(p_b)
  available_ab <- !is.null(f_ab) && !is.null(p_ab)
  if (!is.null(f_a) && is.null(p_a)) available_a <- FALSE
  if (!is.null(f_b) && is.null(p_b)) available_b <- FALSE
  if (!is.null(f_ab) && is.null(p_ab)) available_ab <- FALSE

  effects <- list(
    list(
      source = "Factor A (between subjects)",
      stratum = "Between subjects",
      ss = finite_or_null(ss_a),
      df = df_a,
      ms = finite_or_null(ms_a),
      statistic = if (available_a) f_a else NULL,
      p_value = if (available_a) p_a else NULL,
      partial_eta_squared = partial_eta(ss_a, ss_subjA, available_a),
      note = note_a
    ),
    list(
      source = "Error (Subjects within A)",
      stratum = "Between subjects",
      ss = finite_or_null(ss_subjA),
      df = df_subjA,
      ms = finite_or_null(ms_subjA),
      statistic = NULL,
      p_value = NULL,
      partial_eta_squared = NULL,
      note = NULL
    ),
    list(
      source = "Factor B (within subjects)",
      stratum = "Within subjects",
      ss = finite_or_null(ss_b),
      df = df_b,
      ms = finite_or_null(ms_b),
      statistic = if (available_b) f_b else NULL,
      p_value = if (available_b) p_b else NULL,
      partial_eta_squared = partial_eta(ss_b, ss_err, available_b),
      note = note_within
    ),
    list(
      source = "A x B interaction",
      stratum = "Within subjects",
      ss = finite_or_null(ss_ab),
      df = df_ab,
      ms = finite_or_null(ms_ab),
      statistic = if (available_ab) f_ab else NULL,
      p_value = if (available_ab) p_ab else NULL,
      partial_eta_squared = partial_eta(ss_ab, ss_err, available_ab),
      note = note_within
    ),
    list(
      source = "Error (B x Subjects within A)",
      stratum = "Within subjects",
      ss = finite_or_null(ss_err),
      df = df_err,
      ms = finite_or_null(ms_err),
      statistic = NULL,
      p_value = NULL,
      partial_eta_squared = NULL,
      note = NULL
    ),
    list(
      source = "Total",
      stratum = "Total",
      ss = finite_or_null(ss_total),
      df = df_total,
      ms = NULL,
      statistic = NULL,
      p_value = NULL,
      partial_eta_squared = NULL,
      note = NULL
    )
  )

  factor_a_means <- lapply(seq_len(a), function(gi) {
    if (group_sizes[gi] >= 1L) finite_or_null(group_means[gi]) else NULL
  })
  factor_b_means <- lapply(seq_len(b), function(bi) {
    if (N >= 1L) finite_or_null(b_means[bi]) else NULL
  })

  cell_summaries <- list()
  for (gi in seq_len(a)) {
    for (bi in seq_len(b)) {
      Y <- Y_list[[gi]]
      ng <- nrow(Y)
      values_bi <- if (ng >= 1L) Y[, bi] else numeric(0)
      notes <- if (cell_nonnum[gi, bi] > 0) {
        list(paste0(cell_nonnum[gi, bi], " non-numeric or non-finite cell(s) were ignored."))
      } else {
        list()
      }
      cell_summaries[[length(cell_summaries) + 1L]] <- list(
        factor_a_index = as.integer(gi - 1L),
        factor_a_level = factor_a_levels[gi],
        factor_b_index = as.integer(bi - 1L),
        factor_b_level = factor_b_levels[bi],
        n = as.integer(ng),
        missing = as.integer(cell_missing[gi, bi]),
        non_numeric = as.integer(cell_nonnum[gi, bi]),
        mean = finite_or_null(if (ng >= 1L) mean(values_bi) else NULL),
        sd = finite_or_null(if (ng >= 2L) sd(values_bi) else NULL),
        notes = notes
      )
    }
  }

  residual_normality <- normality_result(resid_all)
  sphericity <- sphericity_result(
    Y_list, group_sizes, a, b, N, f_b, p_b, f_ab, p_ab,
    df_b, df_ab, df_err, error_zero_within
  )

  list(
    name = name,
    expected_kind = kind,
    params = params,
    input_columns = input_columns,
    groups = groups,
    factor_a_levels = factor_a_levels,
    factor_b_levels = factor_b_levels,
    rows = list(
      total_rows = as.integer(n_rows),
      subjects_used = as.integer(N),
      excluded_rows = as.integer(total_excl),
      excluded_missing_cells = as.integer(total_miss),
      excluded_non_numeric_cells = as.integer(total_nonnum),
      groups = rows_groups
    ),
    factor_a_means = factor_a_means,
    factor_b_means = factor_b_means,
    cell_summaries = cell_summaries,
    effects = effects,
    residual_normality = residual_normality,
    sphericity = sphericity
  )
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(col_names, function(name) parse_column(data[[name]]))
names(parsed) <- col_names

base_params <- function(alpha = 0.05) list(alpha = alpha)
gb <- function(title, cols) {
  list(title = title, b = lapply(seq_along(cols), function(i) list(paste0("B", i), cols[[i]])))
}

cases <- list(
  rm2_case(
    "balanced_2x3", "grouped",
    list(gb("G1", c("C1B1", "C1B2", "C1B3")), gb("G2", c("C2B1", "C2B2", "C2B3"))),
    base_params()
  ),
  rm2_case(
    "unbalanced_2x2", "grouped",
    list(gb("G1", c("U1B1", "U1B2")), gb("G2", c("U2B1", "U2B2"))),
    base_params()
  ),
  rm2_case(
    "unbalanced_2x2_alpha01", "grouped",
    list(gb("G1", c("U1B1", "U1B2")), gb("G2", c("U2B1", "U2B2"))),
    base_params(alpha = 0.01)
  ),
  rm2_case(
    "sphericity_violation_2x4", "grouped",
    list(gb("G1", c("V1B1", "V1B2", "V1B3", "V1B4")),
         gb("G2", c("V2B1", "V2B2", "V2B3", "V2B4"))),
    base_params()
  ),
  rm2_case(
    "missing_and_mixed_rows", "grouped",
    list(gb("G1", c("M1B1", "M1B2", "M1B3")), gb("G2", c("M2B1", "M2B2", "M2B3"))),
    base_params()
  ),
  rm2_case(
    "negative_values", "grouped",
    list(gb("G1", c("N1B1", "N1B2", "N1B3")), gb("G2", c("N2B1", "N2B2", "N2B3"))),
    base_params()
  ),
  rm2_case(
    "zero_within_error", "grouped",
    list(gb("G1", c("Z1B1", "Z1B2", "Z1B3")), gb("G2", c("Z2B1", "Z2B2", "Z2B3"))),
    base_params()
  ),
  rm2_case(
    "zero_between_error", "grouped",
    list(gb("G1", c("W1B1", "W1B2", "W1B3")), gb("G2", c("W2B1", "W2B2", "W2B3"))),
    base_params()
  ),
  rm2_case(
    "single_subject_per_group", "grouped",
    list(gb("G1", c("S1B1", "S1B2")), gb("G2", c("S2B1", "S2B2"))),
    base_params()
  ),
  rm2_case(
    "three_between_groups_3x2", "grouped",
    list(gb("G1", c("T1B1", "T1B2")), gb("G2", c("T2B1", "T2B2")),
         gb("G3", c("T3B1", "T3B2"))),
    base_params()
  ),
  rm2_case(
    "near_collinear_sphericity", "grouped",
    list(gb("G1", c("NC1B1", "NC1B2", "NC1B3", "NC1B4")),
         gb("G2", c("NC2B1", "NC2B2", "NC2B3", "NC2B4"))),
    base_params()
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
