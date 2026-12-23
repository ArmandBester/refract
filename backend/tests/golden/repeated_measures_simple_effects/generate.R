#!/usr/bin/env Rscript
# Generate golden expected values for repeated-measures simple-effects post-hoc
# tests (mixed design: between-subjects factor A, within-subjects factor B).
#
# Run from the repository root:
#   Rscript backend/tests/golden/repeated_measures_simple_effects/generate.R
#
# Base R only (R 4.6.2):
#   - aov(y ~ condition + Error(subject)) for Factor B simple main effects
#     within each Factor A group (one-way repeated-measures ANOVA);
#   - aov(y ~ A) for Factor A simple main effects at each Factor B level;
#   - t.test(x, y, paired = TRUE) for within-group Factor B comparisons;
#   - t.test(x, y, var.equal = TRUE) for between-group Factor A comparisons;
#   - p.adjust() / the BKY implementation from the multiple-t generator for
#     p-value adjustment within each simple-effect family;
#   - uniroot() on pt(..., ncp = ) for noncentral-t confidence intervals of
#     paired d_z and Hedges' g.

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
      for (i in seq_along(x)) parts[i] <- paste0(jstr(names(x)[i]), ":", to_json(x[[i]]))
      return(paste0("{", paste(parts, collapse = ","), "}"))
    }
    if (length(x) == 0) return("[]")
    parts <- vapply(x, to_json, character(1))
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
  if (length(x) == 0) return("null")
  if (is.character(x)) {
    if (length(x) == 1) return(jstr(x))
    return(paste0("[", paste(vapply(x, jstr, character(1)), collapse = ","), "]"))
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
    if (at_zero[i]) { out[i] <- 0; next }
    if (!at_one[i]) { out[i] <- 1; next }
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
  if (method == "none") return(p)
  if (method == "holm") return(stats::p.adjust(p, method = "holm"))
  if (method == "bonferroni") return(stats::p.adjust(p, method = "bonferroni"))
  if (method == "benjamini_hochberg") return(bh_adjust(p))
  if (method == "benjamini_krieger_yekutieli") return(bky_adjust(p))
  stop("unsupported adjustment")
}

solve_ncp <- function(t_stat, df, target) {
  f <- function(ncp) stats::pt(t_stat, df, ncp = ncp) - target
  lo <- -1
  hi <- 1
  while (f(lo) <= 0 && lo > -1e4) lo <- lo * 2
  while (f(hi) >= 0 && hi < 1e4) hi <- hi * 2
  if (f(lo) <= 0 || f(hi) >= 0) return(NULL)
  tryCatch(stats::uniroot(f, c(lo, hi), tol = 1e-12)$root, error = function(e) NULL)
}

ncp_interval <- function(t_stat, df, conf_level) {
  alpha <- 1 - conf_level
  lo <- solve_ncp(t_stat, df, 1 - alpha / 2)
  hi <- solve_ncp(t_stat, df, alpha / 2)
  list(lower = finite_or_null(lo), upper = finite_or_null(hi))
}

hedges_g <- function(mean_diff, n_a, n_b, var_a, var_b, conf_level) {
  if (n_a < 2 || n_b < 2) return(list(g = NULL, lower = NULL, upper = NULL))
  df <- n_a + n_b - 2
  pooled <- ((n_a - 1) * var_a + (n_b - 1) * var_b) / df
  if (!is.finite(pooled) || pooled <= 0) return(list(g = NULL, lower = NULL, upper = NULL))
  d <- mean_diff / sqrt(pooled)
  correction <- 1 - 3 / (4 * df - 1)
  g <- d * correction
  n_eff <- n_a * n_b / (n_a + n_b)
  bounds <- ncp_interval(d * sqrt(n_eff), df, conf_level)
  list(
    g = finite_or_null(g),
    lower = if (is.null(bounds$lower)) NULL else finite_or_null(bounds$lower / sqrt(n_eff) * correction),
    upper = if (is.null(bounds$upper)) NULL else finite_or_null(bounds$upper / sqrt(n_eff) * correction)
  )
}

empty_paired <- function(n, note = NULL) {
  list(available = FALSE, n_pairs = as.integer(n), mean_difference = NULL,
       ci_lower = NULL, ci_upper = NULL, statistic = NULL, df = NULL,
       p_value = NULL, effect_size = NULL, effect_size_ci_lower = NULL,
       effect_size_ci_upper = NULL, note = note)
}

