#!/usr/bin/env Rscript
# Generate golden expected values for Slice 18 Dunnett post-hoc comparisons.
#
# Run from the repository root:
#   Rscript backend/tests/golden/dunnett/generate.R
#
# Requires base R 4.6.2 plus the CRAN package multcomp (1.4-32), which provides
# the canonical Dunnett single-step p-values and simultaneous confidence
# intervals via glht(..., mcp(g = "Dunnett")). Install once with:
#   install.packages("multcomp")
# shapiro.test() gives descriptive group normality and bartlett.test() gives
# homogeneity of variance. Refract reports each treatment minus the control.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

suppressPackageStartupMessages(library(multcomp))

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

dunnett_case <- function(name, kind, source_groups, params) {
  ctrl <- as.integer(params$control_group_index) + 1L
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
      median = finite_or_null(if (length(x) >= 1) median(x) else NULL),
      normality = normality_result(x)
    )
  }

  k <- length(values)
  ns <- vapply(values, length, integer(1))
  N <- as.integer(sum(ns))
  df <- as.integer(N - k)
  note <- NULL
  mse <- NULL
  calpha <- NULL
  treatment_rows <- NULL
  treatments <- setdiff(seq_len(k), ctrl)
  if (any(ns < 2)) {
    note <- "Every group requires at least 2 numeric values"
  } else {
    means <- vapply(values, mean, numeric(1))
    ssw <- sum(vapply(
      seq_along(values),
      function(i) sum((values[[i]] - means[i])^2),
      numeric(1)
    ))
    mse_val <- ssw / df
    if (!is.finite(mse_val) || mse_val <= 0) {
      note <- "Within-group variance is zero; Dunnett's test is undefined"
    } else {
      y <- unlist(values, use.names = FALSE)
      levs <- c(ctrl, treatments)
      gf <- factor(rep(seq_len(k), times = ns), levels = levs)
      fit <- aov(y ~ gf)
      gh <- glht(fit, linfct = mcp(gf = "Dunnett"))
      s <- summary(gh)
      ci <- suppressMessages(confint(gh, level = params$confidence_level))
      ci_mat <- as.matrix(ci$confint)
      calpha <- unname(attr(ci$confint, "calpha"))
      treatment_rows <- list(
        coefficients = as.numeric(s$test$coefficients),
        sigma = as.numeric(s$test$sigma),
        tstat = as.numeric(s$test$tstat),
        pvalues = as.numeric(s$test$pvalues),
        lwr = as.numeric(ci_mat[, "lwr"]),
        upr = as.numeric(ci_mat[, "upr"])
      )
      mse <- mse_val
    }
  }

  comparisons <- list()
  for (ci in seq_along(treatments)) {
    gidx <- treatments[ci]
    base <- list(
      comparison_index = as.integer(ci - 1L),
      group_index = as.integer(gidx - 1L),
      group_title = source_groups[[gidx]]$title,
      control_group_index = as.integer(ctrl - 1L),
      control_group_title = source_groups[[ctrl]]$title
    )
    if (is.null(note)) {
      pval <- treatment_rows$pvalues[ci]
      comparisons[[ci]] <- c(base, list(
        available = TRUE,
        mean_difference = finite_or_null(treatment_rows$coefficients[ci]),
        standard_error = finite_or_null(treatment_rows$sigma[ci]),
        t_statistic = finite_or_null(treatment_rows$tstat[ci]),
        p_value = finite_or_null(min(1, max(0, pval))),
        rejected = pval <= params$alpha,
        ci_lower = finite_or_null(treatment_rows$lwr[ci]),
        ci_upper = finite_or_null(treatment_rows$upr[ci]),
        note = NULL
      ))
    } else {
      comparisons[[ci]] <- c(base, list(
        available = FALSE,
        mean_difference = NULL,
        standard_error = NULL,
        t_statistic = NULL,
        p_value = NULL,
        rejected = NULL,
        ci_lower = NULL,
        ci_upper = NULL,
        note = note
      ))
    }
  }

  list(
    name = name,
    expected_kind = kind,
    params = params,
    input_columns = input_columns,
    groups = groups,
    group_summaries = summaries,
    anova = list(
      available = is.null(note),
      mse = finite_or_null(mse),
      df = if (is.null(note)) df else NULL,
      d_critical = finite_or_null(calpha),
      total_n = N,
      num_groups = as.integer(k),
      note = note
    ),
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

set.seed(18)

base_params <- function(alpha = 0.05, confidence_level = 0.95,
                        control_group_index = 0L) {
  list(alpha = alpha, confidence_level = confidence_level,
       control_group_index = as.integer(control_group_index))
}

cases <- list(
  dunnett_case(
    "three_groups_control_first", "column",
    column_groups(c("A", "B", "C")), base_params()
  ),
  dunnett_case(
    "control_middle", "column",
    column_groups(c("A", "B", "C")), base_params(control_group_index = 1L)
  ),
  dunnett_case(
    "control_last_conf90", "column",
    column_groups(c("NegA", "NegB", "NegC")),
    base_params(confidence_level = 0.90, control_group_index = 2L)
  ),
  dunnett_case(
    "unequal_n_heterogeneous", "column",
    column_groups(c("Wide1", "Wide2", "Wide3")), base_params()
  ),
  dunnett_case(
    "unequal_n_alpha01_conf99", "column",
    column_groups(c("UnequalA", "UnequalB", "UnequalC")),
    base_params(alpha = 0.01, confidence_level = 0.99)
  ),
  dunnett_case(
    "two_groups_control_second", "column",
    column_groups(c("A", "B")), base_params(control_group_index = 1L)
  ),
  dunnett_case(
    "mixed_cells", "column",
    column_groups(c("MixedA", "MixedB", "A")), base_params()
  ),
  dunnett_case(
    "tied_values", "column",
    column_groups(c("Tied1", "Tied2", "Tied3")), base_params()
  ),
  dunnett_case(
    "grouped_pooling", "grouped",
    list(
      list(title = "Pool A", columns = c("A", "B")),
      list(title = "Pool B", columns = c("C", "D")),
      list(title = "Pool C", columns = c("E"))
    ),
    base_params()
  ),
  dunnett_case(
    "grouped_control_second_alpha01", "grouped",
    list(
      list(title = "Set A", columns = c("A", "MixedA")),
      list(title = "Set B", columns = c("B")),
      list(title = "Set C", columns = c("C"))
    ),
    base_params(alpha = 0.01, control_group_index = 1L)
  ),
  dunnett_case(
    "single_value_unavailable", "column",
    column_groups(c("A", "Single")), base_params()
  ),
  dunnett_case(
    "empty_group_unavailable", "column",
    column_groups(c("A", "Blanks", "B")), base_params()
  ),
  dunnett_case(
    "constant_unavailable", "column",
    column_groups(c("Constant1", "Constant2")), base_params()
  ),
  dunnett_case(
    "constant_control_varied", "column",
    column_groups(c("A", "B", "Constant1")),
    base_params(control_group_index = 2L)
  ),
  dunnett_case(
    "grouped_empty_group_unavailable", "grouped",
    list(
      list(title = "Set A", columns = c("A", "B")),
      list(title = "Set B", columns = c("Blanks")),
      list(title = "Set C", columns = c("C"))
    ),
    base_params()
  ),
  dunnett_case(
    "alpha001_conf999", "column",
    column_groups(c("A", "B", "C")),
    base_params(alpha = 0.001, confidence_level = 0.999)
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
