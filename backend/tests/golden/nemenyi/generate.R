#!/usr/bin/env Rscript
# Generate golden expected values for Nemenyi all-pairs comparisons.
#
# Run from the repository root:
#   Rscript backend/tests/golden/nemenyi/generate.R
#
# Base R only (R 4.6.2): ptukey() for Nemenyi p-values. Group summaries use
# mean(), sd(), and median(). Within-block ranks use rank().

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

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))
col_names <- names(data)
parsed <- lapply(col_names, function(name) parse_column(data[[name]]))
names(parsed) <- col_names

nemenyi_case <- function(name, kind, group_specs, params) {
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

  rank_sums <- rep(NA_real_, k)
  mean_ranks <- rep(NA_real_, k)
  ties_present <- FALSE
  if (n >= 1L) {
    ranks_matrix <- matrix(0, nrow = n, ncol = k)
    for (i in seq_len(n)) {
      row_ranks <- rank(X[i, ])
      ranks_matrix[i, ] <- row_ranks
      if (any(duplicated(X[i, ]))) ties_present <- TRUE
    }
    rank_sums <- colSums(ranks_matrix)
    mean_ranks <- rank_sums / n
  }
  summaries <- list()
  for (gi in seq_len(k)) {
    p <- parsed_groups[[gi]]
    x <- if (n >= 1L) X[, gi] else numeric(0)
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
      median = finite_or_null(if (length(x) >= 1) median(x) else NULL),
      rank_sum = finite_or_null(if (n >= 1L) rank_sums[gi] else NULL),
      mean_rank = finite_or_null(if (n >= 1L) mean_ranks[gi] else NULL),
      notes = notes
    )
  }

  comparisons <- list()
  if (n >= 2L) {
    for (a in seq_len(k - 1)) {
      for (b in (a + 1):k) {
        comparison_index <- length(comparisons)
        q <- abs(rank_sums[a] - rank_sums[b]) / sqrt(n * k * (k + 1) / 12)
        p_value <- ptukey(q, nmeans = k, df = Inf, lower.tail = FALSE)
        comparisons[[comparison_index + 1L]] <- list(
          comparison_index = as.integer(comparison_index),
          group_a_index = as.integer(a - 1L),
          group_b_index = as.integer(b - 1L),
          group_a_title = groups[[a]]$title,
          group_b_title = groups[[b]]$title,
          available = TRUE,
          q_statistic = finite_or_null(q),
          p_value = finite_or_null(p_value),
          mean_rank_difference = finite_or_null(mean_ranks[a] - mean_ranks[b]),
          rejected = p_value <= params$alpha,
          note = NULL
        )
      }
    }
  } else {
    for (a in seq_len(k - 1)) {
      for (b in (a + 1):k) {
        comparison_index <- length(comparisons)
        comparisons[[comparison_index + 1L]] <- list(
          comparison_index = as.integer(comparison_index),
          group_a_index = as.integer(a - 1L),
          group_b_index = as.integer(b - 1L),
          group_a_title = groups[[a]]$title,
          group_b_title = groups[[b]]$title,
          available = FALSE,
          q_statistic = NULL,
          p_value = NULL,
          mean_rank_difference = NULL,
          rejected = NULL,
          note = "At least two complete blocks are required"
        )
      }
    }
  }

  list(
    name = name,
    expected_kind = kind,
    params = params,
    input_columns = input_columns,
    groups = groups,
    blocks = list(
      total_rows = as.integer(n_rows),
      blocks_used = as.integer(n),
      excluded_rows = as.integer(excluded_rows),
      excluded_missing_cells = as.integer(excluded_missing),
      excluded_non_numeric_cells = as.integer(excluded_non_numeric)
    ),
    group_summaries = summaries,
    comparisons = comparisons,
    num_groups = as.integer(k),
    total_n = as.integer(n * k),
    ties_present = ties_present
  )
}

g <- function(title, column, header = TRUE) list(title = title, columns = c(column), header = header)

cases <- list(
  nemenyi_case("three_treatments", "grouped",
    list(g("Low", "T1"), g("Mid", "T2"), g("High", "T3")),
    list(alpha = 0.05)),
  nemenyi_case("four_treatments_alpha01", "grouped",
    list(g("A", "T1"), g("B", "T2"), g("C", "T3"), g("D", "T4")),
    list(alpha = 0.01)),
  nemenyi_case("two_treatments", "grouped",
    list(g("Before", "T1"), g("After", "T2")),
    list(alpha = 0.05)),
  nemenyi_case("tied_within_blocks", "grouped",
    list(g("D1", "D1"), g("D2", "D2"), g("D3", "D3")),
    list(alpha = 0.05)),
  nemenyi_case("missing_and_mixed_rows", "grouped",
    list(g("M1", "M1"), g("M2", "M2"), g("M3", "M3")),
    list(alpha = 0.05)),
  nemenyi_case("negative_values", "grouped",
    list(g("G1", "G1"), g("G2", "G2"), g("G3", "G3")),
    list(alpha = 0.05)),
  nemenyi_case("all_tied_within_blocks", "grouped",
    list(g("C1", "C1"), g("C2", "C2"), g("C3", "C3")),
    list(alpha = 0.05)),
  nemenyi_case("single_complete_block", "grouped",
    list(g("S1", "S1"), g("S2", "S2"), g("S3", "S3")),
    list(alpha = 0.05)),
  nemenyi_case("ungrouped_columns", "grouped",
    list(g("T1", "T1", header = FALSE), g("T2", "T2", header = FALSE),
         g("U1", "U1", header = FALSE)),
    list(alpha = 0.05)),
  nemenyi_case("blank_title_fallback", "grouped",
    list(g("", "BlankCol", header = FALSE), g("T1", "T1", header = FALSE)),
    list(alpha = 0.05))
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
