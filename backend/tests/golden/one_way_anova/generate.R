#!/usr/bin/env Rscript
# Generate golden expected values for Slice 13 one-way ANOVA.
#
# Run from the repository root:
#   Rscript backend/tests/golden/one_way_anova/generate.R
#
# Base R only (R 4.6.2): aov() for ordinary one-way ANOVA, oneway.test() for
# Welch ANOVA, shapiro.test() for group normality, and bartlett.test() for
# homogeneity of variance. Effect sizes use the standard sums-of-squares
# decomposition: eta^2 = SS_between / SS_total and
# omega^2 = (SS_between - (k - 1) * MS_within) / (SS_total + MS_within).
# Omega squared is not defined for Welch ANOVA; eta squared is reported
# descriptively and omega squared is null.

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

empty_omnibus <- function(test, note) {
  list(
    available = FALSE,
    method = test,
    statistic = NULL,
    df1 = NULL,
    df2 = NULL,
    p_value = NULL,
    ss_between = NULL,
    ss_within = NULL,
    ss_total = NULL,
    ms_between = NULL,
    ms_within = NULL,
    eta_squared = NULL,
    omega_squared = NULL,
    note = note
  )
}

sums_of_squares <- function(values) {
  ns <- vapply(values, length, integer(1))
  k <- length(values)
  means <- vapply(values, mean, numeric(1))
  grand <- sum(ns * means) / sum(ns)
  ssb <- sum(ns * (means - grand)^2)
  ssw <- sum(vapply(seq_along(values), function(i) sum((values[[i]] - means[i])^2),
                    numeric(1)))
  list(ns = ns, k = k, means = means, ssb = ssb, ssw = ssw, sst = ssb + ssw)
}

ordinary_anova <- function(values) {
  ns <- vapply(values, length, integer(1))
  if (any(ns < 2)) {
    return(empty_omnibus("ordinary", "Requires at least 2 numeric values in every group"))
  }
  ss <- sums_of_squares(values)
  df1 <- length(values) - 1
  df2 <- sum(ns) - length(values)
  if (ss$ssw <= 0) {
    return(empty_omnibus("ordinary", "Within-group variance is zero; the F statistic is undefined"))
  }
  y <- unlist(values, use.names = FALSE)
  groups <- factor(rep(seq_along(values), times = ns))
  tab <- summary(aov(y ~ groups))[[1]]
  statistic <- unname(tab[1, "F value"])
  df2_aov <- unname(tab[2, "Df"])
  p_value <- unname(tab[1, "Pr(>F)"])
  ssb <- unname(tab[1, "Sum Sq"])
  ssw <- unname(tab[2, "Sum Sq"])
  msb <- unname(tab[1, "Mean Sq"])
  msw <- unname(tab[2, "Mean Sq"])
  if (!is.finite(msw) || msw <= 0) {
    return(empty_omnibus("ordinary", "Within-group variance is zero; the F statistic is undefined"))
  }
  sst <- ssb + ssw
  eta_squared <- if (sst > 0) ssb / sst else NULL
  omega_squared <- if (sst + msw > 0) (ssb - df1 * msw) / (sst + msw) else NULL
  list(
    available = TRUE,
    method = "ordinary",
    statistic = finite_or_null(statistic),
    df1 = as.numeric(unname(tab[1, "Df"])),
    df2 = as.numeric(df2_aov),
    p_value = finite_or_null(p_value),
    ss_between = finite_or_null(ssb),
    ss_within = finite_or_null(ssw),
    ss_total = finite_or_null(sst),
    ms_between = finite_or_null(msb),
    ms_within = finite_or_null(msw),
    eta_squared = finite_or_null(eta_squared),
    omega_squared = finite_or_null(omega_squared),
    note = NULL
  )
}

welch_anova <- function(values) {
  ns <- vapply(values, length, integer(1))
  if (any(ns < 2)) {
    return(empty_omnibus("welch", "Requires at least 2 numeric values in every group"))
  }
  variances <- vapply(values, var, numeric(1))
  if (any(!is.finite(variances)) || any(variances <= 0)) {
    return(empty_omnibus("welch", "Welch ANOVA requires nonzero variance in every group"))
  }
  y <- unlist(values, use.names = FALSE)
  groups <- factor(rep(seq_along(values), times = ns))
  wt <- oneway.test(y ~ groups, var.equal = FALSE)
  statistic <- unname(wt$statistic)
  df1 <- unname(wt$parameter[1])
  df2 <- unname(wt$parameter[2])
  p_value <- unname(wt$p.value)
  if (!is.finite(statistic) || !is.finite(df2) || df2 <= 0) {
    return(empty_omnibus("welch", "Welch ANOVA statistic is not computable for these data"))
  }
  ss <- sums_of_squares(values)
  eta_squared <- if (ss$sst > 0) ss$ssb / ss$sst else NULL
  list(
    available = TRUE,
    method = "welch",
    statistic = finite_or_null(statistic),
    df1 = as.numeric(df1),
    df2 = finite_or_null(df2),
    p_value = finite_or_null(p_value),
    ss_between = NULL,
    ss_within = NULL,
    ss_total = NULL,
    ms_between = NULL,
    ms_within = NULL,
    eta_squared = finite_or_null(eta_squared),
    omega_squared = NULL,
    note = "Omega squared is not defined for Welch ANOVA; eta squared is reported descriptively."
  )
}

