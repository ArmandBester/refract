#!/usr/bin/env Rscript
# Generate golden expected values for Slice 15 Dunn post-hoc comparisons.
#
# Run from the repository root:
#   Rscript backend/tests/golden/dunn_posthoc/generate.R
#
# Reference implementation: CRAN package dunn.test 1.4.3 (dunn.test() with
# method = "none", altp = TRUE) for the pairwise Z statistics and two-sided raw
# normal p-values, and base R 4.6.2 p.adjust() for Holm, Bonferroni, and
# Benjamini-Hochberg adjusted p-values. The package is installed only in the
# fixture-generation environment; it is not a Refract runtime dependency.
# Benjamini-Krieger-Yekutieli (2006) uses the published two-stage adaptive BH
# procedure, with adjusted p-values defined as the smallest q rejecting each
# comparison (70 bisection iterations), matching the multiple-t-test fixture.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

suppressPackageStartupMessages(library(dunn.test))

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

adjust_p <- function(p, method) {
  if (length(p) == 0) return(numeric(0))
  if (method == "bonferroni") {
    return(as.numeric(stats::p.adjust(p, method = "bonferroni")))
  }
  if (method == "holm") {
    return(as.numeric(stats::p.adjust(p, method = "holm")))
  }
  if (method == "benjamini_hochberg") {
    return(as.numeric(stats::p.adjust(p, method = "BH")))
  }
  if (method == "benjamini_krieger_yekutieli") {
    bh <- as.numeric(stats::p.adjust(p, method = "BH"))
    out <- numeric(length(p))
    mask_at <- function(q) {
      q1 <- q / (1 + q)
      r1 <- sum(bh <= q1)
      m0 <- max(1, length(p) - r1)
      q2 <- q1 * length(p) / m0
      bh <= q2
    }
    at_zero <- mask_at(0)
    at_one <- mask_at(1)
    for (i in seq_along(p)) {
      if (at_zero[i]) {
        out[i] <- 0
      } else if (!at_one[i]) {
        out[i] <- 1
      } else {
        lo <- 0
        hi <- 1
        for (iter in 1:70) {
          mid <- (lo + hi) / 2
          if (mask_at(mid)[i]) hi <- mid else lo <- mid
        }
        out[i] <- hi
      }
    }
    return(out)
  }
  stop("unsupported adjustment")
}

dunn_pair_statistics <- function(values, present) {
  if (sum(present) < 2) {
    return(list(available = FALSE, z = numeric(0), p = numeric(0),
                note = "At least two groups are required"))
  }
  xs <- values[present]
  res <- tryCatch(
    dunn.test::dunn.test(
      x = xs,
      method = "none",
      kw = FALSE,
      table = FALSE,
      list = FALSE,
      interpret = FALSE,
      altp = TRUE
    ),
    error = function(e) e
  )
  if (inherits(res, "error")) {
    return(list(available = FALSE, z = numeric(0), p = numeric(0),
                note = conditionMessage(res)))
  }
  list(
    available = TRUE,
    comparisons = as.character(res$comparisons),
    z = as.numeric(res$Z),
    p = as.numeric(res$altP),
    note = NULL
  )
}

