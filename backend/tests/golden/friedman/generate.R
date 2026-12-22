#!/usr/bin/env Rscript
# Generate golden expected values for the Friedman repeated-measures test.
#
# Run from the repository root:
#   Rscript backend/tests/golden/friedman/generate.R
#
# Base R only (R 4.6.2): friedman.test() for the tie-corrected Friedman
# chi-squared statistic and p-value, and shapiro.test() for descriptive group
# normality. Group summaries use mean(), sd(), median(), quantile(..., type = 7),
# and IQR-style q3 - q1. Kendall's W is computed as
# clamp(chi_squared / (n_blocks * (k - 1)), 0, 1).
#
# Repeated-measures alignment: rows are blocks (subjects) and each resolved
# group must be one column (treatment). Rows with a missing or non-numeric cell
# in any group are excluded listwise and counted.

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

# group_specs entries: list(title, columns, header = TRUE/FALSE)
friedman_case <- function(name, kind, group_specs, params) {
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
  df <- as.integer(k - 1L)

  if (n >= 1L) {
    X <- matrix(0, nrow = n, ncol = k)
    for (gi in seq_len(k)) {
      X[, gi] <- parsed_groups[[gi]]$values[used_rows]
    }
  } else {
    X <- matrix(numeric(0), nrow = 0, ncol = k)
  }

  block_summaries <- list()
  ranks_matrix <- matrix(0, nrow = n, ncol = k)
  tied_rows <- logical(n)
  if (n >= 1L) {
    for (i in seq_len(n)) {
      row_ranks <- rank(X[i, ])
      ranks_matrix[i, ] <- row_ranks
      tied_rows[i] <- any(duplicated(X[i, ]))
      block_summaries[[i]] <- list(
        row_index = as.integer(used_rows[i] - 1L),
        ranks = as.numeric(row_ranks),
        tied = tied_rows[i]
      )
    }
  }

  rank_sums <- rep(NA_real_, k)
  mean_ranks <- rep(NA_real_, k)
  if (n >= 1L) {
    rank_sums <- colSums(ranks_matrix)
    mean_ranks <- rank_sums / n
  }

  tie_term <- 0
  if (n >= 1L) {
    for (i in seq_len(n)) {
      counts <- as.numeric(table(X[i, ]))
      tie_term <- tie_term + sum(counts^3 - counts)
    }
  }
  ties_present <- tie_term > 0
  correction <- if (n >= 1L) 1 - tie_term / (n * (k^3 - k)) else NULL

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
      rank_sum = finite_or_null(if (n >= 1L) rank_sums[gi] else NULL),
      mean_rank = finite_or_null(if (n >= 1L) mean_ranks[gi] else NULL),
      normality = normality_result(x),
      notes = notes
    )
  }

  empty_omnibus <- function(note) {
    list(
      available = FALSE,
      statistic = NULL,
      df = df,
      p_value = NULL,
      total_blocks = as.integer(n),
      num_groups = as.integer(k),
      ties_present = ties_present,
      tie_correction = finite_or_null(correction),
      kendall_w = NULL,
      note = note
    )
  }

  if (n < 2L) {
    omnibus <- empty_omnibus("At least two complete blocks are required")
  } else if (!is.finite(correction) || correction <= 0) {
    omnibus <- empty_omnibus("All rankings within every block are tied; Friedman statistic is undefined")
  } else {
    ft <- tryCatch(suppressWarnings(friedman.test(X)), error = function(e) NULL)
    statistic <- if (!is.null(ft)) unname(ft$statistic) else NULL
    p_value <- if (!is.null(ft)) unname(ft$p.value) else NULL
    if (is.null(ft) || !is.finite(statistic) || !is.finite(p_value)) {
      omnibus <- empty_omnibus("Friedman statistic is not computable for these data")
    } else {
      w <- min(1, max(0, statistic / (n * (k - 1))))
      omnibus <- list(
        available = TRUE,
        statistic = finite_or_null(statistic),
        df = df,
        p_value = finite_or_null(p_value),
        total_blocks = as.integer(n),
        num_groups = as.integer(k),
        ties_present = ties_present,
        tie_correction = finite_or_null(correction),
        kendall_w = finite_or_null(w),
        note = NULL
      )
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
    block_summaries = block_summaries,
    group_summaries = summaries,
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
  friedman_case(
    "three_treatments", "grouped",
    list(g("Low", "T1"), g("Mid", "T2"), g("High", "T3")),
    base_params()
  ),
  friedman_case(
    "four_treatments_alpha01", "grouped",
    list(g("A", "T1"), g("B", "T2"), g("C", "T3"), g("D", "T4")),
    base_params(alpha = 0.01)
  ),
  friedman_case(
    "two_treatments", "grouped",
    list(g("Before", "T1"), g("After", "T2")),
    base_params()
  ),
  friedman_case(
    "tied_within_blocks", "grouped",
    list(g("D1", "D1"), g("D2", "D2"), g("D3", "D3")),
    base_params()
  ),
  friedman_case(
    "missing_and_mixed_rows", "grouped",
    list(g("M1", "M1"), g("M2", "M2"), g("M3", "M3")),
    base_params()
  ),
  friedman_case(
    "negative_values", "grouped",
    list(g("G1", "G1"), g("G2", "G2"), g("G3", "G3")),
    base_params()
  ),
  friedman_case(
    "all_tied_within_blocks", "grouped",
    list(g("C1", "C1"), g("C2", "C2"), g("C3", "C3")),
    base_params()
  ),
  friedman_case(
    "single_complete_block", "grouped",
    list(g("S1", "S1"), g("S2", "S2"), g("S3", "S3")),
    base_params()
  ),
  friedman_case(
    "ungrouped_columns", "grouped",
    list(g("T1", "T1", header = FALSE), g("T2", "T2", header = FALSE),
         g("U1", "U1", header = FALSE)),
    base_params()
  ),
  friedman_case(
    "blank_title_fallback", "grouped",
    list(g("", "BlankCol", header = FALSE), g("T1", "T1", header = FALSE)),
    base_params()
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