paired_comparison <- function(x, y, conf_level) {
  n <- length(x)
  if (n < 2) return(empty_paired(n, "Requires at least 2 complete pairs"))
  differences <- x - y
  sd_diff <- stats::sd(differences)
  if (is.na(sd_diff) || !is.finite(sd_diff) || sd_diff == 0) {
    return(empty_paired(n, "All paired differences are identical; the t statistic is undefined"))
  }
  tt <- stats::t.test(x, y, paired = TRUE, conf.level = conf_level)
  bounds <- ncp_interval(unname(tt$statistic), unname(tt$parameter), conf_level)
  ci <- as.numeric(tt$conf.int)
  root_n <- sqrt(n)
  list(
    available = TRUE,
    n_pairs = as.integer(n),
    mean_difference = finite_or_null(mean(differences)),
    ci_lower = finite_or_null(ci[1]),
    ci_upper = finite_or_null(ci[2]),
    statistic = finite_or_null(unname(tt$statistic)),
    df = finite_or_null(unname(tt$parameter)),
    p_value = tt$p.value,
    effect_size = finite_or_null(mean(differences) / sd_diff),
    effect_size_ci_lower = if (is.null(bounds$lower)) NULL else finite_or_null(bounds$lower / root_n),
    effect_size_ci_upper = if (is.null(bounds$upper)) NULL else finite_or_null(bounds$upper / root_n),
    note = NULL
  )
}

empty_unpaired <- function(n_a, n_b, note = NULL) {
  list(available = FALSE, n_a = as.integer(n_a), n_b = as.integer(n_b),
       mean_difference = NULL, ci_lower = NULL, ci_upper = NULL,
       statistic = NULL, df = NULL, p_value = NULL, effect_size = NULL,
       effect_size_ci_lower = NULL, effect_size_ci_upper = NULL, note = note)
}

unpaired_comparison <- function(x, y, conf_level) {
  n_a <- length(x)
  n_b <- length(y)
  if (n_a < 2 || n_b < 2) {
    return(empty_unpaired(n_a, n_b, "Requires at least 2 complete subjects in each Factor A group"))
  }
  var_x <- stats::var(x)
  var_y <- stats::var(y)
  df <- n_a + n_b - 2
  pooled <- ((n_a - 1) * var_x + (n_b - 1) * var_y) / df
  se <- sqrt(pooled * (1 / n_a + 1 / n_b))
  if (!is.finite(se) || se <= 0) {
    return(empty_unpaired(n_a, n_b, "Pooled standard error is zero; the t statistic is undefined"))
  }
  tt <- stats::t.test(x, y, var.equal = TRUE, conf.level = conf_level)
  ci <- as.numeric(tt$conf.int)
  mean_diff <- mean(x) - mean(y)
  effect <- hedges_g(mean_diff, n_a, n_b, var_x, var_y, conf_level)
  list(
    available = TRUE,
    n_a = as.integer(n_a),
    n_b = as.integer(n_b),
    mean_difference = finite_or_null(mean_diff),
    ci_lower = finite_or_null(ci[1]),
    ci_upper = finite_or_null(ci[2]),
    statistic = finite_or_null(unname(tt$statistic)),
    df = finite_or_null(unname(tt$parameter)),
    p_value = tt$p.value,
    effect_size = effect$g,
    effect_size_ci_lower = effect$lower,
    effect_size_ci_upper = effect$upper,
    note = NULL
  )
}

adjust_family <- function(family, method, alpha) {
  if (length(family) == 0) return(family)
  idx <- which(vapply(family, function(item) isTRUE(item$available), logical(1)))
  if (length(idx) == 0) return(family)
  raw <- vapply(family[idx], function(item) item$p_value, numeric(1))
  adjusted <- adjust_p(raw, method)
  for (k in seq_along(idx)) {
    family[[idx[k]]]$p_adjusted <- adjusted[k]
    family[[idx[k]]]$rejected <- adjusted[k] <= alpha
  }
  family
}