brown_forsythe_anova <- function(values) {
  ns <- vapply(values, length, integer(1))
  if (any(ns < 2)) {
    return(empty_omnibus("brown_forsythe", "Requires at least 2 numeric values in every group"))
  }
  means <- vapply(values, mean, numeric(1))
  variances <- vapply(values, var, numeric(1))
  if (any(!is.finite(variances))) {
    return(empty_omnibus("brown_forsythe", "Brown-Forsythe ANOVA requires finite variance in every group"))
  }
  N <- sum(ns)
  k <- length(values)
  denominator_terms <- (1 - ns / N) * variances
  denominator <- sum(denominator_terms)
  if (!is.finite(denominator) || denominator <= 0) {
    return(empty_omnibus("brown_forsythe", "Brown-Forsythe denominator is not positive"))
  }
  grand_mean <- sum(ns * means) / N
  numerator <- sum(ns * (means - grand_mean)^2)
  statistic <- numerator / denominator
  weights <- denominator_terms / denominator
  df2_denominator <- sum(weights^2 / (ns - 1))
  if (!is.finite(df2_denominator) || df2_denominator <= 0) {
    return(empty_omnibus("brown_forsythe", "Brown-Forsythe degrees of freedom are not computable"))
  }
  df2 <- 1 / df2_denominator
  if (!is.finite(statistic) || !is.finite(df2) || df2 <= 0) {
    return(empty_omnibus("brown_forsythe", "Brown-Forsythe statistic is not computable for these data"))
  }
  p_value <- pf(statistic, k - 1, df2, lower.tail = FALSE)
  ss <- sums_of_squares(values)
  eta_squared <- if (ss$sst > 0) ss$ssb / ss$sst else NULL
  list(
    available = TRUE,
    method = "brown_forsythe",
    statistic = finite_or_null(statistic),
    df1 = as.numeric(k - 1),
    df2 = finite_or_null(df2),
    p_value = finite_or_null(p_value),
    ss_between = NULL,
    ss_within = NULL,
    ss_total = NULL,
    ms_between = NULL,
    ms_within = NULL,
    eta_squared = finite_or_null(eta_squared),
    omega_squared = NULL,
    note = "Omega squared is not defined for Brown-Forsythe ANOVA; eta squared is reported descriptively."
  )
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

anova_case <- function(name, kind, source_groups, params) {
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

  omnibus <- if (params$test == "ordinary") {
    ordinary_anova(values)
  } else if (params$test == "welch") {
    welch_anova(values)
  } else {
    brown_forsythe_anova(values)
  }
  list(
    name = name,
    expected_kind = kind,
    params = params,
    input_columns = input_columns,
    groups = groups,
    group_summaries = summaries,
    omnibus = omnibus,
    homogeneity = bartlett_homogeneity(values)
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

base_params <- function(test = "ordinary", alpha = 0.05) {
  list(test = test, alpha = alpha)
}

cases <- list(
  anova_case("ordinary_three_groups", "column", column_groups(c("A", "B", "C")),
             base_params(test = "ordinary")),
  anova_case("ordinary_four_groups_alpha01", "column", column_groups(c("A", "B", "C", "D")),
             base_params(test = "ordinary", alpha = 0.01)),
  anova_case("welch_three_groups", "column", column_groups(c("Wide1", "Wide2", "Wide3")),
             base_params(test = "welch")),
  anova_case("welch_two_groups", "column", column_groups(c("Wide1", "Wide2")),
             base_params(test = "welch")),
  anova_case(
    "grouped_ordinary", "grouped",
    list(
      list(title = "Pool A", columns = c("A", "B")),
      list(title = "Pool B", columns = c("C", "D")),
      list(title = "Pool C", columns = c("E"))
    ),
    base_params(test = "ordinary")
  ),
  anova_case(
    "grouped_welch", "grouped",
    list(
      list(title = "Low variance", columns = c("Wide1")),
      list(title = "High variance", columns = c("Wide2", "Wide3"))
    ),
    base_params(test = "welch", alpha = 0.01)
  ),
  anova_case("ordinary_mixed", "column", column_groups(c("A", "Mixed")),
             base_params(test = "ordinary")),
  anova_case("unavailable_single_group", "column", column_groups(c("A", "Single")),
             base_params(test = "ordinary")),
  anova_case("unavailable_constant", "column", column_groups(c("Constant1", "Constant2")),
             base_params(test = "ordinary")),
  anova_case("ordinary_two_groups", "column", column_groups(c("A", "B")),
             base_params(test = "ordinary")),
  anova_case("welch_constant_unavailable", "column", column_groups(c("Wide1", "Constant1")),
             base_params(test = "welch")),
  anova_case(
    "grouped_mixed_ordinary", "grouped",
    list(
      list(title = "Set A", columns = c("A", "Mixed")),
      list(title = "Set B", columns = c("B")),
      list(title = "Set C", columns = c("C"))
    ),
    base_params(test = "ordinary")
  ),
  anova_case(
    "brown_forsythe_three_groups", "column",
    column_groups(c("Wide1", "Wide2", "Wide3")),
    base_params(test = "brown_forsythe")
  ),
  anova_case(
    "brown_forsythe_two_groups", "column",
    column_groups(c("A", "B")),
    base_params(test = "brown_forsythe", alpha = 0.01)
  ),
  anova_case(
    "grouped_brown_forsythe", "grouped",
    list(
      list(title = "Low variance", columns = c("Wide1")),
      list(title = "High variance", columns = c("Wide2", "Wide3"))
    ),
    base_params(test = "brown_forsythe")
  ),
  anova_case(
    "brown_forsythe_constant_unavailable", "column",
    column_groups(c("Wide1", "Constant1")),
    base_params(test = "brown_forsythe")
  )
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
