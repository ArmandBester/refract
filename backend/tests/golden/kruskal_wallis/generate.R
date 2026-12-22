#!/usr/bin/env Rscript
# Generate golden expected values for Slice 14 Kruskal-Wallis core.
#
# Run from the repository root:
#   Rscript backend/tests/golden/kruskal_wallis/generate.R
#
# Base R only (R 4.6.2): kruskal.test() for the omnibus rank test and
# shapiro.test() for group normality. Group summaries use mean(), sd(),
# median(), quantile(..., type = 7), and IQR-style q3 - q1. Rank epsilon
# squared is H / (N - 1), clamped to [0, 1] (Tomczak & Tomczak, 2014;
# effectsize::rank_epsilon_squared).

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

kruskal_case <- function(name, kind, source_groups, params) {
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
    x <- unlist(lapply(parsed_list, function(p) p$x), use.names = FALSE)
    values[[gi]] <- x
    parsed_list_by_group[[gi]] <- parsed_list
  }

  ns <- vapply(values, length, integer(1))
  k <- length(values)
  N <- as.integer(sum(ns))
  all_values <- unlist(values, use.names = FALSE)
  ranks <- if (N > 0) rank(all_values) else numeric(0)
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
      median = finite_or_null(median),
      q1 = finite_or_null(q1),
      q3 = finite_or_null(q3),
      iqr = finite_or_null(iqr),
      rank_sum = finite_or_null(if (ns[gi] > 0) rank_sums[gi] else NULL),
      mean_rank = finite_or_null(if (ns[gi] > 0) mean_ranks[gi] else NULL),
      normality = normality_result(x)
    )
  }

  empty_omnibus <- function(note) {
    list(
      available = FALSE,
      statistic = NULL,
      df = as.integer(k - 1L),
      p_value = NULL,
      total_n = as.integer(N),
      num_groups = as.integer(k),
      ties_present = ties_present,
      tie_correction = finite_or_null(correction),
      epsilon_squared = NULL,
      note = note
    )
  }

  if (any(ns == 0L)) {
    omnibus <- empty_omnibus("Every group requires at least one numeric value")
  } else if (N < 2L) {
    omnibus <- empty_omnibus("At least two observations are required")
  } else if (!is.finite(correction) || correction <= 0) {
    omnibus <- empty_omnibus("All values are tied; Kruskal-Wallis statistic is undefined")
  } else {
    kt <- tryCatch(suppressWarnings(kruskal.test(values)), error = function(e) NULL)
    statistic <- if (!is.null(kt)) unname(kt$statistic) else NULL
    p_value <- if (!is.null(kt)) unname(kt$p.value) else NULL
    df <- k - 1L
    epsilon <- if (!is.null(statistic) && is.finite(statistic) && N > 1) {
      min(1, max(0, statistic / (N - 1)))
    } else {
      NULL
    }
    if (is.null(kt) || !is.finite(statistic) || !is.finite(p_value)) {
      omnibus <- empty_omnibus("Kruskal-Wallis statistic is not computable for these data")
    } else {
      omnibus <- list(
        available = TRUE,
        statistic = finite_or_null(statistic),
        df = as.integer(df),
        p_value = finite_or_null(p_value),
        total_n = as.integer(N),
        num_groups = as.integer(k),
        ties_present = ties_present,
        tie_correction = finite_or_null(correction),
        epsilon_squared = finite_or_null(epsilon),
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
    group_summaries = summaries,
    omnibus = omnibus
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

base_params <- function(alpha = 0.05) list(alpha = alpha)

cases <- list(
  kruskal_case("three_groups", "column", column_groups(c("A", "B", "C")),
               base_params()),
  kruskal_case("three_groups_alpha01", "column", column_groups(c("A", "B", "C")),
               base_params(alpha = 0.01)),
  kruskal_case("tied_groups", "column", column_groups(c("T1", "T2", "T3")),
               base_params()),
  kruskal_case("two_groups", "column", column_groups(c("A", "B")),
               base_params()),
  kruskal_case("negative_groups", "column", column_groups(c("NegA", "NegB")),
               base_params()),
  kruskal_case("mixed_cells", "column", column_groups(c("A", "MixedA", "MixedB")),
               base_params()),
  kruskal_case("single_value_group", "column", column_groups(c("A", "B", "Single")),
               base_params()),
  kruskal_case("unavailable_empty_group", "column",
               column_groups(c("A", "B", "Blanks")), base_params()),
  kruskal_case("constant_groups_available", "column",
               column_groups(c("Constant1", "Constant2")), base_params()),
  kruskal_case("unavailable_all_tied", "column",
               column_groups(c("Constant1", "ConstantSame")), base_params()),
  kruskal_case("constant_plus_varied", "column",
               column_groups(c("Constant1", "A", "B")), base_params()),
  kruskal_case(
    "grouped_pooling", "grouped",
    list(
      list(title = "Pool A", columns = c("A", "T1")),
      list(title = "Pool B", columns = c("B", "T2")),
      list(title = "Pool C", columns = c("C", "T3"))
    ),
    base_params()
  ),
  kruskal_case(
    "grouped_two_groups", "grouped",
    list(
      list(title = "Low", columns = c("NegA", "MixedA")),
      list(title = "High", columns = c("B", "MixedB"))
    ),
    base_params(alpha = 0.01)
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
