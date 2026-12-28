#!/usr/bin/env Rscript
# Generate golden expected values for two-way ANOVA (between-subjects factorial).
#
# Run from the repository root:
#   Rscript backend/tests/golden/two_way_anova/generate.R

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

sse_rank <- function(x, y) {
  if (ncol(x) == 0 || nrow(x) == 0) {
    return(list(sse = sum(y * y), rank = 0L))
  }
  q <- qr(x)
  r <- qr.resid(q, y)
  list(sse = sum(r * r), rank = as.integer(q$rank))
}

# Format a finite double the way Python's repr/str does: shortest decimal that
# round-trips to the same binary value. R's default formatting does not match,
# so we search precisions 1..17 and keep the shortest candidate that parses
# back to an identical double.
py_repr <- function(x) {
  if (is.null(x) || length(x) != 1 || is.na(x) || !is.finite(x)) return(NULL)
  x <- as.numeric(x)
  best <- NULL
  for (p in 1:17) {
    cand <- sprintf(paste0("%.", p, "g"), x)
    if (!grepl("[.eE]", cand)) cand <- paste0(cand, ".0")
    parsed <- suppressWarnings(as.numeric(cand))
    if (!is.na(parsed) && identical(parsed, x)) {
      if (is.null(best) || nchar(cand) < nchar(best)) best <- cand
    }
  }
  if (is.null(best)) best <- sprintf("%.17g", x)
  if (!grepl("[.eE]", best)) best <- paste0(best, ".0")
  best
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(seq_along(col_names), function(i) parse_column(data[[i]]))

case_specs <- list(
  list(name = "balanced 2x2", src = c(0, 1, 2, 3)),
  list(name = "unbalanced 2x2", src = c(4, 5, 6, 7)),
  list(name = "missing cell 2x2", src = c(8, 9, 10, 11))
)

tw_case <- function(name, src, params) {
  src <- as.integer(src)
  factor_a <- c("G1", "G2")
  factor_b <- c("A1", "A2")
  a_levels <- 2L
  b_levels <- 2L

  input_columns <- lapply(seq_along(src), function(i) {
    titles <- c("A1", "A2", "A1", "A2")
    groups <- c("G1", "G1", "G2", "G2")
    list(source_index = as.integer(src[i]), title = titles[i], group = groups[i])
  })

  cell_values <- list(list(list(), list()), list(list(), list()))
  cell_missing <- matrix(0L, a_levels, b_levels)
  cell_nonnum <- matrix(0L, a_levels, b_levels)
  for (ai in 0:1) {
    for (bi in 0:1) {
      idx <- ai * b_levels + bi + 1L
      ci <- src[idx] + 1L
      p <- parsed[[ci]]
      st <- p$status
      valid <- st == "numeric"
      cell_values[[ai + 1L]][[bi + 1L]] <- as.numeric(p$values[valid])
      cell_missing[ai + 1L, bi + 1L] <- as.integer(sum(st == "missing"))
      cell_nonnum[ai + 1L, bi + 1L] <- as.integer(sum(st == "non_numeric"))
    }
  }

  all_values <- unlist(cell_values)
  max_abs <- if (length(all_values)) max(abs(all_values)) else 0
  scale <- power_of_two_scale(max_abs)

  scaled_cells <- lapply(cell_values, function(row) {
    lapply(row, function(cell) as.numeric(cell) / scale)
  })

  y_values <- c()
  a_idx <- c()
  b_idx <- c()
  for (ai in 0:(a_levels - 1)) {
    for (bi in 0:(b_levels - 1)) {
      vals <- scaled_cells[[ai + 1L]][[bi + 1L]]
      for (v in vals) {
        y_values <- c(y_values, v)
        a_idx <- c(a_idx, ai)
        b_idx <- c(b_idx, bi)
      }
    }
  }
  y <- as.numeric(y_values)
  a <- as.integer(a_idx)
  b <- as.integer(b_idx)

  # design matrices
  if (length(y) >= 1) {
    cols <- list()
    cols[[1]] <- rep(1, length(y))
    for (level in 1:(a_levels - 1)) cols[[length(cols) + 1]] <- as.numeric(a == level)
    for (level in 1:(b_levels - 1)) cols[[length(cols) + 1]] <- as.numeric(b == level)
    for (ai in 1:(a_levels - 1)) {
      for (bi in 1:(b_levels - 1)) {
        cols[[length(cols) + 1]] <- as.numeric((a == ai) & (b == bi))
      }
    }
    x_full <- do.call(cbind, cols)
  } else {
    x_full <- matrix(0, nrow = 0, ncol = 1)
  }
  intercept_end <- 1L
  a_end <- intercept_end + (a_levels - 1L)
  b_end <- a_end + (b_levels - 1L)
  full_end <- b_end + (a_levels - 1L) * (b_levels - 1L)

  x0 <- x_full[, 1:intercept_end, drop = FALSE]
  xa <- x_full[, 1:a_end, drop = FALSE]
  xab <- x_full[, 1:b_end, drop = FALSE]
  xf <- x_full[, 1:full_end, drop = FALSE]

  fit <- NULL
  aov_tab <- NULL
  if (length(y) >= 1) {
    fit <- tryCatch(lm(y ~ A * B, data = data.frame(y = y, A = factor(a), B = factor(b))), error = function(e) NULL)
    if (!is.null(fit)) aov_tab <- tryCatch(anova(fit), error = function(e) NULL)
  }
  get_ss <- function(term) if (is.null(aov_tab) || !(term %in% rownames(aov_tab))) 0 else aov_tab[term, "Sum Sq"]
  get_df <- function(term) if (is.null(aov_tab) || !(term %in% rownames(aov_tab))) 0L else as.integer(aov_tab[term, "Df"])
  ss_a <- get_ss("A")
  ss_b <- get_ss("B")
  ss_ab <- get_ss("A:B")
  ss_resid <- get_ss("Residuals")
  ss_total <- ss_a + ss_b + ss_ab + ss_resid
  df_a <- get_df("A")
  df_b <- get_df("B")
  df_ab <- get_df("A:B")
  df_resid <- get_df("Residuals")
  df_total <- if (length(y) >= 1) length(y) - 1L else 0L

  ms_a <- if (df_a > 0) ss_a / df_a else NULL
  ms_b <- if (df_b > 0) ss_b / df_b else NULL
  ms_ab <- if (df_ab > 0) ss_ab / df_ab else NULL
  ms_resid <- if (df_resid > 0) ss_resid / df_resid else NULL

  f_a <- NULL; p_a <- NULL; f_b <- NULL; p_b <- NULL; f_ab <- NULL; p_ab <- NULL
  if (!is.null(ms_resid) && ms_resid > 0) {
    if (!is.null(ms_a) && df_a > 0) {
      f_a <- ms_a / ms_resid
      p_a <- pf(f_a, df_a, df_resid, lower.tail = FALSE)
    }
    if (!is.null(ms_b) && df_b > 0) {
      f_b <- ms_b / ms_resid
      p_b <- pf(f_b, df_b, df_resid, lower.tail = FALSE)
    }
    if (!is.null(ms_ab) && df_ab > 0) {
      f_ab <- ms_ab / ms_resid
      p_ab <- pf(f_ab, df_ab, df_resid, lower.tail = FALSE)
    }
  }

  partial_eta <- function(ss, df) {
    if (df <= 0 || df_resid <= 0) return(NULL)
    denom <- ss + ss_resid
    if (denom <= 0) return(NULL)
    ss / denom
  }

  # residuals
  if (length(y) >= 1) {
    resid <- if (!is.null(fit)) residuals(fit) else rep(0, length(y))
  } else {
    resid <- numeric(0)
  }
  resid <- as.numeric(resid)
  if (length(resid) == 0 || any(!is.finite(resid))) resid <- rep(0, length(y))
  residual_normality <- normality_result(resid)

  cell_arrays <- list()
  for (ai in 0:(a_levels - 1)) {
    for (bi in 0:(b_levels - 1)) {
      v <- scaled_cells[[ai + 1L]][[bi + 1L]]
      if (length(v) > 0) cell_arrays[[length(cell_arrays) + 1L]] <- as.numeric(v)
    }
  }
  homogeneity <- bartlett_result(cell_arrays)

  factor_a_means <- list()
  for (ai in 0:(a_levels - 1)) {
    vals <- unlist(scaled_cells[[ai + 1L]])
    factor_a_means[[ai + 1L]] <- if (length(vals) > 0) mean(vals) * scale else NULL
  }
  factor_b_means <- list()
  for (bi in 0:(b_levels - 1)) {
    vals <- c()
    for (ai in 0:(a_levels - 1)) vals <- c(vals, scaled_cells[[ai + 1L]][[bi + 1L]])
    factor_b_means[[bi + 1L]] <- if (length(vals) > 0) mean(vals) * scale else NULL
  }

  cell_summaries <- list()
  for (ai in 0:(a_levels - 1)) {
    for (bi in 0:(b_levels - 1)) {
      vals <- scaled_cells[[ai + 1L]][[bi + 1L]]
      n <- length(vals)
      notes <- if (cell_nonnum[ai + 1L, bi + 1L] > 0) {
        list(paste0(cell_nonnum[ai + 1L, bi + 1L], " non-numeric or non-finite cell(s) were ignored."))
      } else {
        list()
      }
      cell_summaries[[length(cell_summaries) + 1L]] <- list(
        factor_a_index = as.integer(ai),
        factor_a_level = factor_a[ai + 1L],
        factor_b_index = as.integer(bi),
        factor_b_level = factor_b[bi + 1L],
        n = as.integer(n),
        missing = as.integer(cell_missing[ai + 1L, bi + 1L]),
        non_numeric = as.integer(cell_nonnum[ai + 1L, bi + 1L]),
        mean = finite_or_null(if (n >= 1) mean(vals) * scale else NULL),
        sd = finite_or_null(if (n >= 2) sd(vals) * scale else NULL),
        notes = notes
      )
    }
  }

  effects <- list(
    list(source = "Factor A", ss = finite_or_null(ss_a * scale * scale), df = as.numeric(df_a),
         ms = finite_or_null(if (!is.null(ms_a)) ms_a * scale * scale else NULL),
         statistic = finite_or_null(f_a), p_value = finite_or_null(p_a),
         partial_eta_squared = finite_or_null(partial_eta(ss_a, df_a))),
    list(source = "Factor B", ss = finite_or_null(ss_b * scale * scale), df = as.numeric(df_b),
         ms = finite_or_null(if (!is.null(ms_b)) ms_b * scale * scale else NULL),
         statistic = finite_or_null(f_b), p_value = finite_or_null(p_b),
         partial_eta_squared = finite_or_null(partial_eta(ss_b, df_b))),
    list(source = "A x B interaction", ss = finite_or_null(ss_ab * scale * scale), df = as.numeric(df_ab),
         ms = finite_or_null(if (!is.null(ms_ab)) ms_ab * scale * scale else NULL),
         statistic = finite_or_null(f_ab), p_value = finite_or_null(p_ab),
         partial_eta_squared = finite_or_null(partial_eta(ss_ab, df_ab))),
    list(source = "Residual", ss = finite_or_null(ss_resid * scale * scale), df = as.numeric(df_resid),
         ms = finite_or_null(if (!is.null(ms_resid)) ms_resid * scale * scale else NULL),
         statistic = NULL, p_value = NULL, partial_eta_squared = NULL),
    list(source = "Total", ss = finite_or_null(ss_total * scale * scale), df = as.numeric(df_total),
         ms = NULL, statistic = NULL, p_value = NULL, partial_eta_squared = NULL)
  )

  decision <- function(p) if (p <= params$alpha) "significant" else "not significant"
  parts <- c(paste0("Two-way ANOVA with Factor A (", paste(factor_a, collapse = ", "), ") and Factor B (", paste(factor_b, collapse = ", "), ")."))
  fmt <- function(x) sprintf("%.13g", x)
  if (!is.null(f_a) && !is.null(p_a)) {
    parts <- c(parts, paste0("Factor A: F = ", fmt(f_a), ", p = ", fmt(p_a), ", partial eta squared = ", fmt(partial_eta(ss_a, df_a)), ", ", decision(p_a), " at alpha ", fmt(params$alpha), "."))
  }
  if (!is.null(f_b) && !is.null(p_b)) {
    parts <- c(parts, paste0("Factor B: F = ", fmt(f_b), ", p = ", fmt(p_b), ", partial eta squared = ", fmt(partial_eta(ss_b, df_b)), ", ", decision(p_b), " at alpha ", fmt(params$alpha), "."))
  }
  if (!is.null(f_ab) && !is.null(p_ab)) {
    parts <- c(parts, paste0("A x B interaction: F = ", fmt(f_ab), ", p = ", fmt(p_ab), ", partial eta squared = ", fmt(partial_eta(ss_ab, df_ab)), ", ", decision(p_ab), " at alpha ", fmt(params$alpha), "."))
  }
  summary_text <- paste(parts, collapse = " ")

  list(
    name = name,
    params = params,
    expected_kind = "grouped",
    input_columns = input_columns,
    factor_a_levels = factor_a,
    factor_b_levels = factor_b,
    factor_a_means = lapply(factor_a_means, finite_or_null),
    factor_b_means = lapply(factor_b_means, finite_or_null),
    cell_summaries = cell_summaries,
    effects = effects,
    residual_normality = residual_normality,
    homogeneity = homogeneity,
    checks_count = 6L,
    summary = summary_text
  )
}

params_default <- function(alpha = 0.05) list(alpha = alpha)

cases <- list()
for (spec in case_specs) {
  cases[[length(cases) + 1L]] <- tw_case(spec$name, spec$src, params_default())
}

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