simple_effect_b <- function(Y, b) {
  n <- nrow(Y)
  grand <- mean(Y)
  column_means <- colMeans(Y)
  ss_between <- n * sum((column_means - grand)^2)
  ss_total <- sum((Y - grand)^2)
  resid_month <- sweep(sweep(Y, 1, rowMeans(Y), "-"), 2, column_means, "-") + grand
  ss_error <- sum(resid_month^2)
  df1 <- b - 1
  df2 <- max(n - 1, 0) * (b - 1)
  note <- NULL
  statistic <- NULL
  p_value <- NULL
  eta <- NULL
  if (n < 2) {
    ss_error <- 0
    note <- "At least two complete subjects are required for the within-subject simple effect"
  } else if (ss_error <= 1e-12 * ss_total) {
    ss_error <- 0
    note <- "Within-subject error variance is zero; F is undefined"
  } else {
    long <- data.frame(
      subject = factor(rep(seq_len(n), each = b)),
      condition = factor(rep(seq_len(b), times = n), levels = seq_len(b)),
      y = as.vector(t(Y))
    )
    fit <- tryCatch(stats::aov(y ~ condition + Error(subject), data = long), error = function(e) NULL)
    stratum <- if (is.null(fit)) NULL else tryCatch(summary(fit)[["Error: Within"]][[1]], error = function(e) NULL)
    if (!is.null(stratum)) {
      statistic <- finite_or_null(stratum["condition", "F value"])
      p_value <- finite_or_null(stratum["condition", "Pr(>F)"])
    }
    if (is.null(statistic) || is.null(p_value)) {
      ms_between <- ss_between / df1
      ms_error <- ss_error / df2
      if (is.finite(ms_error) && ms_error > 0) {
        f_value <- ms_between / ms_error
        p_candidate <- stats::pf(f_value, df1, df2, lower.tail = FALSE)
        if (is.finite(f_value) && is.finite(p_candidate)) {
          statistic <- finite_or_null(f_value)
          p_value <- finite_or_null(min(1, max(0, p_candidate)))
        }
      }
    }
    if (is.null(statistic) || is.null(p_value)) {
      note <- "The within-subject simple effect is not computable for these data"
      statistic <- NULL
      p_value <- NULL
    } else if (ss_between + ss_error > 0) {
      eta <- finite_or_null(ss_between / (ss_between + ss_error))
    }
  }
  list(
    available = !is.null(statistic) && !is.null(p_value),
    n = as.integer(n),
    ss_between = finite_or_null(ss_between),
    ss_error = finite_or_null(ss_error),
    df1 = as.integer(df1),
    df2 = as.integer(df2),
    statistic = statistic,
    p_value = if (is.null(p_value)) NULL else finite_or_null(min(1, max(0, p_value))),
    partial_eta_squared = eta,
    note = note
  )
}

simple_effect_a <- function(columns, sizes) {
  a <- length(columns)
  values <- unlist(columns, use.names = FALSE)
  n_total <- length(values)
  group_means <- vapply(columns, mean, numeric(1))
  grand <- mean(values)
  ss_between <- sum(sizes * (group_means - grand)^2)
  ss_error <- sum(vapply(seq_len(a), function(g) sum((columns[[g]] - group_means[g])^2), numeric(1)))
  ss_total <- sum((values - grand)^2)
  df1 <- a - 1
  df2 <- max(n_total - a, 0)
  note <- NULL
  statistic <- NULL
  p_value <- NULL
  eta <- NULL
  if (n_total - a <= 0) {
    note <- "More complete subjects than Factor A groups are required for the between-subjects simple effect"
  } else if (ss_error <= 1e-12 * ss_total) {
    ss_error <- 0
    note <- "Between-subjects error variance is zero; F is undefined"
  } else {
    long <- data.frame(
      A = factor(rep(seq_len(a), times = sizes), levels = seq_len(a)),
      y = values
    )
    fit <- tryCatch(stats::aov(y ~ A, data = long), error = function(e) NULL)
    tbl <- if (is.null(fit)) NULL else tryCatch(summary(fit)[[1]], error = function(e) NULL)
    if (!is.null(tbl) && "A" %in% rownames(tbl)) {
      statistic <- finite_or_null(tbl["A", "F value"])
      p_value <- finite_or_null(tbl["A", "Pr(>F)"])
    }
    if (is.null(statistic) || is.null(p_value)) {
      ms_between <- ss_between / df1
      ms_error <- ss_error / df2
      if (is.finite(ms_error) && ms_error > 0) {
        f_value <- ms_between / ms_error
        p_candidate <- stats::pf(f_value, df1, df2, lower.tail = FALSE)
        if (is.finite(f_value) && is.finite(p_candidate)) {
          statistic <- finite_or_null(f_value)
          p_value <- finite_or_null(min(1, max(0, p_candidate)))
        }
      }
    }
    if (is.null(statistic) || is.null(p_value)) {
      note <- "The between-subjects simple effect is not computable for these data"
      statistic <- NULL
      p_value <- NULL
    } else if (ss_between + ss_error > 0) {
      eta <- finite_or_null(ss_between / (ss_between + ss_error))
    }
  }
  list(
    available = !is.null(statistic) && !is.null(p_value),
    n_total = as.integer(n_total),
    ss_between = finite_or_null(ss_between),
    ss_error = finite_or_null(ss_error),
    df1 = as.integer(df1),
    df2 = as.integer(df2),
    statistic = statistic,
    p_value = if (is.null(p_value)) NULL else finite_or_null(min(1, max(0, p_value))),
    partial_eta_squared = eta,
    note = note
  )
}