dunn_case <- function(name, kind, source_groups, params) {
  input_columns <- list()
  groups <- list()
  values <- list()
  parsed_list_by_group <- list()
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
    values[[gi]] <- unlist(lapply(parsed_list, function(p) p$x), use.names = FALSE)
    parsed_list_by_group[[gi]] <- parsed_list
  }

  ns <- vapply(values, length, integer(1))
  k <- length(values)
  N <- as.integer(sum(ns))
  all_values <- unlist(values, use.names = FALSE)
  ranks <- if (N > 0) rank(all_values, ties.method = "average") else numeric(0)
  tie_counts <- if (N > 0) as.numeric(table(all_values)) else numeric(0)
  ties_present <- any(tie_counts > 1)
  tie_term <- if (length(tie_counts) > 0) sum(tie_counts^3 - tie_counts) else 0
  correction <- if (N >= 2) 1 - tie_term / (N^3 - N) else NULL

  rank_sums <- rep(NA_real_, k)
  mean_ranks <- rep(NA_real_, k)
  offset <- 0L
  for (gi in seq_len(k)) {
    if (ns[gi] > 0) {
      r <- ranks[(offset + 1L):(offset + ns[gi])]
      rank_sums[gi] <- sum(r)
      mean_ranks[gi] <- mean(r)
      offset <- offset + ns[gi]
    }
  }

  summaries <- list()
  for (gi in seq_len(k)) {
    g <- source_groups[[gi]]
    x <- values[[gi]]
    parsed_list <- parsed_list_by_group[[gi]]
    summaries[[gi]] <- list(
      group_index = as.integer(gi - 1L),
      title = g$title,
      column_indices = groups[[gi]]$column_indices,
      n = as.integer(length(x)),
      missing = as.integer(sum(vapply(parsed_list, function(p) p$missing, numeric(1)))),
      non_numeric = as.integer(sum(vapply(parsed_list, function(p) p$non_numeric, numeric(1)))),
      mean = finite_or_null(if (length(x) >= 1) mean(x) else NULL),
      sd = finite_or_null(if (length(x) >= 2) sd(x) else NULL),
      median = finite_or_null(if (length(x) >= 1) median(x) else NULL),
      rank_sum = finite_or_null(if (ns[gi] > 0) rank_sums[gi] else NULL),
      mean_rank = finite_or_null(if (ns[gi] > 0) mean_ranks[gi] else NULL)
    )
  }

  present <- ns > 0
  pair_stats <- dunn_pair_statistics(values, present)
  nonempty_orig <- which(present)
  z_map <- stats::setNames(pair_stats$z, pair_stats$comparisons)
  p_map <- stats::setNames(pair_stats$p, pair_stats$comparisons)

  pairs <- list()
  for (a in seq_len(k - 1L)) {
    for (b in (a + 1L):k) {
      pairs[[length(pairs) + 1L]] <- c(a, b)
    }
  }

  comparisons <- list()
  for (ci in seq_along(pairs)) {
    a <- pairs[[ci]][1]
    b <- pairs[[ci]][2]
    available <- FALSE
    note <- NULL
    z_value <- NULL
    p_value <- NULL
    mean_rank_difference <- NULL

    if (ns[a] == 0L || ns[b] == 0L) {
      note <- "Every group requires at least one numeric value"
    } else if (N < 2L) {
      note <- "At least two observations are required"
    } else if (is.null(correction) || !is.finite(correction) || correction <= 0) {
      note <- "All values are tied; Dunn comparisons are undefined"
    } else if (!isTRUE(pair_stats$available)) {
      note <- "Dunn comparison statistic is not computable"
    } else {
      sa <- match(a, nonempty_orig)
      sb <- match(b, nonempty_orig)
      key <- paste0(sa, " - ", sb)
      z <- unname(z_map[key])
      p <- unname(p_map[key])
      if (is.null(z) || is.null(p) || is.na(z) || is.na(p) ||
          !is.finite(z) || !is.finite(p)) {
        note <- "Dunn comparison statistic is not computable"
      } else {
        available <- TRUE
        z_value <- finite_or_null(z)
        p_value <- finite_or_null(min(1, max(0, p)))
        mean_rank_difference <- finite_or_null(mean_ranks[a] - mean_ranks[b])
      }
    }

    comparisons[[ci]] <- list(
      comparison_index = as.integer(ci - 1L),
      group_a_index = as.integer(a - 1L),
      group_b_index = as.integer(b - 1L),
      group_a_title = source_groups[[a]]$title,
      group_b_title = source_groups[[b]]$title,
      available = available,
      z_value = z_value,
      p_value = p_value,
      adjusted_p_value = NULL,
      mean_rank_difference = mean_rank_difference,
      raw_rejected = NULL,
      rejected = NULL,
      note = note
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
  for (j in seq_along(available_idx)) {
    ci <- available_idx[j]
    comparisons[[ci]]$adjusted_p_value <- finite_or_null(adjusted[j])
    comparisons[[ci]]$raw_rejected <- comparisons[[ci]]$p_value <= params$alpha
    comparisons[[ci]]$rejected <- adjusted[j] <= params$alpha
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
    ),
    total_n = as.integer(N),
    num_groups = as.integer(k),
    ties_present = ties_present,
    tie_correction = finite_or_null(correction)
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

base_params <- function(alpha = 0.05, adjustment = "holm") {
  list(alpha = alpha, adjustment = adjustment)
}

cases <- list(
  dunn_case(
    "three_groups_holm", "column",
    column_groups(c("Low", "Mid", "Near")), base_params()
  ),
  dunn_case(
    "three_groups_bonferroni_alpha01", "column",
    column_groups(c("Low", "Mid", "High")),
    base_params(alpha = 0.01, adjustment = "bonferroni")
  ),
  dunn_case(
    "three_groups_bh", "column",
    column_groups(c("Low", "Mid", "Near")),
    base_params(adjustment = "benjamini_hochberg")
  ),
  dunn_case(
    "three_groups_bky", "column",
    column_groups(c("Low", "Mid", "High")),
    base_params(adjustment = "benjamini_krieger_yekutieli")
  ),
  dunn_case(
    "tied_groups_holm", "column",
    column_groups(c("Tied1", "Tied2", "Tied3")), base_params()
  ),
  dunn_case(
    "negative_groups_bonferroni", "column",
    column_groups(c("NegA", "NegB")),
    base_params(adjustment = "bonferroni")
  ),
  dunn_case(
    "mixed_cells_bh", "column",
    column_groups(c("Low", "MixedA", "MixedB")),
    base_params(adjustment = "benjamini_hochberg")
  ),
  dunn_case(
    "single_value_group_holm", "column",
    column_groups(c("Low", "Mid", "Single")), base_params()
  ),
  dunn_case(
    "unavailable_empty_group_holm", "column",
    column_groups(c("Low", "Mid", "Blanks")), base_params()
  ),
  dunn_case(
    "all_tied_unavailable_holm", "column",
    column_groups(c("Constant1", "ConstantSame")), base_params()
  ),
  dunn_case(
    "constant_groups_available_bonferroni", "column",
    column_groups(c("Constant1", "Constant2")),
    base_params(adjustment = "bonferroni")
  ),
  dunn_case(
    "constant_plus_varied_bh", "column",
    column_groups(c("Constant1", "Low", "Mid")),
    base_params(adjustment = "benjamini_hochberg")
  ),
  dunn_case(
    "grouped_pooling_holm", "grouped",
    list(
      list(title = "Pool A", columns = c("Low", "Tied1")),
      list(title = "Pool B", columns = c("Mid", "Tied2")),
      list(title = "Pool C", columns = c("Near", "Tied3"))
    ),
    base_params()
  ),
  dunn_case(
    "grouped_partial_empty_bh", "grouped",
    list(
      list(title = "Set A", columns = c("Low", "Mid")),
      list(title = "Set B", columns = c("Single", "Blanks")),
      list(title = "Set C", columns = c("NegA", "NegB"))
    ),
    base_params(adjustment = "benjamini_hochberg")
  ),
  dunn_case(
    "grouped_empty_group_holm", "grouped",
    list(
      list(title = "Pool A", columns = c("Low", "Mid")),
      list(title = "Pool B", columns = c("Blanks")),
      list(title = "Pool C", columns = c("High", "Tied1"))
    ),
    base_params()
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