simple_case <- function(name, kind, group_specs, params) {
  a <- length(group_specs)
  n_rows <- nrow(data)
  alpha <- params$alpha
  conf_level <- params$confidence_level
  adjustment <- params$adjustment
  input_columns <- list()
  groups <- list()
  factor_a_levels <- character(0)
  factor_b_levels <- character(0)
  group_cols <- list()
  new_idx <- 0L
  for (gi in seq_along(group_specs)) {
    g <- group_specs[[gi]]
    factor_a_levels <- c(factor_a_levels, g$title)
    b_titles <- vapply(g$b, function(x) x[[1]], character(1))
    b_cols <- vapply(g$b, function(x) x[[2]], character(1))
    if (gi == 1L) factor_b_levels <- b_titles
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
  }
  b <- length(factor_b_levels)

  parsed_groups <- lapply(group_cols, function(cols) lapply(cols, function(col) parsed[[col]]))
  Y_list <- vector("list", a)
  group_sizes <- integer(a)
  rows_groups <- vector("list", a)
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
    if (ng == 0L) stop("golden case has a group with no complete subjects")
    Y <- matrix(NA_real_, nrow = ng, ncol = b)
    for (bi in seq_len(b)) Y[, bi] <- pg[[bi]]$values[used]
    Y_list[[gi]] <- Y
    group_sizes[gi] <- ng
    rows_groups[[gi]] <- list(
      factor_a_index = as.integer(gi - 1L),
      title = factor_a_levels[gi],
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

  simple_effects_b <- vector("list", a)
  for (gi in seq_len(a)) {
    effect <- simple_effect_b(Y_list[[gi]], b)
    simple_effects_b[[gi]] <- c(
      list(factor_a_index = as.integer(gi - 1L), factor_a_level = factor_a_levels[gi]),
      effect
    )
  }
  simple_effects_a <- vector("list", b)
  for (bi in seq_len(b)) {
    columns <- lapply(seq_len(a), function(gi) Y_list[[gi]][, bi])
    effect <- simple_effect_a(columns, group_sizes)
    simple_effects_a[[bi]] <- c(
      list(factor_b_index = as.integer(bi - 1L), factor_b_level = factor_b_levels[bi]),
      effect
    )
  }

  within_comparisons <- list()
  for (gi in seq_len(a)) {
    Y <- Y_list[[gi]]
    ng <- nrow(Y)
    family <- list()
    for (ai in seq_len(b - 1L)) {
      for (bi in (ai + 1L):b) {
        test <- paired_comparison(Y[, ai], Y[, bi], conf_level)
        family[[length(family) + 1L]] <- c(
          list(
            factor_a_index = as.integer(gi - 1L),
            factor_a_level = factor_a_levels[gi],
            factor_b_a_index = as.integer(ai - 1L),
            factor_b_b_index = as.integer(bi - 1L),
            factor_b_a_level = factor_b_levels[ai],
            factor_b_b_level = factor_b_levels[bi]
          ),
          test,
          list(p_adjusted = NULL, rejected = NULL)
        )
      }
    }
    family <- adjust_family(family, adjustment, alpha)
    within_comparisons <- c(within_comparisons, family)
  }

  between_comparisons <- list()
  for (bi in seq_len(b)) {
    family <- list()
    for (ga in seq_len(a - 1L)) {
      for (gb in (ga + 1L):a) {
        test <- unpaired_comparison(Y_list[[ga]][, bi], Y_list[[gb]][, bi], conf_level)
        family[[length(family) + 1L]] <- c(
          list(
            factor_b_index = as.integer(bi - 1L),
            factor_b_level = factor_b_levels[bi],
            factor_a_a_index = as.integer(ga - 1L),
            factor_a_b_index = as.integer(gb - 1L),
            factor_a_a_level = factor_a_levels[ga],
            factor_a_b_level = factor_a_levels[gb]
          ),
          test,
          list(p_adjusted = NULL, rejected = NULL)
        )
      }
    }
    family <- adjust_family(family, adjustment, alpha)
    between_comparisons <- c(between_comparisons, family)
  }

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
      subjects_used = as.integer(total_used),
      excluded_rows = as.integer(total_excl),
      excluded_missing_cells = as.integer(total_miss),
      excluded_non_numeric_cells = as.integer(total_nonnum),
      groups = rows_groups
    ),
    simple_effects_b = simple_effects_b,
    simple_effects_a = simple_effects_a,
    within_comparisons = within_comparisons,
    between_comparisons = between_comparisons
  )
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(col_names, function(name) parse_column(data[[name]]))
names(parsed) <- col_names

base_params <- function(adjustment = "holm", alpha = 0.05, confidence_level = 0.95) {
  list(adjustment = adjustment, alpha = alpha, confidence_level = confidence_level)
}
gb <- function(title, cols) {
  list(title = title, b = lapply(seq_along(cols), function(i) list(paste0("B", i), cols[[i]])))
}

cases <- list(
  simple_case(
    "balanced_2x3_holm", "grouped",
    list(gb("G1", c("C1B1", "C1B2", "C1B3")), gb("G2", c("C2B1", "C2B2", "C2B3"))),
    base_params()
  ),
  simple_case(
    "unbalanced_2x3_holm", "grouped",
    list(gb("G1", c("U1B1", "U1B2", "U1B3")), gb("G2", c("U2B1", "U2B2", "U2B3"))),
    base_params()
  ),
  simple_case(
    "three_groups_3x3_bh", "grouped",
    list(gb("G1", c("T1B1", "T1B2", "T1B3")), gb("G2", c("T2B1", "T2B2", "T2B3")),
         gb("G3", c("T3B1", "T3B2", "T3B3"))),
    base_params(adjustment = "benjamini_hochberg")
  ),
  simple_case(
    "three_groups_3x2_bonferroni", "grouped",
    list(gb("G1", c("Q1B1", "Q1B2")), gb("G2", c("Q2B1", "Q2B2")),
         gb("G3", c("Q3B1", "Q3B2"))),
    base_params(adjustment = "bonferroni")
  ),
  simple_case(
    "balanced_2x3_bky", "grouped",
    list(gb("G1", c("C1B1", "C1B2", "C1B3")), gb("G2", c("C2B1", "C2B2", "C2B3"))),
    base_params(adjustment = "benjamini_krieger_yekutieli")
  ),
  simple_case(
    "balanced_2x3_none", "grouped",
    list(gb("G1", c("C1B1", "C1B2", "C1B3")), gb("G2", c("C2B1", "C2B2", "C2B3"))),
    base_params(adjustment = "none")
  ),
  simple_case(
    "balanced_2x3_alpha01_conf90", "grouped",
    list(gb("G1", c("C1B1", "C1B2", "C1B3")), gb("G2", c("C2B1", "C2B2", "C2B3"))),
    base_params(alpha = 0.01, confidence_level = 0.90)
  ),
  simple_case(
    "missing_and_mixed_rows", "grouped",
    list(gb("G1", c("M1B1", "M1B2", "M1B3")), gb("G2", c("M2B1", "M2B2", "M2B3"))),
    base_params()
  ),
  simple_case(
    "negative_values", "grouped",
    list(gb("G1", c("N1B1", "N1B2", "N1B3")), gb("G2", c("N2B1", "N2B2", "N2B3"))),
    base_params()
  ),
  simple_case(
    "zero_within_error_one_group", "grouped",
    list(gb("G1", c("Z1B1", "Z1B2", "Z1B3")), gb("G2", c("Z2B1", "Z2B2", "Z2B3"))),
    base_params()
  ),
  simple_case(
    "single_subject_in_one_group", "grouped",
    list(gb("G1", c("S1B1", "S1B2")), gb("G2", c("S2B1", "S2B2"))),
    base_params()
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
